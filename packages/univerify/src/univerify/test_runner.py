"""
UniVerify Level 4: Isolated Test Harness Runner (`UVM-R2`)
===========================================================
Executes test suites strictly inside the UniExec Bubblewrap sandbox via
`UniExecAdapter`. Direct host `subprocess.run()` execution is removed and
host fallback is unconditionally DENIED.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from univerify.execution.uniexec_adapter import UniExecAdapter
from univerify.models import TestRunResult


class TestRunner:
    """
    Fail-closed test runner backed by UniExec isolation.
    Never falls back to unsandboxed host subprocess execution.
    """

    @staticmethod
    def run_command(
        cmd: List[str],
        cwd: Optional[str] = None,
        timeout_sec: int = 120,
    ) -> TestRunResult:
        """
        Route supported Python unittest/pytest/python verification commands through UniExec.
        Arbitrary host commands and implicit host fallbacks are DENIED.
        """
        cmd_str = " ".join(cmd)
        if not cmd:
            return TestRunResult(
                command=cmd_str,
                exit_code=2,
                passed=False,
                status="INVALID",
                output_summary="Empty command rejected.",
                failures=["INVALID_COMMAND"],
            )

        exe_name = Path(cmd[0]).name.lower()
        if exe_name == "pytest":
            target = cmd[-1] if len(cmd) > 1 else "."
            return UniExecAdapter.run_pytest(target, cwd=cwd, timeout_sec=timeout_sec)

        is_python = exe_name.startswith("python") or exe_name == "py"
        if is_python:
            # Recognize [python, -m, unittest|pytest, target]
            if "-m" in cmd:
                m_idx = cmd.index("-m")
                if m_idx + 2 < len(cmd):
                    mod = cmd[m_idx + 1]
                    target = cmd[-1]
                    if mod == "pytest":
                        return UniExecAdapter.run_pytest(target, cwd=cwd, timeout_sec=timeout_sec)
                    if mod == "unittest":
                        return UniExecAdapter.run_unittest(target, cwd=cwd, timeout_sec=timeout_sec)
            # Recognize [python, -c, <inline_code>]
            if "-c" in cmd:
                c_idx = cmd.index("-c")
                if c_idx + 1 < len(cmd):
                    return UniExecAdapter.run_python_inline(
                        cmd[c_idx + 1], cwd=cwd, timeout_sec=timeout_sec
                    )
            # Recognize [python, <script.py>]
            if len(cmd) == 2 and not cmd[1].startswith("-"):
                return UniExecAdapter.run_python_script(cmd[1], cwd=cwd, timeout_sec=timeout_sec)

        return TestRunResult(
            command=cmd_str,
            exit_code=126,
            passed=False,
            status="INVALID",
            output_summary=(
                "HOST_FALLBACK_DENIED: Direct host subprocess execution is forbidden. "
                "Only UniExec-isolated unittest/pytest targets are permitted."
            ),
            failures=["HOST_FALLBACK_DENIED"],
        )

    @classmethod
    def run_pytest(
        cls,
        test_path: str,
        cwd: Optional[str] = None,
        timeout_sec: int = 60,
    ) -> TestRunResult:
        """Execute pytest inside UniExec Bubblewrap with JUnit XML parsing."""
        return UniExecAdapter.run_pytest(test_path, cwd=cwd, timeout_sec=timeout_sec)

    @classmethod
    def run_unittest(
        cls,
        test_path: str,
        cwd: Optional[str] = None,
        timeout_sec: int = 60,
    ) -> TestRunResult:
        """Execute Python stdlib unittest inside UniExec Bubblewrap."""
        return UniExecAdapter.run_unittest(test_path, cwd=cwd, timeout_sec=timeout_sec)
