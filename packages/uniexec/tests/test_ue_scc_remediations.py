"""UE-SCC 1.0 Phase 2 & 3 Regression and Adversarial Security Tests."""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import pytest

from uniexec.audit import SQLiteAuditSink
from uniexec.backend import ExecutionBackend
from uniexec.broker import CapabilityBroker
from uniexec.capabilities import CapabilityAuthority
from uniexec.engine import UniExecEngine
from uniexec.io_gateway import WorkspaceIOError, WorkspaceIOGateway
from uniexec.models import AuditRecord, ExecutionRequest
from uniexec.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig
from uniexec.policy import DecisionEffect, PolicyBroker, PolicyContext, PolicyDecision
from uniexec.runtime import (
    _load_or_create_signing_key,
    _resolve_sandbox_python,
)
from uniexec.session import ExecutionSessionManager, ExecutionSessionState


def test_gap01_read_and_list_block_symlinks(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("SECRET", encoding="utf-8")
    (ws / "escape_link.txt").symlink_to(outside)

    gw = WorkspaceIOGateway(ws)
    with pytest.raises(WorkspaceIOError):
        gw.read_text("escape_link.txt")
    entries = gw.list_dir(".")
    assert all(e["name"] != "escape_link.txt" for e in entries)


def test_gap02_host_actions_reject_non_string_args(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    gw = WorkspaceIOGateway(ws)
    actions = {a.action_id: a for a in gw.build_host_actions(scope="workspace")}
    with pytest.raises(WorkspaceIOError):
        actions["workspace.read"].handler({"path": None})
    with pytest.raises(WorkspaceIOError):
        actions["workspace.write"].handler({"path": "ok.txt", "content": 12345})


def test_gap03_engine_closes_session_on_base_exception(tmp_path: Path) -> None:
    class _CancellingBackend(ExecutionBackend):
        def execute(self, request: ExecutionRequest):  # pragma: no cover - unused
            raise KeyboardInterrupt("simulated cancellation")

        def execute_with_session(self, request: ExecutionRequest, session):
            raise KeyboardInterrupt("simulated cancellation")

    class _AllowBroker(PolicyBroker):
        def evaluate(self, request: ExecutionRequest, context: PolicyContext) -> PolicyDecision:
            return PolicyDecision(
                decision_id="dec-1",
                effect=DecisionEffect.ALLOW,
                policy_version="test",
                granted_capabilities=frozenset({"workspace.read"}),
                actor_id=request.actor_id,
                task_id=request.task_id,
            )

    audit_sink = SQLiteAuditSink(str(tmp_path / "audit.db"), signing_key=b"a" * 32)
    authority = CapabilityAuthority(b"b" * 32, "issuer-test")
    broker = CapabilityBroker(authority=authority, actions=(), audit_sink=audit_sink)
    session_mgr = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit_sink)
    engine = UniExecEngine(
        policy_broker=_AllowBroker(),
        backend=_CancellingBackend(),
        audit_sink=audit_sink,
        session_manager=session_mgr,
    )
    req = ExecutionRequest(
        source="print('hi')",
        task_id="task-cancel",
        actor_id="actor-1",
        requested_capabilities=frozenset({"workspace.read"}),
    )
    ctx = PolicyContext(actor_id="actor-1", task_id="task-cancel")
    with pytest.raises(KeyboardInterrupt):
        engine.execute(req, ctx, scope_by_capability={"workspace.read": "workspace"})

    records = audit_sink.snapshot()
    assert any(r.event_type == "EXECUTION_FINISHED" and r.outcome == "CANCELLED_OR_ABORTED" for r in records)
    assert any(r.event_type == "EXECUTION_SESSION" and r.outcome == "SESSION_CLOSED" for r in records)


def test_gap04_linux_config_rejects_system_subdirectories() -> None:
    for bad_dir in ("/etc/ssh", "/root/.ssh", "/var/log", "/sys/kernel"):
        with pytest.raises(ValueError, match="system root"):
            LinuxSandboxConfig(
                cgroup_parent="/sys/fs/cgroup/user.slice",
                workspace_ro_dir=bad_dir,
            )


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_gap05_large_source_stalled_workload_respects_timeout(tmp_path: Path) -> None:
    cgroup_parent = os.environ["UNIEXEC_LIVE_CGROUP_PARENT"]

    ws = tmp_path / "ws"
    ws.mkdir()
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            cgroup_parent=cgroup_parent,
            python_executable=_resolve_sandbox_python(),
            workspace_ro_dir=str(ws),
            allow_unverified_for_testing=True,
        ),
    )
    # > 64 KiB source payload that never reads stdin after header / loops forever
    large_code = "while True:\n    pass\n" + ("# pad\n" * 16_000)
    assert len(large_code.encode("utf-8")) > 90_000
    req = ExecutionRequest(
        source=large_code,
        task_id="task-large-timeout",
        actor_id="actor-1",
        timeout_seconds=1.0,
    )
    with pytest.raises(TimeoutError):
        backend.execute(req)


