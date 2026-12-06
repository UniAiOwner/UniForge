from __future__ import annotations

import os
import sys

import pytest

from uniexec2.models import ExecutionRequest
from uniexec2.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_bubblewrap_cgroup_and_seccomp_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cgroup_parent = os.environ["UNIEXEC_LIVE_CGROUP_PARENT"]
    monkeypatch.setenv("UNIEXEC_TEST_HOST_SECRET", "must-not-enter-sandbox")
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            cgroup_parent=cgroup_parent,
            allow_unverified_for_testing=True,
            max_memory_bytes=256 * 1024 * 1024,
            max_processes=16,
        )
    )
    request = ExecutionRequest(
        source=(
            "import ctypes, errno, os\n"
            "assert 'UNIEXEC_TEST_HOST_SECRET' not in os.environ\n"
            "assert not os.path.exists('/etc/passwd')\n"
            "try:\n"
            "    open('/uniexec-write-probe', 'w').write('blocked')\n"
            "except OSError:\n"
            "    pass\n"
            "else:\n"
            "    raise AssertionError('sandbox root is writable')\n"
            "libc = ctypes.CDLL(None, use_errno=True)\n"
            "result = libc.unshare(0x00020000)\n"
            "assert result == -1\n"
            "assert ctypes.get_errno() == errno.EPERM\n"
            "print('live-sandbox-ok')\n"
        ),
        actor_id="live-test",
        task_id="live-sandbox-test",
        timeout_seconds=5.0,
    )
    result = backend.execute(request)
    assert result.stdout.strip() == "live-sandbox-ok"


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_bubblewrap_preserves_session_rpc_socket_in_workload() -> None:
    """Verify the host socketpair endpoint reaches fd 3 inside real Bubblewrap."""
    from uniexec2.audit import InMemoryAuditSink
    from uniexec2.broker import CapabilityBroker
    from uniexec2.capabilities import CapabilityAuthority
    from uniexec2.policy import DecisionEffect, PolicyDecision
    from uniexec2.session import ExecutionSessionManager

    actor_id = "live-rpc-actor"
    task_id = "live-rpc-fd-pass-through"
    request = ExecutionRequest(
        source=(
            "import os, socket\n"
            "assert os.environ.get('UNIEXEC_RPC_FD') == '3'\n"
            "rpc = socket.socket(fileno=3)\n"
            "assert rpc.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) == socket.SOCK_STREAM\n"
            "rpc.getpeername()  # Must be a connected socketpair endpoint.\n"
            "rpc.close()\n"
            "print('live-rpc-channel-connected')\n"
        ),
        actor_id=actor_id,
        task_id=task_id,
        timeout_seconds=5.0,
    )
    audit = InMemoryAuditSink()
    authority = CapabilityAuthority(b"live-rpc-test-key-material-32-bytes!", issuer_id="live-rpc-test")
    broker = CapabilityBroker(authority, [], audit_sink=audit)
    manager = ExecutionSessionManager(
        authority=authority,
        broker=broker,
        audit_sink=audit,
    )
    decision = PolicyDecision(
        decision_id="live-rpc-fd-pass-through",
        effect=DecisionEffect.ALLOW,
        policy_version="live-rpc-test",
        granted_capabilities=frozenset(),
        actor_id=actor_id,
        task_id=task_id,
    )
    session = manager.open(request, decision, {})
    session.activate()
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            cgroup_parent=os.environ["UNIEXEC_LIVE_CGROUP_PARENT"],
            allow_unverified_for_testing=True,
        )
    )
    try:
        result = backend.execute_with_session(request, session)
    finally:
        session.close()

    assert result.stdout.strip() == "live-rpc-channel-connected"
    assert any(
        record.event_type == "EXECUTION_SESSION" and record.outcome == "SESSION_CLOSED"
        for record in audit.snapshot()
    )


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_bubblewrap_rpc_request_response_round_trip() -> None:
    """Task 3.3: Verify real framed-JSON RPC request/response between Bubblewrap and host broker."""
    from uniexec2.audit import InMemoryAuditSink
    from uniexec2.broker import CapabilityBroker, HostAction
    from uniexec2.capabilities import CapabilityAuthority
    from uniexec2.policy import DecisionEffect, PolicyDecision
    from uniexec2.session import ExecutionSessionManager

    actor_id = "live-rpc-roundtrip-actor"
    task_id = "live-rpc-roundtrip-task"
    observed_calls: list[str] = []
    action = HostAction(
        action_id="memory.read",
        capability="memory.read",
        resolve_scope=lambda args: str(args.get("namespace", "")),
        handler=lambda args: (
            observed_calls.append(str(args["namespace"])),
            {"value": f"echo:{args['namespace']}"},
        )[1],
    )
    request = ExecutionRequest(
        source=(
            "res = uniexec_rpc('memory.read', {'namespace': 'project/uniretail'})\n"
            "assert res == {'value': 'echo:project/uniretail'}, res\n"
            "try:\n"
            "    uniexec_rpc('unknown.action', {})\n"
            "except RuntimeError as exc:\n"
            "    assert 'unknown' in str(exc).lower() or 'denied' in str(exc).lower(), str(exc)\n"
            "else:\n"
            "    raise AssertionError('unknown action should have been denied')\n"
            "print('live-rpc-roundtrip-ok')\n"
        ),
        actor_id=actor_id,
        task_id=task_id,
        requested_capabilities=frozenset({"memory.read"}),
        timeout_seconds=5.0,
    )
    audit = InMemoryAuditSink()
    authority = CapabilityAuthority(b"live-rpc-test-key-material-32-bytes!", issuer_id="live-rpc-test")
    broker = CapabilityBroker(authority, [action], audit_sink=audit)
    manager = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
    decision = PolicyDecision(
        decision_id="live-rpc-roundtrip-decision",
        effect=DecisionEffect.ALLOW,
        policy_version="live-rpc-test",
        granted_capabilities=frozenset({"memory.read"}),
        actor_id=actor_id,
        task_id=task_id,
    )
    session = manager.open(request, decision, {"memory.read": "project/uniretail"})
    session.activate()
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            cgroup_parent=os.environ["UNIEXEC_LIVE_CGROUP_PARENT"],
            allow_unverified_for_testing=True,
        )
    )
    try:
        result = backend.execute_with_session(request, session)
    finally:
        session.close()

    assert result.stdout.strip() == "live-rpc-roundtrip-ok"
    assert observed_calls == ["project/uniretail"]
    assert any(
        record.event_type == "HOST_ACTION" and record.outcome == "COMPLETED"
        for record in audit.snapshot()
    )


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_bubblewrap_session_lifecycle_revocation() -> None:
    """Task 3.4: Verify inactive sessions reject execution and close revokes grants."""
    from uniexec2.audit import InMemoryAuditSink
    from uniexec2.broker import CapabilityBroker, HostAction
    from uniexec2.capabilities import CapabilityAuthority, CapabilityError
    from uniexec2.platforms.linux import LinuxIsolationUnavailable
    from uniexec2.policy import DecisionEffect, PolicyDecision
    from uniexec2.session import ExecutionSessionManager

    actor_id = "live-session-actor"
    task_id = "live-session-task"
    action = HostAction(
        action_id="memory.read",
        capability="memory.read",
        resolve_scope=lambda args: str(args.get("namespace", "")),
        handler=lambda args: {"ok": True},
    )
    request = ExecutionRequest(
        source="print(uniexec_rpc('memory.read', {'namespace': 'project/uniretail'})['ok'])\n",
        actor_id=actor_id,
        task_id=task_id,
        requested_capabilities=frozenset({"memory.read"}),
        timeout_seconds=5.0,
    )
    audit = InMemoryAuditSink()
    authority = CapabilityAuthority(b"live-rpc-test-key-material-32-bytes!", issuer_id="live-rpc-test")
    broker = CapabilityBroker(authority, [action], audit_sink=audit)
    manager = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
    decision = PolicyDecision(
        decision_id="live-session-decision",
        effect=DecisionEffect.ALLOW,
        policy_version="live-rpc-test",
        granted_capabilities=frozenset({"memory.read"}),
        actor_id=actor_id,
        task_id=task_id,
    )
    session = manager.open(request, decision, {"memory.read": "project/uniretail"})
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            cgroup_parent=os.environ["UNIEXEC_LIVE_CGROUP_PARENT"],
            allow_unverified_for_testing=True,
        )
    )
    with pytest.raises(LinuxIsolationUnavailable):
        backend.execute_with_session(request, session)

    session.activate()
    try:
        result = backend.execute_with_session(request, session)
        assert result.stdout.strip() == "True"
    finally:
        session.close()

    with pytest.raises(CapabilityError):
        session.dispatch("memory.read", {"namespace": "project/uniretail"})
    assert any(
        record.event_type == "EXECUTION_SESSION" and record.outcome == "SESSION_CLOSED"
        for record in audit.snapshot()
    )


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_bubblewrap_scope_denial_and_cleanup() -> None:
    """Task 3.5: Verify unauthorized scope never invokes host handler and cgroup is cleaned up."""
    from pathlib import Path

    from uniexec2.audit import InMemoryAuditSink
    from uniexec2.broker import CapabilityBroker, HostAction
    from uniexec2.capabilities import CapabilityAuthority
    from uniexec2.policy import DecisionEffect, PolicyDecision
    from uniexec2.session import ExecutionSessionManager

    cgroup_parent = Path(os.environ["UNIEXEC_LIVE_CGROUP_PARENT"])
    before_children = {p.name for p in cgroup_parent.iterdir() if p.is_dir()}
    handler_invoked = False

    def handle_read(args: object) -> dict[str, str]:
        nonlocal handler_invoked
        handler_invoked = True
        return {"status": "unexpected"}

    action = HostAction(
        action_id="memory.read",
        capability="memory.read",
        resolve_scope=lambda args: str(args.get("namespace", "")),
        handler=handle_read,
    )
    request = ExecutionRequest(
        source=(
            "try:\n"
            "    uniexec_rpc('memory.read', {'namespace': 'secret/admin'})\n"
            "except RuntimeError as exc:\n"
            "    print('denied-cleanly')\n"
            "else:\n"
            "    raise AssertionError('scope escalation should be denied')\n"
        ),
        actor_id="live-scope-actor",
        task_id="live-scope-task",
        requested_capabilities=frozenset({"memory.read"}),
        timeout_seconds=5.0,
    )
    audit = InMemoryAuditSink()
    authority = CapabilityAuthority(b"live-rpc-test-key-material-32-bytes!", issuer_id="live-rpc-test")
    broker = CapabilityBroker(authority, [action], audit_sink=audit)
    manager = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
    decision = PolicyDecision(
        decision_id="live-scope-decision",
        effect=DecisionEffect.ALLOW,
        policy_version="live-rpc-test",
        granted_capabilities=frozenset({"memory.read"}),
        actor_id="live-scope-actor",
        task_id="live-scope-task",
    )
    session = manager.open(request, decision, {"memory.read": "project/uniretail"})
    session.activate()
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            cgroup_parent=str(cgroup_parent),
            allow_unverified_for_testing=True,
        )
    )
    try:
        result = backend.execute_with_session(request, session)
    finally:
        session.close()

    after_children = {p.name for p in cgroup_parent.iterdir() if p.is_dir()}
    assert result.stdout.strip() == "denied-cleanly"
    assert handler_invoked is False
    assert after_children == before_children


@pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_engine_end_to_end_with_sqlite_audit(tmp_path: object) -> None:
    """Verify full UniExecEngine -> Policy -> Session -> Bubblewrap RPC -> SQLiteAuditSink flow."""
    from pathlib import Path

    from uniexec2.audit import SQLiteAuditSink
    from uniexec2.broker import CapabilityBroker, HostAction
    from uniexec2.capabilities import CapabilityAuthority
    from uniexec2.engine import UniExecEngine
    from uniexec2.models import ExecutionStatus
    from uniexec2.policy import ExecutionPolicy, PolicyBroker, PolicyContext
    from uniexec2.session import ExecutionSessionManager

    db_path = Path(str(tmp_path)) / "live_audit.db"
    audit = SQLiteAuditSink(str(db_path), b"live-sqlite-audit-signing-key-32!")
    authority = CapabilityAuthority(b"live-engine-test-key-32-bytes-ok!", issuer_id="live-engine-test")
    action = HostAction(
        action_id="memory.read",
        capability="memory.read",
        resolve_scope=lambda args: str(args.get("namespace", "")),
        handler=lambda args: {"namespace": args["namespace"], "status": "verified"},
    )
    broker = CapabilityBroker(authority, [action], audit_sink=audit)
    session_manager = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
    policy = ExecutionPolicy(allowed_capabilities=frozenset({"memory.read"}))
    engine = UniExecEngine(
        policy_broker=PolicyBroker(policy),
        backend=LinuxBubblewrapBackend(
            LinuxSandboxConfig(
                cgroup_parent=os.environ["UNIEXEC_LIVE_CGROUP_PARENT"],
                allow_unverified_for_testing=True,
            )
        ),
        audit_sink=audit,
        session_manager=session_manager,
    )
    request = ExecutionRequest(
        source=(
            "out = uniexec_rpc('memory.read', {'namespace': 'project/uniforge'})\n"
            "assert out == {'namespace': 'project/uniforge', 'status': 'verified'}, out\n"
            "print('live-engine-e2e-ok')\n"
        ),
        actor_id="live-engine-actor",
        task_id="live-engine-task",
        requested_capabilities=frozenset({"memory.read"}),
        timeout_seconds=5.0,
    )
    context = PolicyContext(actor_id="live-engine-actor", task_id="live-engine-task")
    result = engine.execute(
        request,
        context,
        scope_by_capability={"memory.read": "project/uniforge"},
    )
    assert result.status == ExecutionStatus.SUCCESS
    assert result.stdout.strip() == "live-engine-e2e-ok"
    audit.verify_chain()
