"""Verification tests for Step A: io_gateway, RPC replay/timeout, and durable audit/revocation."""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

import pytest
from uniexec2.audit import AuditIntegrityError, InMemoryAuditSink, SQLiteAuditSink
from uniexec2.broker import CapabilityBroker, HostAction
from uniexec2.capabilities import CapabilityAuthority, CapabilityError, SQLiteRevocationStore
from uniexec2.io_gateway import WorkspaceIOError, WorkspaceIOGateway
from uniexec2.models import ExecutionRequest
from uniexec2.policy import DecisionEffect, PolicyDecision
from uniexec2.rpc import (
    HostRPCTransport,
    RPCProtocolError,
    create_rpc_socketpair,
    recv_frame,
    send_frame,
)
from uniexec2.session import ExecutionSessionManager


def _allow_decision(
    request: ExecutionRequest,
    capabilities: frozenset[str],
) -> PolicyDecision:
    return PolicyDecision(
        decision_id=f"dec-{uuid.uuid4().hex[:8]}",
        effect=DecisionEffect.ALLOW,
        policy_version="2.0-test",
        actor_id=request.actor_id,
        task_id=request.task_id,
        granted_capabilities=capabilities,
        reasons=("approved for test",),
    )


def test_io_gateway_scoped_write_read_list_delete(tmp_path: Path) -> None:
    gateway = WorkspaceIOGateway(tmp_path, max_file_bytes=1024, max_total_bytes=4096)
    write_info = gateway.write_text("notes/todo.txt", "hello world")
    assert write_info == {"path": "notes/todo.txt", "bytes_written": 11}
    assert gateway.read_text("notes/todo.txt") == "hello world"
    assert gateway.list_dir("notes") == [{"name": "todo.txt", "type": "file", "size": 11}]
    assert gateway.delete_file("notes/todo.txt") == {"path": "notes/todo.txt", "deleted": True}
    assert gateway.list_dir("notes") == []


