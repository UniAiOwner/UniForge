"""
UV-C1 Live Bubblewrap Pytest Integration & Adversarial Tests (C1-LV-01..C1-LV-12).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from uniexec.runtime import discover_delegated_cgroup_parent
from uniexec.trusted_runtime import DEFAULT_PYTEST_RUNTIME_DIR, DEFAULT_TRUSTED_RUNTIME_ROOT
from univerify.execution.uniexec_adapter import UniExecAdapter


def _live_uvc1_available() -> bool:
    return (
        sys.platform.startswith("linux")
        and shutil.which("bwrap") is not None
        and discover_delegated_cgroup_parent() is not None
        and DEFAULT_PYTEST_RUNTIME_DIR.exists()
    )


pytestmark = pytest.mark.skipif(
    not _live_uvc1_available(),
    reason="Live Bubblewrap + cgroup v2 + UV-C1 trusted runtime required",
)


def test_c1_lv_01_live_bwrap_pytest_pass(tmp_path: Path) -> None:
    (tmp_path / "test_pass.py").write_text(
        "def test_ok():\n    assert 2 + 2 == 4\n",
        encoding="utf-8",
    )
    res = UniExecAdapter.run_pytest("test_pass.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "PASS"
    assert res.passed is True
    assert res.total_tests == 1
    assert res.passed_tests == 1
    assert res.failed_tests == 0
    assert res.execution_backend == "uniexec-bubblewrap"


def test_c1_lv_02_live_bwrap_pytest_fail_on_assertion(tmp_path: Path) -> None:
    (tmp_path / "test_fail.py").write_text(
        "def test_bad():\n    assert 2 + 2 == 5\n",
        encoding="utf-8",
    )
    res = UniExecAdapter.run_pytest("test_fail.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "FAIL"
    assert res.passed is False
    assert res.total_tests == 1
    assert res.failed_tests == 1
    assert any("test_bad" in f for f in res.failures)


def test_c1_lv_03_live_bwrap_pytest_zero_tests_is_incomplete(tmp_path: Path) -> None:
    (tmp_path / "test_empty.py").write_text(
        "def helper_not_a_test():\n    return 42\n",
        encoding="utf-8",
    )
    res = UniExecAdapter.run_pytest("test_empty.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "INCOMPLETE"
    assert res.passed is False
    assert res.total_tests == 0


def test_c1_lv_04_malformed_junit_xml_is_incomplete() -> None:
    total, passed, failed, errors, failures, parse_err = UniExecAdapter._parse_junit_xml(
        "<testsuite><broken"
    )
    assert total == 0
    assert parse_err is not None
    assert "Malformed JUnit XML" in parse_err


def test_c1_lv_05_missing_runtime_returns_incomplete_no_host_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "UNIEXEC_PYTEST_RUNTIME_DIR",
        str(DEFAULT_TRUSTED_RUNTIME_ROOT / "_nonexistent_uvc1_runtime"),
    )
    (tmp_path / "test_ok.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
    res = UniExecAdapter.run_pytest("test_ok.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "INCOMPLETE"
    assert res.passed is False
    assert any("RUNTIME_NOT_INSTALLED" in f for f in res.failures)


def test_c1_lv_06_unapproved_or_tampered_runtime_returns_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_rt = tmp_path / "untrusted_runtime"
    fake_rt.mkdir()
    monkeypatch.setenv("UNIEXEC_PYTEST_RUNTIME_DIR", str(fake_rt))
    (tmp_path / "test_ok.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
    res = UniExecAdapter.run_pytest("test_ok.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "INVALID"
    assert res.passed is False
    assert any("RUNTIME_PATH_UNTRUSTED" in f for f in res.failures)


def test_c1_lv_07_runtime_path_traversal_returns_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "UNIEXEC_PYTEST_RUNTIME_DIR",
        str(DEFAULT_TRUSTED_RUNTIME_ROOT / "python-pytest" / ".." / "other"),
    )
    (tmp_path / "test_ok.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
    res = UniExecAdapter.run_pytest("test_ok.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "INVALID"
    assert res.passed is False
    assert any("RUNTIME_PATH_TRAVERSAL" in f for f in res.failures)


def test_c1_lv_08_host_fallback_blocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "UNIEXEC_PYTEST_RUNTIME_DIR",
        str(DEFAULT_TRUSTED_RUNTIME_ROOT / "_nonexistent_uvc1_runtime"),
    )

    def _forbid_host_pytest(*args, **kwargs):
        cmd = args[0] if args else kwargs.get("args", [])
        if any("pytest" in str(part) for part in (cmd if isinstance(cmd, (list, tuple)) else [cmd])):
            raise AssertionError("Host-side pytest fallback attempted!")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", _forbid_host_pytest)
    (tmp_path / "test_ok.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
    res = UniExecAdapter.run_pytest("test_ok.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "INCOMPLETE"
    assert res.passed is False


def test_c1_lv_09_network_denied_inside_bwrap_pytest(tmp_path: Path) -> None:
    (tmp_path / "test_net.py").write_text(
        "import socket\n"
        "def test_network_blocked():\n"
        "    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
        "    s.settimeout(1.0)\n"
        "    try:\n"
        "        s.connect(('1.1.1.1', 80))\n"
        "        assert False, 'Network unexpectedly reachable'\n"
        "    except OSError:\n"
        "        assert True\n"
        "    finally:\n"
        "        s.close()\n",
        encoding="utf-8",
    )
    res = UniExecAdapter.run_pytest("test_net.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "PASS"
    assert res.passed is True


def test_c1_lv_10_write_to_trusted_runtime_denied_inside_bwrap(tmp_path: Path) -> None:
    probe = DEFAULT_PYTEST_RUNTIME_DIR / "runtime" / "evil_write.txt"
    (tmp_path / "test_ro.py").write_text(
        "import errno\n"
        "def test_runtime_is_readonly():\n"
        "    try:\n"
        f"        open({repr(str(probe))}, 'w').write('x')\n"
        "        assert False, 'Trusted runtime was writable!'\n"
        "    except OSError as exc:\n"
        "        assert exc.errno == errno.EROFS\n",
        encoding="utf-8",
    )
    res = UniExecAdapter.run_pytest("test_ro.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "PASS"
    assert res.passed is True


def test_c1_lv_11_plugin_autoload_disabled_inside_bwrap(tmp_path: Path) -> None:
    (tmp_path / "test_plugins.py").write_text(
        "import os\n"
        "def test_autoload_disabled():\n"
        "    assert os.environ.get('PYTEST_DISABLE_PLUGIN_AUTOLOAD') == '1'\n",
        encoding="utf-8",
    )
    res = UniExecAdapter.run_pytest("test_plugins.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "PASS"
    assert res.passed is True


def test_c1_lv_12_host_env_not_leaked_inside_bwrap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UNIVERIFY_HOST_SECRET_CANARY", "super_secret_123")
    monkeypatch.setenv("PYTHONPATH", "/tmp/evil_host_pythonpath")
    (tmp_path / "test_env.py").write_text(
        "import os, sys\n"
        "def test_env_clean():\n"
        "    assert 'UNIVERIFY_HOST_SECRET_CANARY' not in os.environ\n"
        "    assert 'PYTHONPATH' not in os.environ\n"
        "    assert '/tmp/evil_host_pythonpath' not in sys.path\n",
        encoding="utf-8",
    )
    res = UniExecAdapter.run_pytest("test_env.py", cwd=str(tmp_path), timeout_sec=15)
    assert res.status == "PASS"
    assert res.passed is True
