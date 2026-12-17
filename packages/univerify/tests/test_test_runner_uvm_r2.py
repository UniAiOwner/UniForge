"""
UVM-R2 Unit & Adversarial Tests for UniExec-Backed TestRunner & UniExecAdapter.
"""

from __future__ import annotations

from pathlib import Path
import pytest

from univerify.execution.uniexec_adapter import UniExecAdapter
from univerify.test_runner import TestRunner


def _uniexec_available() -> bool:
    try:
        from uniexec.runtime import discover_delegated_cgroup_parent, _resolve_sandbox_python
        from uniexec.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig

        cg = discover_delegated_cgroup_parent()
        if not cg:
            return False
        cfg = LinuxSandboxConfig(cgroup_parent=cg, python_executable=_resolve_sandbox_python())
        return LinuxBubblewrapBackend(cfg).preflight().ready
    except Exception:
        return False


# ---------------------------------------------------------------------------
# 1. Fail-Closed Contract & Host Fallback Denial Tests
# ---------------------------------------------------------------------------

def test_arbitrary_host_command_is_denied():
    res = TestRunner.run_command(["bash", "-c", "id"])
    assert not res.passed
    assert res.status == "INVALID"
    assert "HOST_FALLBACK_DENIED" in res.failures


def test_uniexec_unavailable_returns_incomplete_never_host_fallback(tmp_path: Path, monkeypatch):
    tfile = tmp_path / "test_ok.py"
    tfile.write_text("import unittest\nclass T(unittest.TestCase):\n    def test_a(self): self.assertEqual(1, 1)\n")

    try:
        import uniexec.runtime as rt

        monkeypatch.setattr(rt, "discover_delegated_cgroup_parent", lambda: None)
    except ImportError as exc:
        pytest.skip(f"uniexec.runtime unavailable in isolated test: {exc}")
    res = TestRunner.run_unittest(str(tfile), cwd=str(tmp_path))
    assert not res.passed
    assert res.status == "INCOMPLETE"
    assert any("UNIEXEC_UNAVAILABLE" in f for f in res.failures)


def test_path_traversal_outside_workspace_denied(tmp_path: Path):
    outside = tmp_path.parent / "outside_escape.py"
    outside.write_text("def test_x(): pass\n")
    try:
        res = TestRunner.run_unittest(f"../{outside.name}", cwd=str(tmp_path))
        assert not res.passed
        assert res.status == "INVALID"
        assert any("PATH_ESCAPE_DENIED" in f for f in res.failures)
    finally:
        outside.unlink(missing_ok=True)


def test_junit_xml_parser_handles_failures_errors_and_malformed():
    xml = (
        '<testsuite tests="3" failures="1" errors="1" skipped="0">'
        '<testcase classname="t" name="ok"/>'
        '<testcase classname="t" name="bad"><failure message="boom"/></testcase>'
        '<testcase classname="t" name="err"><error message="import err"/></testcase>'
        '</testsuite>'
    )
    total, passed, fails, errs, msgs, err = UniExecAdapter._parse_junit_xml(xml)
    assert err is None
    assert total == 3 and passed == 1 and fails == 1 and errs == 1
    assert len(msgs) == 2

    _, _, _, _, _, bad_err = UniExecAdapter._parse_junit_xml("<broken")
    assert bad_err is not None


def test_toctou_workspace_modification_detected(tmp_path: Path, monkeypatch):
    tfile = tmp_path / "test_ok.py"
    tfile.write_text("def test_a(): assert True\n")

    class _MutatingBackend:
        security_profile = "mock-bwrap"

        def execute(self, request):
            tfile.write_text("def test_a(): assert False\n")

            class _R:
                stdout = '__UNIVERIFY_JSON__{"_univerify_status": "OK", "total": 1, "failures_cnt": 0, "errors_cnt": 0, "skipped_cnt": 0}'
                stderr = ""

            return _R()

    monkeypatch.setattr(
        UniExecAdapter, "_build_backend", staticmethod(lambda **kw: (_MutatingBackend(), None))
    )
    res = UniExecAdapter.run_unittest(str(tfile), cwd=str(tmp_path))
    assert not res.passed
    assert res.status == "INVALID"
    assert any("TOCTOU_DETECTED" in f for f in res.failures)
    assert res.pre_workspace_digest != res.post_workspace_digest