def test_io_gateway_blocks_traversal_symlink_and_quota_escapes(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("top-secret", encoding="utf-8")

    gateway = WorkspaceIOGateway(workspace, max_file_bytes=32, max_total_bytes=48)

    with pytest.raises(WorkspaceIOError):
        gateway.read_text("../secret.txt")
    with pytest.raises(WorkspaceIOError):
        gateway.read_text(str(outside))

    escape_link = workspace / "link.txt"
    escape_link.symlink_to(outside)
    with pytest.raises(WorkspaceIOError):
        gateway.read_text("link.txt")
    with pytest.raises(WorkspaceIOError):
        gateway.write_text("link.txt", "overwrite")

    with pytest.raises(WorkspaceIOError):
        gateway.write_text("big.txt", "x" * 33)

    gateway.write_text("a.txt", "a" * 30)
    with pytest.raises(WorkspaceIOError):
        gateway.write_text("b.txt", "b" * 19)


def test_rpc_rejects_duplicate_request_id_replay() -> None:
    audit = InMemoryAuditSink()
    authority = CapabilityAuthority(b"r" * 32, issuer_id="rpc-replay-test")
    actions = (
        HostAction(
            action_id="ping",
            capability="ping.read",
            resolve_scope=lambda _args: "ok",
            handler=lambda _args: {"pong": True},
        ),
    )
    broker = CapabilityBroker(authority, actions, audit_sink=audit)
    manager = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
    req = ExecutionRequest(
        source="",
        actor_id="agent-1",
        task_id="task-1",
        requested_capabilities=frozenset({"ping.read"}),
    )
    decision = _allow_decision(req, frozenset({"ping.read"}))
    session = manager.open(req, decision, {"ping.read": "ok"})
    host_sock, client_sock = create_rpc_socketpair()
    transport = HostRPCTransport(session, timeout_seconds=2.0)

    with session:
        import threading

        errors: list[BaseException] = []

        def _serve() -> None:
            try:
                transport.serve_connection(host_sock)
            except BaseException as exc:
                errors.append(exc)

        thread = threading.Thread(target=_serve, daemon=True)
        thread.start()

        frame = json.dumps(
            {"request_id": "dup-id-1", "action_id": "ping", "arguments": {}}
        ).encode("utf-8")
        send_frame(client_sock, frame)
        reply = recv_frame(client_sock)
        assert reply is not None
        assert json.loads(reply.decode("utf-8"))["ok"] is True

        # Replay exact same request_id
        send_frame(client_sock, frame)
        thread.join(timeout=2.0)
        client_sock.close()
        host_sock.close()

    assert len(errors) == 1
    assert isinstance(errors[0], RPCProtocolError)


def test_rpc_handler_timeout_returns_action_timeout() -> None:
    audit = InMemoryAuditSink()
    authority = CapabilityAuthority(b"t" * 32, issuer_id="rpc-timeout-test")

    def _slow(_args: object) -> str:
        time.sleep(0.4)
        return "late"

    actions = (
        HostAction(
            action_id="slow",
            capability="slow.run",
            resolve_scope=lambda _args: "ok",
            handler=_slow,
        ),
    )
    broker = CapabilityBroker(authority, actions, audit_sink=audit)
    manager = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
    req = ExecutionRequest(
        source="",
        actor_id="agent-1",
        task_id="task-2",
        requested_capabilities=frozenset({"slow.run"}),
    )
    session = manager.open(req, _allow_decision(req, frozenset({"slow.run"})), {"slow.run": "ok"})
    host_sock, client_sock = create_rpc_socketpair()
    transport = HostRPCTransport(session, timeout_seconds=2.0, handler_timeout_seconds=0.05)

    with session:
        import threading

        thread = threading.Thread(
            target=lambda: transport.serve_connection(host_sock), daemon=True
        )
        thread.start()
        send_frame(
            client_sock,
            json.dumps({"request_id": "slow-1", "action_id": "slow", "arguments": {}}).encode(
                "utf-8"
            ),
        )
        reply = recv_frame(client_sock)
        client_sock.close()
        thread.join(timeout=2.0)
        host_sock.close()

    assert reply is not None
    parsed = json.loads(reply.decode("utf-8"))
    assert parsed["ok"] is False
    assert parsed["error"]["code"] == "ACTION_TIMEOUT"


def test_sqlite_revocation_persists_across_authority_restarts(tmp_path: Path) -> None:
    db_path = tmp_path / "revocations.db"
    key = b"k" * 32
    store_1 = SQLiteRevocationStore(db_path)
    auth_1 = CapabilityAuthority(key, issuer_id="issuer-1", revocation_store=store_1)
    req = ExecutionRequest(
        source="",
        actor_id="actor-1",
        task_id="task-1",
        requested_capabilities=frozenset({"memory.read"}),
    )
    (grant,) = auth_1.issue(
        req,
        _allow_decision(req, frozenset({"memory.read"})),
        {"memory.read": "scope"},
        now=1000,
    )
    token = grant.to_json()
    auth_1.revoke(grant.grant_id)
    store_1.close()

    store_2 = SQLiteRevocationStore(db_path)
    auth_2 = CapabilityAuthority(key, issuer_id="issuer-1", revocation_store=store_2)
    try:
        with pytest.raises(CapabilityError, match="revoked"):
            auth_2.verify(
                token,
                actor_id="actor-1",
                task_id="task-1",
                capability="memory.read",
                scope="scope",
                now=1005,
            )
    finally:
        store_2.close()


def test_audit_checkpoint_saves_and_detects_tampering(tmp_path: Path) -> None:
    db_path = tmp_path / "audit.db"
    ckpt_path = tmp_path / "audit_head.json"
    key = b"a" * 32
    sink = SQLiteAuditSink(str(db_path), signing_key=key)
    try:
        from uniexec2.audit import new_event_id
        from uniexec2.models import AuditRecord

        sink.append(
            AuditRecord(
                event_id=new_event_id(),
                task_id="t1",
                actor_id="a1",
                event_type="TEST_EVENT",
                policy_version="2.0",
                decision_id="d1",
                outcome="OK",
                details={"k": "v"},
            )
        )
        saved_head = sink.save_checkpoint(ckpt_path)
        loaded_head = SQLiteAuditSink.load_checkpoint(ckpt_path, key)
        assert loaded_head == saved_head
        assert sink.verify_chain(expected_head=loaded_head) is True

        tampered = json.loads(ckpt_path.read_text(encoding="utf-8"))
        tampered["sequence"] = 999
        ckpt_path.write_text(json.dumps(tampered), encoding="utf-8")
        with pytest.raises(AuditIntegrityError):
            SQLiteAuditSink.load_checkpoint(ckpt_path, key)
    finally:
        sink.close()
