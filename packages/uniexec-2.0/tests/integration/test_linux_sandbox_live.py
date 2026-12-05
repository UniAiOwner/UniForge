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
