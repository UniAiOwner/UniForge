"""Phase 7 adversarial security verification suite for live Linux Bubblewrap isolation."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import pytest

from uniexec.audit import InMemoryAuditSink
from uniexec.broker import CapabilityBroker
from uniexec.capabilities import CapabilityAuthority
from uniexec.compat import CompatUniExecEngine
from uniexec.io_gateway import WorkspaceIOGateway
from uniexec.models import ExecutionRequest
from uniexec.platforms.cgroups import CgroupV2Lease, CgroupV2Manager
from uniexec.platforms.linux import (
    LinuxBubblewrapBackend,
    LinuxSandboxConfig,
    OutputLimitExceeded,
)
from uniexec.policy import ExecutionPolicy, PolicyBroker
from uniexec.runtime import _resolve_sandbox_python
from uniexec.session import ExecutionSessionManager

pytestmark = pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"),
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)


def _live_config(**overrides: Any) -> LinuxSandboxConfig:
    params: dict[str, Any] = {
        "cgroup_parent": os.environ["UNIEXEC_LIVE_CGROUP_PARENT"],
        "allow_unverified_for_testing": True,
        "python_executable": _resolve_sandbox_python(),
    }
    params.update(overrides)
    return LinuxSandboxConfig(**params)


def _track_cgroup_leases(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Record every cgroup lease path created during the current test."""
    created: list[Path] = []
    orig_create = CgroupV2Manager.create

    def tracked_create(self: CgroupV2Manager) -> CgroupV2Lease:
        lease = orig_create(self)
        created.append(lease.path)
        return lease

    monkeypatch.setattr(CgroupV2Manager, "create", tracked_create)
    return created


def test_adversarial_clearenv_hides_host_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "super-secret-aws-key")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-adversarial-test-secret")
    backend = LinuxBubblewrapBackend(_live_config())
    res = backend.execute(
        ExecutionRequest(
            source=(
                "import os\n"
                "assert 'AWS_SECRET_ACCESS_KEY' not in os.environ\n"
                "assert 'OPENAI_API_KEY' not in os.environ\n"
                "assert os.environ.get('HOME') == '/nonexistent'\n"
                "print('env-clean')\n"
            ),
            actor_id="adv-test",
            task_id="adv-env",
        )
    )
    assert res.stdout.strip() == "env-clean"


def test_adversarial_filesystem_isolation_blocks_host_paths_and_writes() -> None:
    backend = LinuxBubblewrapBackend(_live_config())
    res = backend.execute(
        ExecutionRequest(
            source=(
                "import os\n"
                "assert not os.path.exists('/etc/passwd')\n"
                "assert not os.path.exists('/home')\n"
                "for target in ('/escape.txt', '/usr/escape.txt'):\n"
                "    try:\n"
                "        with open(target, 'w') as f:\n"
                "            f.write('x')\n"
                "        raise AssertionError('write succeeded unexpectedly')\n"
                "    except OSError:\n"
                "        pass\n"
                "print('fs-isolated')\n"
            ),
            actor_id="adv-test",
            task_id="adv-fs",
        )
    )
    assert res.stdout.strip() == "fs-isolated"


def test_adversarial_network_namespace_blocks_outbound_sockets() -> None:
    backend = LinuxBubblewrapBackend(_live_config())
    res = backend.execute(
        ExecutionRequest(
            source=(
                "import socket\n"
                "s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
                "s.settimeout(0.5)\n"
                "try:\n"
                "    s.connect(('1.1.1.1', 53))\n"
                "    raise AssertionError('outbound network unexpectedly succeeded')\n"
                "except OSError:\n"
                "    print('net-blocked')\n"
                "finally:\n"
                "    s.close()\n"
            ),
            actor_id="adv-test",
            task_id="adv-net",
        )
    )
    assert res.stdout.strip() == "net-blocked"


def test_adversarial_seccomp_and_no_new_privs_enforced() -> None:
    backend = LinuxBubblewrapBackend(_live_config())
    res = backend.execute(
        ExecutionRequest(
            source=(
                "import ctypes, errno\n"
                "libc = ctypes.CDLL(None, use_errno=True)\n"
                "# PR_GET_NO_NEW_PRIVS == 39\n"
                "assert libc.prctl(39, 0, 0, 0, 0) == 1\n"
                "# ptrace(PTRACE_TRACEME=0) must fail with EPERM via seccomp\n"
                "rc = libc.ptrace(0, 0, 0, 0)\n"
                "err = ctypes.get_errno()\n"
                "assert rc == -1 and err == errno.EPERM, (rc, err)\n"
                "print('seccomp-enforced')\n"
            ),
            actor_id="adv-test",
            task_id="adv-seccomp",
        )
    )
    assert res.stdout.strip() == "seccomp-enforced"


