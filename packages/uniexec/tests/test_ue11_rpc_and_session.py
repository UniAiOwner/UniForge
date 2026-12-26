"""UE-SCC 1.1 (UE11-T10) Tests: Host RPC Containment & Session CLOSING Lifecycle."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import pytest

from uniexec.audit import SQLiteAuditSink
from uniexec.broker import CapabilityBroker, HostAction
from uniexec.capabilities import CapabilityAuthority, CapabilityError
from uniexec.models import ExecutionRequest
from uniexec.policy import DecisionEffect, PolicyDecision
from uniexec.rpc import (
    _HOST_WORKER_SEMAPHORE,
    HostRPCTransport,
    create_rpc_socketpair,
    recv_frame,
    send_frame,
)
from uniexec.session import ExecutionSessionManager, ExecutionSessionState


def _make_session(
    tmp_path: Path,
    handler,
    *,
    fail_revoke_once: bool = False,
):
    class _MaybeFlakyAuthority(CapabilityAuthority):
        def __init__(self) -> None:
            super().__init__(b"k" * 32, "issuer-ue11")
            self._fail_once = fail_revoke_once

        def revoke(self, grant_id: str) -> None:
            if self._fail_once:
                self._fail_once = False
                raise RuntimeError("transient revocation failure")
            super().revoke(grant_id)

    audit_sink = SQLiteAuditSink(str(tmp_path / "audit.db"), signing_key=b"a" * 32)
    auth = _MaybeFlakyAuthority()
    action = HostAction(
        action_id="test.hang",
        capability="workspace.read",
        resolve_scope=lambda _args: "workspace",
        handler=handler,
    )
    broker = CapabilityBroker(authority=auth, actions=(action,), audit_sink=audit_sink)
    mgr = ExecutionSessionManager(authority=auth, broker=broker, audit_sink=audit_sink)
    req = ExecutionRequest(
        source="x=1",
        actor_id="actor-1",
        task_id="task-1",
        requested_capabilities=frozenset({"workspace.read"}),
    )
    dec = PolicyDecision(
        decision_id="dec-1",
        effect=DecisionEffect.ALLOW,
        policy_version="test",
        granted_capabilities=frozenset({"workspace.read"}),
        actor_id="actor-1",
        task_id="task-1",
    )
    sess = mgr.open(req, dec, {"workspace.read": "workspace"})
    sess.activate()
    return sess, audit_sink


def test_adv11_01_blocked_handler_timeout_does_not_hang_session_close(tmp_path: Path) -> None:
    release_event = threading.Event()
    started_event = threading.Event()

    def _hanging_handler(_args):
        started_event.set()
        release_event.wait(timeout=5.0)
        return "done"

    sess, _ = _make_session(tmp_path, _hanging_handler)
    host_sock, workload_sock = create_rpc_socketpair()
    transport = HostRPCTransport(sess, timeout_seconds=1.0, handler_timeout_seconds=0.1)
    srv = threading.Thread(target=transport.serve_connection, args=(host_sock,), daemon=True)
    srv.start()

    try:
        send_frame(workload_sock, json.dumps({"request_id": "r1", "action_id": "test.hang", "arguments": {}}).encode())
        assert started_event.wait(timeout=1.0)
        raw = recv_frame(workload_sock)
        assert raw is not None
        resp = json.loads(raw.decode())
        assert resp["ok"] is False
        assert resp["error"]["code"] == "ACTION_TIMEOUT"

        t0 = time.monotonic()
        sess.close()
        elapsed = time.monotonic() - t0
        assert elapsed < 0.5
        assert sess.state is ExecutionSessionState.CLOSED
    finally:
        release_event.set()
        workload_sock.close()
        srv.join(timeout=1.0)
        host_sock.close()


def test_adv11_02_worker_semaphore_bounds_concurrency(tmp_path: Path) -> None:
    gate = threading.Event()
    sess, _ = _make_session(tmp_path, lambda _args: gate.wait(timeout=2.0))
    transport = HostRPCTransport(sess, handler_timeout_seconds=0.05)

    acquired = 0
    while _HOST_WORKER_SEMAPHORE.acquire(blocking=False):
        acquired += 1
    try:
        from concurrent.futures import TimeoutError as FutureTimeoutError

        with pytest.raises(FutureTimeoutError, match="saturated"):
            transport._dispatch_with_deadline("test.hang", {})
    finally:
        gate.set()
        for _ in range(acquired):
            _HOST_WORKER_SEMAPHORE.release()
        sess.close()


def test_adv11_05_closing_state_denies_dispatch_on_revocation_failure(tmp_path: Path) -> None:
    sess, _ = _make_session(tmp_path, lambda _args: "ok", fail_revoke_once=True)
    assert sess.dispatch("test.hang", {}) == "ok"

    with pytest.raises(RuntimeError, match="transient"):
        sess.close()
    assert sess.state is ExecutionSessionState.CLOSING

    with pytest.raises(CapabilityError, match="not active"):
        sess.dispatch("test.hang", {})

    sess.close()
    assert sess.state is ExecutionSessionState.CLOSED