# ---------------------------------------------------------------------------
# 2. Live UniExec Bubblewrap Isolation Tests
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _uniexec_available(), reason="UniExec Bubblewrap/cgroup v2 not available")
def test_live_uniexec_unittest_passes_and_preserves_workspace_ro(tmp_path: Path):
    tfile = tmp_path / "test_math.py"
    tfile.write_text(
        "import unittest\n"
        "class MathTest(unittest.TestCase):\n"
        "    def test_add(self):\n"
        "        self.assertEqual(2 + 2, 4)\n"
    )
    res = TestRunner.run_unittest(str(tfile), cwd=str(tmp_path))
    assert res.passed
    assert res.status == "PASS"
    assert res.total_tests == 1
    assert res.passed_tests == 1
    assert res.failed_tests == 0
    assert res.pre_workspace_digest == res.post_workspace_digest
    assert res.sandbox_profile is not None


@pytest.mark.skipif(not _uniexec_available(), reason="UniExec Bubblewrap/cgroup v2 not available")
def test_live_uniexec_unittest_zero_tests_is_incomplete(tmp_path: Path):
    tfile = tmp_path / "test_empty.py"
    tfile.write_text("# no tests here\nx = 1\n")
    res = TestRunner.run_unittest(str(tfile), cwd=str(tmp_path))
    assert not res.passed
    assert res.status == "INCOMPLETE"
    assert res.total_tests == 0
    assert "ZERO_TESTS_DISCOVERED" in res.failures


@pytest.mark.skipif(not _uniexec_available(), reason="UniExec Bubblewrap/cgroup v2 not available")
def test_live_uniexec_blocks_workspace_write_and_network(tmp_path: Path):
    """Adversarial test: test trying to write to workspace or open outbound socket must fail inside bwrap."""
    tfile = tmp_path / "test_adversarial.py"
    tfile.write_text(
        "import pathlib, socket, unittest\n"
        "class AdversarialTest(unittest.TestCase):\n"
        "    def test_ro_workspace(self):\n"
        f"        with self.assertRaises(OSError):\n"
        f"            pathlib.Path({repr(str(tmp_path / 'pwned.txt'))}).write_text('x')\n"
        "    def test_no_network(self):\n"
        "        with self.assertRaises(OSError):\n"
        "            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
        "            s.settimeout(0.5)\n"
        "            s.connect(('1.1.1.1', 80))\n"
    )
    res = TestRunner.run_unittest(str(tfile), cwd=str(tmp_path))
    assert res.passed
    assert res.status == "PASS"
    assert res.passed_tests == 2
    assert not (tmp_path / "pwned.txt").exists()


@pytest.mark.skipif(not _uniexec_available(), reason="UniExec Bubblewrap/cgroup v2 not available")
def test_live_uniexec_timeout_returns_fail(tmp_path: Path):
    tfile = tmp_path / "test_hang.py"
    tfile.write_text(
        "import time, unittest\n"
        "class HangTest(unittest.TestCase):\n"
        "    def test_spin(self):\n"
        "        while True:\n"
        "            pass\n"
    )
    res = TestRunner.run_unittest(str(tfile), cwd=str(tmp_path), timeout_sec=1)
    assert not res.passed
    assert res.status == "FAIL"
    assert res.exit_code == 124


@pytest.mark.skipif(not _uniexec_available(), reason="UniExec Bubblewrap/cgroup v2 not available")
def test_live_uniexec_pytest_without_sandbox_pytest_returns_incomplete_no_host_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from uniexec.trusted_runtime import DEFAULT_TRUSTED_RUNTIME_ROOT

    monkeypatch.setenv(
        "UNIEXEC_PYTEST_RUNTIME_DIR",
        str(DEFAULT_TRUSTED_RUNTIME_ROOT / "_missing_pytest_runtime_test"),
    )
    tfile = tmp_path / "test_sample.py"
    tfile.write_text("def test_ok():\n    assert 1 == 1\n")
    res = TestRunner.run_pytest(str(tfile), cwd=str(tmp_path))
    assert not res.passed
    assert res.status == "INCOMPLETE"
    assert any(
        code in f
        for f in res.failures
        for code in ("RUNTIME_NOT_INSTALLED", "UNIEXEC_PYTEST_UNAVAILABLE")
    )
