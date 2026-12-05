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
