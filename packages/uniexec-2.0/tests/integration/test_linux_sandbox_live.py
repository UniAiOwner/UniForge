from __future__ import annotations

import os
import sys

import pytest

from uniexec2.models import ExecutionRequest
from uniexec2.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig


_CGROUP_PARENT = os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT")
_LIVE_ENABLED = sys.platform == "linux" and bool(_CGROUP_PARENT)


@pytest.mark.skipif(
    not _LIVE_ENABLED,
    reason="set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent",
)
def test_live_bubblewrap_cgroup_and_seccomp_boundary() -> None:
    backend = LinuxBubblewrapBackend(
        LinuxSandboxConfig(
            cgroup_parent=_CGROUP_PARENT,
            allow_unverified_for_testing=True,
            max_memory_bytes=256 * 1024 * 1024,
            max_processes=16,
        )
    )
    request = ExecutionRequest(
        source=(
            "import ctypes, errno\n"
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