def test_gap06_session_close_does_not_mark_closed_if_revoke_fails(tmp_path: Path) -> None:
    class _FlakyAuthority(CapabilityAuthority):
        def __init__(self) -> None:
            super().__init__(b"c" * 32, "issuer-test")
            self.fail_once = True

        def revoke(self, grant_id: str) -> None:
            if self.fail_once:
                self.fail_once = False
                raise RuntimeError("transient revocation failure")
            super().revoke(grant_id)

    audit_sink = SQLiteAuditSink(str(tmp_path / "audit.db"), signing_key=b"a" * 32)
    auth = _FlakyAuthority()
    broker = CapabilityBroker(authority=auth, actions=(), audit_sink=audit_sink)
    mgr = ExecutionSessionManager(authority=auth, broker=broker, audit_sink=audit_sink)
    req = ExecutionRequest(
        source="x=1",
        task_id="t-close",
        actor_id="a-1",
        requested_capabilities=frozenset({"workspace.read"}),
    )
    dec = PolicyDecision(
        decision_id="d-1",
        effect=DecisionEffect.ALLOW,
        policy_version="test",
        granted_capabilities=frozenset({"workspace.read"}),
        actor_id=req.actor_id,
        task_id=req.task_id,
    )
    session = mgr.open(req, dec, {"workspace.read": "workspace"})
    session.activate()

    with pytest.raises(RuntimeError, match="transient"):
        session.close()
    assert session.state is not ExecutionSessionState.CLOSED

    session.close()
    assert session.state is ExecutionSessionState.CLOSED


def test_gap07_audit_redacts_secrets_and_key_creation_is_atomic(tmp_path: Path) -> None:
    key_path = tmp_path / "signing.key"
    k1 = _load_or_create_signing_key(key_path)
    k2 = _load_or_create_signing_key(key_path)
    assert k1 == k2
    assert (os.stat(key_path).st_mode & 0o777) == 0o600

    sink = SQLiteAuditSink(str(tmp_path / "audit.db"), signing_key=k1)
    sink.append(
        AuditRecord(
            event_id="evt-redact",
            task_id="t-1",
            actor_id="a-1",
            event_type="TEST",
            policy_version="1",
            decision_id=None,
            outcome="OK",
            details={"api_key": "super-secret-value", "action_id": "workspace.read"},
        )
    )
    snap = sink.snapshot()
    assert snap[0].details["api_key"] == "[REDACTED]"
    assert snap[0].details["action_id"] == "workspace.read"


def test_gap08_concurrent_writes_cannot_exceed_quota(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    gw = WorkspaceIOGateway(ws, max_file_bytes=600, max_total_bytes=1000)

    errors: list[Exception] = []

    def worker(idx: int) -> None:
        try:
            gw.write_text(f"f{idx}.txt", "x" * 450)
        except WorkspaceIOError as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    total_bytes = sum(p.stat().st_size for p in ws.iterdir() if p.is_file())
    assert total_bytes <= 1000
    assert len(errors) >= 3
