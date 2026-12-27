"""
UniExec Sandbox Adapter for UniVerify 2.0 (`UVM-R2`).

Replaces direct host `subprocess.run()` with fail-closed isolated execution
via `uniexec.platforms.linux.LinuxBubblewrapBackend`.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, List, Literal, Optional, Tuple

from univerify.execution.uniexec_helpers import (
    _resolve_target_within_workspace,
    build_execution_request,
    build_pytest_script,
    build_python_inline_script,
    build_unittest_script,
    classify_execution_result,
    compute_workspace_digest,
    parse_junit_xml,
)
from univerify.models import TestRunResult

__all__ = [
    "UniExecAdapter",
    "_resolve_target_within_workspace",
    "compute_workspace_digest",
]


class UniExecAdapter:
    """Fail-closed adapter routing UniVerify test execution into UniExec Bubblewrap."""

    @staticmethod
    def _build_backend(
        *,
        workspace_root: Path,
        timeout_sec: float,
        max_memory_bytes: int = 512 * 1024 * 1024,
        max_processes: int = 32,
        cpu_quota_us: int = 50_000,
        cpu_period_us: int = 100_000,
        require_pytest_runtime: bool = False,
        trusted_runtime_dir: Optional[str] = None,
    ) -> Tuple[Any, Optional[str]]:
        try:
            from uniexec.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig
            from uniexec.runtime import _resolve_sandbox_python, discover_delegated_cgroup_parent
        except ImportError as exc:
            return None, f"UNIEXEC_UNAVAILABLE: {exc}"

        cgroup_parent = discover_delegated_cgroup_parent()
        if not cgroup_parent:
            return None, "UNIEXEC_UNAVAILABLE: Delegated cgroup v2 parent is unavailable."

        resolved_rt_dir: Optional[str] = None
        python_exec = _resolve_sandbox_python()
        if require_pytest_runtime:
            try:
                from uniexec.trusted_runtime import DEFAULT_PYTEST_RUNTIME_DIR, verify_trusted_runtime
            except ImportError as exc:
                return None, f"INCOMPLETE|UNIEXEC_TRUSTED_RUNTIME_UNAVAILABLE|{exc}"

            candidate_rt = trusted_runtime_dir or os.environ.get("UNIEXEC_PYTEST_RUNTIME_DIR") or str(
                DEFAULT_PYTEST_RUNTIME_DIR
            )
            rt_res = verify_trusted_runtime(candidate_rt)
            if not rt_res.valid:
                return None, f"{rt_res.classification}|{rt_res.error_code}|{rt_res.reason}"
            resolved_rt_dir = rt_res.runtime_dir
            python_exec = rt_res.python_executable

        try:
            config = LinuxSandboxConfig(
                cgroup_parent=cgroup_parent,
                python_executable=python_exec,
                workspace_ro_dir=str(workspace_root),
                trusted_runtime_dir=resolved_rt_dir,
                enable_scratch_tmp=True,
                allow_unverified_for_testing=False,
                trust_mode="VERIFIED_LOCAL",
                max_timeout_seconds=float(timeout_sec),
                max_memory_bytes=max_memory_bytes,
                max_processes=max_processes,
                cpu_quota_us=cpu_quota_us,
                cpu_period_us=cpu_period_us,
            )
            backend = LinuxBubblewrapBackend(config)
            preflight = backend.preflight()
            if not preflight.ready:
                failed = ", ".join(c.name for c in preflight.failures)
                return None, f"UNIEXEC_PREFLIGHT_FAILED: {failed}"
            return backend, None
        except Exception as exc:
            return None, f"UNIEXEC_INIT_FAILED: {exc}"

    @staticmethod
    def _parse_junit_xml(xml_text: str) -> Tuple[int, int, int, int, List[str], Optional[str]]:
        """Parse JUnit XML strictly without regex heuristics."""
        return parse_junit_xml(xml_text)

    @classmethod
    def run_pytest(
        cls,
        test_path: str,
        *,
        cwd: Optional[str] = None,
        timeout_sec: int = 60,
        max_memory_bytes: int = 512 * 1024 * 1024,
    ) -> TestRunResult:
        """Execute pytest inside UniExec Bubblewrap and parse JUnit XML."""
        start = time.perf_counter()
        cmd_str = f"uniexec:pytest {test_path}"

        ws_root, target, path_err = _resolve_target_within_workspace(test_path, cwd)
        if path_err or ws_root is None or target is None:
            return TestRunResult(
                command=cmd_str,
                exit_code=2,
                passed=False,
                status="INVALID",
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary=path_err or "Invalid workspace/target path.",
                failures=[path_err or "INVALID_TARGET"],
            )

        pre_digest = compute_workspace_digest(ws_root)
        backend, init_err = cls._build_backend(
            workspace_root=ws_root,
            timeout_sec=float(timeout_sec),
            max_memory_bytes=max_memory_bytes,
            require_pytest_runtime=True,
        )
        if init_err or backend is None:
            err_status: Literal["INVALID", "INCOMPLETE"] = "INCOMPLETE"
            err_msg = init_err or "UniExec unavailable."
            err_failure = err_msg
            if "|" in err_msg:
                parts = err_msg.split("|", 2)
                if parts[0] == "INVALID":
                    err_status = "INVALID"
                elif parts[0] == "INCOMPLETE":
                    err_status = "INCOMPLETE"
                if parts[0] in ("INVALID", "INCOMPLETE"):
                    err_failure = f"{parts[1]}: {parts[2]}" if len(parts) == 3 else parts[1]
                    err_msg = parts[2] if len(parts) == 3 else parts[1]
            return TestRunResult(
                command=cmd_str,
                exit_code=1,
                passed=False,
                status=err_status,
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary=err_msg,
                failures=[err_failure],
                pre_workspace_digest=pre_digest,
            )

        req = build_execution_request(build_pytest_script(ws_root, target), "univerify-pytest", float(timeout_sec))
        return cls._execute_and_classify(
            backend=backend,
            request=req,
            cmd_str=cmd_str,
            ws_root=ws_root,
            pre_digest=pre_digest,
            mode="pytest",
            start=start,
        )

    @classmethod
    def run_unittest(
        cls,
        test_path: str,
        *,
        cwd: Optional[str] = None,
        timeout_sec: int = 60,
        max_memory_bytes: int = 512 * 1024 * 1024,
    ) -> TestRunResult:
        """Execute Python stdlib `unittest` inside UniExec Bubblewrap (`python -I`)."""
        start = time.perf_counter()
        cmd_str = f"uniexec:unittest {test_path}"

        ws_root, target, path_err = _resolve_target_within_workspace(test_path, cwd)
        if path_err or ws_root is None or target is None:
            return TestRunResult(
                command=cmd_str,
                exit_code=2,
                passed=False,
                status="INVALID",
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary=path_err or "Invalid workspace/target path.",
                failures=[path_err or "INVALID_TARGET"],
            )

        pre_digest = compute_workspace_digest(ws_root)
        backend, init_err = cls._build_backend(
            workspace_root=ws_root, timeout_sec=float(timeout_sec), max_memory_bytes=max_memory_bytes
        )
        if init_err or backend is None:
            return TestRunResult(
                command=cmd_str,
                exit_code=1,
                passed=False,
                status="INCOMPLETE",
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary=init_err or "UniExec unavailable.",
                failures=[init_err or "UNIEXEC_UNAVAILABLE"],
                pre_workspace_digest=pre_digest,
            )

        req = build_execution_request(build_unittest_script(ws_root, target), "univerify-unittest", float(timeout_sec))
        return cls._execute_and_classify(
            backend=backend,
            request=req,
            cmd_str=cmd_str,
            ws_root=ws_root,
            pre_digest=pre_digest,
            mode="unittest",
            start=start,
        )

    @classmethod
    def _execute_and_classify(
        cls,
        *,
        backend: Any,
        request: Any,
        cmd_str: str,
        ws_root: Path,
        pre_digest: str,
        mode: str,
        start: float,
    ) -> TestRunResult:
        return classify_execution_result(
            backend=backend,
            request=request,
            cmd_str=cmd_str,
            ws_root=ws_root,
            pre_digest=pre_digest,
            mode=mode,
            start=start,
        )

    @classmethod
    def run_python_inline(
        cls,
        inline_code: str,
        *,
        cwd: Optional[str] = None,
        timeout_sec: int = 60,
        max_memory_bytes: int = 512 * 1024 * 1024,
        script_file: Optional[str] = None,
    ) -> TestRunResult:
        """Execute `python -c ...` verification inside UniExec Bubblewrap."""
        start = time.perf_counter()
        ws_root = Path(cwd).resolve() if cwd else Path.cwd().resolve()
        cmd_str = "uniexec:python -c <inline>"
        pre_digest = compute_workspace_digest(ws_root)
        backend, init_err = cls._build_backend(
            workspace_root=ws_root, timeout_sec=float(timeout_sec), max_memory_bytes=max_memory_bytes
        )
        if init_err or backend is None:
            return TestRunResult(
                command=cmd_str,
                exit_code=1,
                passed=False,
                status="INCOMPLETE",
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary=init_err or "UniExec unavailable.",
                failures=[init_err or "UNIEXEC_UNAVAILABLE"],
                pre_workspace_digest=pre_digest,
            )
        req = build_execution_request(
            build_python_inline_script(ws_root, inline_code, script_file=script_file),
            "univerify-python-check",
            float(timeout_sec),
        )
        return cls._execute_and_classify(
            backend=backend,
            request=req,
            cmd_str=cmd_str,
            ws_root=ws_root,
            pre_digest=pre_digest,
            mode="python_check",
            start=start,
        )

    @classmethod
    def run_python_script(
        cls,
        script_path: str,
        *,
        cwd: Optional[str] = None,
        timeout_sec: int = 60,
        max_memory_bytes: int = 512 * 1024 * 1024,
    ) -> TestRunResult:
        """Execute `python <script.py>` verification inside UniExec Bubblewrap."""
        start = time.perf_counter()
        cmd_str = f"uniexec:python {script_path}"
        ws_root, target, err = _resolve_target_within_workspace(script_path, cwd)
        if err or ws_root is None or target is None:
            return TestRunResult(
                command=cmd_str,
                exit_code=2,
                passed=False,
                status="INVALID",
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary=err or "Invalid script target.",
                failures=[err or "PATH_TRAVERSAL_DENIED"],
            )
        inline_code = target.read_text(encoding="utf-8")
        return cls.run_python_inline(
            inline_code,
            cwd=str(ws_root),
            timeout_sec=timeout_sec,
            max_memory_bytes=max_memory_bytes,
            script_file=str(target),
        )

    @classmethod
    def run_mutation_batch(
        cls,
        workspace_root: Path,
        mutants: list[Any],
        *,
        per_mutant_timeout_sec: float = 5.0,
        sample_fast: bool = False,
    ) -> Any:
        from univerify.execution.mutation_runner import run_mutation_batch

        return run_mutation_batch(
            workspace_root,
            mutants,
            per_mutant_timeout_sec=per_mutant_timeout_sec,
            sample_fast=sample_fast,
        )