def test_adversarial_fork_bomb_capped_by_cgroup_pids_and_cleaned_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parent = Path(os.environ["UNIEXEC_LIVE_CGROUP_PARENT"])
    pid_prefix = f"uniexec-{os.getpid()}-"
    before = {p.name for p in parent.iterdir() if p.name.startswith(pid_prefix)}
    created_leases = _track_cgroup_leases(monkeypatch)
    backend = LinuxBubblewrapBackend(_live_config(max_processes=8))
    res = backend.execute(
        ExecutionRequest(
            source=(
                "import os\n"
                "children = []\n"
                "blocked = False\n"
                "for _ in range(32):\n"
                "    try:\n"
                "        pid = os.fork()\n"
                "    except OSError:\n"
                "        blocked = True\n"
                "        break\n"
                "    if pid == 0:\n"
                "        os._exit(0)\n"
                "    children.append(pid)\n"
                "for pid in children:\n"
                "    os.waitpid(pid, 0)\n"
                "assert blocked\n"
                "print('fork-capped')\n"
            ),
            actor_id="adv-test",
            task_id="adv-fork",
            timeout_seconds=3.0,
        )
    )
    assert res.stdout.strip() == "fork-capped"
    assert len(created_leases) == 1
    assert all(not p.exists() for p in created_leases)
    after = {p.name for p in parent.iterdir() if p.name.startswith(pid_prefix)}
    assert after == before


def test_adversarial_memory_exhaustion_is_contained() -> None:
    backend = LinuxBubblewrapBackend(_live_config(max_memory_bytes=64 * 1024 * 1024))
    with pytest.raises((RuntimeError, Exception)):
        backend.execute(
            ExecutionRequest(
                source="_ = bytearray(256 * 1024 * 1024)\n",
                actor_id="adv-test",
                task_id="adv-mem",
                timeout_seconds=3.0,
            )
        )


def test_adversarial_output_flood_and_timeout_clean_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parent = Path(os.environ["UNIEXEC_LIVE_CGROUP_PARENT"])
    pid_prefix = f"uniexec-{os.getpid()}-"
    before = {p.name for p in parent.iterdir() if p.name.startswith(pid_prefix)}
    created_leases = _track_cgroup_leases(monkeypatch)

    flood_backend = LinuxBubblewrapBackend(_live_config(max_output_bytes=4096))
    with pytest.raises(OutputLimitExceeded):
        flood_backend.execute(
            ExecutionRequest(
                source="print('A' * 65536)\n",
                actor_id="adv-test",
                task_id="adv-flood",
                timeout_seconds=3.0,
            )
        )

    timeout_backend = LinuxBubblewrapBackend(_live_config(max_timeout_seconds=0.5))
    with pytest.raises(TimeoutError):
        timeout_backend.execute(
            ExecutionRequest(
                source="while True:\n    pass\n",
                actor_id="adv-test",
                task_id="adv-timeout",
                timeout_seconds=0.5,
            )
        )

    assert len(created_leases) == 2
    assert all(not p.exists() for p in created_leases)
    after = {p.name for p in parent.iterdir() if p.name.startswith(pid_prefix)}
    assert after == before


def test_adversarial_rpc_blocks_workspace_escape_and_ungranted_actions(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "host_secret.txt"
    outside.write_text("do-not-leak", encoding="utf-8")
    (ws / "escape_link").symlink_to(outside)

    audit = InMemoryAuditSink()
    authority = CapabilityAuthority(b"adv-rpc-key-32-bytes-ok-12345678", issuer_id="adv")
    actions = WorkspaceIOGateway(ws).build_host_actions(scope="workspace")
    broker = CapabilityBroker(authority, actions, audit_sink=audit)
    manager = ExecutionSessionManager(authority=authority, broker=broker, audit_sink=audit)
    policy = ExecutionPolicy(allowed_capabilities=frozenset({"workspace.read"}))
    compat = CompatUniExecEngine(
        policy_broker=PolicyBroker(policy),
        backend=LinuxBubblewrapBackend(_live_config()),
        audit_sink=audit,
        session_manager=manager,
        include_prelude_stubs=False,
    )
    res = compat.execute(
        (
            "errors = []\n"
            "for action, args in [\n"
            "    ('workspace.read', {'path': '../host_secret.txt'}),\n"
            "    ('workspace.read', {'path': 'escape_link'}),\n"
            "    ('workspace.write', {'path': 'pwn.txt', 'content': 'no'}),\n"
            "]:\n"
            "    try:\n"
            "        uniexec_rpc(action, args)\n"
            "        raise AssertionError('escape succeeded')\n"
            "    except RuntimeError as exc:\n"
            "        msg = str(exc)\n"
            "        assert 'do-not-leak' not in msg\n"
            "        errors.append(msg.split(':')[0])\n"
            "result = errors\n"
        ),
        timeout_seconds=5.0,
        requested_capabilities=frozenset({"workspace.read"}),
        scope_by_capability={"workspace.read": "workspace"},
    )
    assert res.status == "SUCCESS"
    assert res.result == ["ACTION_FAILED", "ACTION_FAILED", "ACTION_DENIED"]
