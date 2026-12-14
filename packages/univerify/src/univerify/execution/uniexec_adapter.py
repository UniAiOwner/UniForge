"""
UniExec Sandbox Adapter for UniVerify 2.0 (`UVM-R2`).

Replaces direct host `subprocess.run()` with fail-closed isolated execution
via `uniexec.platforms.linux.LinuxBubblewrapBackend`:
- Read-only workspace mount (`workspace_ro_dir`)
- Isolated scratch `/tmp` (`enable_scratch_tmp=True`)
- Network isolation (`--unshare-all`)
- Cgroup v2 CPU/memory/PIDs & timeout enforcement
- Structured JUnit XML / JSON test result parsing (no output truncation heuristics)
- Pre/post workspace SHA-256 digest verification (TOCTOU protection)
- Zero host fallback (`DENY`)
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from typing import Literal

logger = logging.getLogger(__name__)
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

from univerify.models import TestRunResult

_IGNORED_DIGEST_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def compute_workspace_digest(workspace_root: Path) -> str:
    """Compute deterministic SHA-256 over all regular files in `workspace_root`."""
    h = hashlib.sha256()
    root = workspace_root.resolve()
    if not root.is_dir():
        return ""
    file_paths: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in _IGNORED_DIGEST_DIRS)
        for fname in sorted(filenames):
            fpath = Path(dirpath) / fname
            if fpath.is_file() and not fpath.is_symlink():
                file_paths.append(fpath)
    for fpath in sorted(file_paths):
        rel = fpath.relative_to(root).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(fpath.read_bytes())
        h.update(b"\x00")
    return h.hexdigest()


def _resolve_target_within_workspace(
    test_path: str, cwd: Optional[str]
) -> Tuple[Optional[Path], Optional[Path], Optional[str]]:
    """
    Validate and resolve `workspace_root` and `target_path` without allowing
    path traversal or symlink escapes outside `workspace_root`.
    Returns `(workspace_root, resolved_target, error_reason)`.
    """
    raw_target = Path(test_path)
    base_dir = Path(cwd).resolve() if cwd else Path.cwd().resolve()
    if not base_dir.is_dir():
        return None, None, f"Workspace directory does not exist: {base_dir}"

    candidate = raw_target if raw_target.is_absolute() else (base_dir / raw_target)
    try:
        resolved_target = candidate.resolve(strict=True)
    except OSError:
        return base_dir, None, f"Test target does not exist: {test_path}"

    if cwd is None and raw_target.is_absolute():
        workspace_root = resolved_target if resolved_target.is_dir() else resolved_target.parent
    else:
        workspace_root = base_dir

    if resolved_target != workspace_root and workspace_root not in resolved_target.parents:
        return (
            workspace_root,
            None,
            f"PATH_ESCAPE_DENIED: Test target '{resolved_target}' escapes workspace '{workspace_root}'.",
        )
    return workspace_root, resolved_target, None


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
        if not xml_text.strip():
            return 0, 0, 0, 0, [], "Empty JUnit XML output."
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            return 0, 0, 0, 0, [], f"Malformed JUnit XML: {exc}"

        suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
        if not suites and root.tag == "testsuites":
            suites = list(root.findall(".//testsuite"))

        total = 0
        failures_cnt = 0
        errors_cnt = 0
        skipped_cnt = 0
        failure_msgs: List[str] = []

        for s in suites:
            total += int(s.attrib.get("tests", 0))
            failures_cnt += int(s.attrib.get("failures", 0))
            errors_cnt += int(s.attrib.get("errors", 0))
            skipped_cnt += int(s.attrib.get("skipped", 0))
            for tc in s.findall(".//testcase"):
                for tag in ("failure", "error"):
                    el = tc.find(tag)
                    if el is not None:
                        name = f"{tc.attrib.get('classname', '')}.{tc.attrib.get('name', '')}".strip(".")
                        msg = el.attrib.get("message", "") or (el.text or "").strip().splitlines()[0]
                        failure_msgs.append(f"{name}: {msg}"[:240])

        passed_cnt = max(0, total - failures_cnt - errors_cnt - skipped_cnt)
        return total, passed_cnt, failures_cnt, errors_cnt, failure_msgs, None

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

        sandbox_script = (
            "import json, os, pathlib, sys\n"
            "os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'\n"
            f"sys.path.insert(0, {repr(str(ws_root))})\n"
            "try:\n"
            "    import pytest\n"
            "except ImportError as exc:\n"
            "    print(json.dumps({'_univerify_status': 'PYTEST_MISSING', 'error': str(exc)}))\n"
            "    raise SystemExit(0)\n"
            f"rc = pytest.main([{repr(str(target))}, '-q', '-p', 'no:cacheprovider', "
            "'--basetemp=/tmp/pytest_tmp', '--junitxml=/tmp/junit.xml'])\n"
            "xml_path = pathlib.Path('/tmp/junit.xml')\n"
            "xml_text = xml_path.read_text(encoding='utf-8') if xml_path.exists() else ''\n"
            "print('__UNIVERIFY_JSON__' + json.dumps({'_univerify_status': 'OK', 'rc': int(rc), 'junit_xml': xml_text}))\n"
        )
        try:
            from uniexec.models import ExecutionRequest

            req = ExecutionRequest(
                source=sandbox_script,
                actor_id="univerify",
                task_id="univerify-pytest",
                timeout_seconds=float(timeout_sec),
            )
        except ImportError:
            req = SimpleNamespace(
                source=sandbox_script,
                actor_id="univerify",
                task_id="univerify-pytest",
                timeout_seconds=float(timeout_sec),
            )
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
        """
        Execute Python stdlib `unittest` inside UniExec Bubblewrap (`python -I`)
        with structured JSON reporting.
        """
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

        start_dir = str(target if target.is_dir() else target.parent)
        pattern = "*.py" if target.is_dir() else target.name
        sandbox_script = (
            "import io, json, sys, unittest\n"
            f"sys.path.insert(0, {repr(str(ws_root))})\n"
            "loader = unittest.TestLoader()\n"
            f"suite = loader.discover(start_dir={repr(start_dir)}, pattern={repr(pattern)}, top_level_dir={repr(str(ws_root))})\n"
            "stream = io.StringIO()\n"
            "runner = unittest.TextTestRunner(stream=stream, verbosity=1)\n"
            "res = runner.run(suite)\n"
            "fails = [f'{tc}: {tb.splitlines()[-1] if tb else \"\"}' for tc, tb in (res.failures + res.errors)]\n"
            "payload = {\n"
            "    '_univerify_status': 'OK',\n"
            "    'total': res.testsRun,\n"
            "    'failures_cnt': len(res.failures),\n"
            "    'errors_cnt': len(res.errors),\n"
            "    'skipped_cnt': len(res.skipped),\n"
            "    'failures': fails[:20],\n"
            "    'runner_log': stream.getvalue()[-2000:],\n"
            "}\n"
            "print('__UNIVERIFY_JSON__' + json.dumps(payload))\n"
        )
        try:
            from uniexec.models import ExecutionRequest

            req = ExecutionRequest(
                source=sandbox_script,
                actor_id="univerify",
                task_id="univerify-unittest",
                timeout_seconds=float(timeout_sec),
            )
        except ImportError:
            req = SimpleNamespace(
                source=sandbox_script,
                actor_id="univerify",
                task_id="univerify-unittest",
                timeout_seconds=float(timeout_sec),
            )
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
        try:
            b_res = backend.execute(request)
        except Exception as exc:
            post_digest = compute_workspace_digest(ws_root)
            msg = str(exc)
            is_timeout = isinstance(exc, TimeoutError) or any(
                k in msg.lower() for k in ("timed out", "timeout", "time limit", "wall-clock")
            )
            is_crash = ("exited with status" in msg.lower()) or ("output byte budget" in msg.lower())
            status = "FAIL" if (is_timeout or is_crash) else "INCOMPLETE"
            exit_code = 124 if is_timeout else 1
            return TestRunResult(
                command=cmd_str,
                exit_code=exit_code,
                passed=False,
                status=status,
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary=msg,
                failures=[msg],
                sandbox_profile=backend.security_profile,
                pre_workspace_digest=pre_digest,
                post_workspace_digest=post_digest,
            )

        post_digest = compute_workspace_digest(ws_root)
        if pre_digest != post_digest:
            return TestRunResult(
                command=cmd_str,
                exit_code=1,
                passed=False,
                status="INVALID",
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary="TOCTOU_DETECTED: Workspace modified during sandboxed test execution.",
                failures=["TOCTOU_DETECTED: Workspace digest mismatch pre vs post execution."],
                sandbox_profile=backend.security_profile,
                pre_workspace_digest=pre_digest,
                post_workspace_digest=post_digest,
            )

        stdout = b_res.stdout or ""
        marker = "__UNIVERIFY_JSON__"
        parsed_obj: Optional[Dict[str, Any]] = None
        for line in reversed(stdout.splitlines()):
            if marker in line:
                raw_json = line.split(marker, 1)[1]
                try:
                    parsed_obj = json.loads(raw_json)
                    break
                except json.JSONDecodeError:
                    parsed_obj = None
            elif line.strip().startswith("{") and "_univerify_status" in line:
                try:
                    parsed_obj = json.loads(line.strip())
                    break
                except json.JSONDecodeError as exc:
                    logger.debug("Skipping non-JSON line with _univerify_status marker: %s", exc)

        if not parsed_obj:
            return TestRunResult(
                command=cmd_str,
                exit_code=1,
                passed=False,
                status="INCOMPLETE",
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary=(stdout + "\n" + (b_res.stderr or ""))[-2000:],
                failures=["UNPARSEABLE_TEST_OUTPUT: Structured test report marker not found."],
                sandbox_profile=backend.security_profile,
                pre_workspace_digest=pre_digest,
                post_workspace_digest=post_digest,
            )

        if parsed_obj.get("_univerify_status") == "PYTEST_MISSING":
            err = parsed_obj.get("error", "No module named 'pytest'")
            return TestRunResult(
                command=cmd_str,
                exit_code=1,
                passed=False,
                status="INCOMPLETE",
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary=(
                    f"UNIEXEC_PYTEST_UNAVAILABLE: {err}. pytest is not present inside UniExec's "
                    "isolated runtime_mounts (/usr, /lib, /lib64); host fallback is DENIED."
                ),
                failures=[f"UNIEXEC_PYTEST_UNAVAILABLE: {err}"],
                sandbox_profile=backend.security_profile,
                pre_workspace_digest=pre_digest,
                post_workspace_digest=post_digest,
            )

        if mode == "pytest":
            total, passed_cnt, failures_cnt, errors_cnt, failure_msgs, xml_err = cls._parse_junit_xml(
                parsed_obj.get("junit_xml", "")
            )
            if xml_err:
                return TestRunResult(
                    command=cmd_str,
                    exit_code=int(parsed_obj.get("rc", 1)),
                    passed=False,
                    status="INCOMPLETE",
                    duration_sec=round(time.perf_counter() - start, 3),
                    output_summary=f"UNPARSEABLE_JUNIT_XML: {xml_err}",
                    failures=[xml_err],
                    sandbox_profile=backend.security_profile,
                    pre_workspace_digest=pre_digest,
                    post_workspace_digest=post_digest,
                )
            rc = int(parsed_obj.get("rc", 1))
            skipped_cnt = max(0, total - passed_cnt - failures_cnt - errors_cnt)
            log_text = stdout
        else:
            total = int(parsed_obj.get("total", 0))
            failures_cnt = int(parsed_obj.get("failures_cnt", 0))
            errors_cnt = int(parsed_obj.get("errors_cnt", 0))
            skipped_cnt = int(parsed_obj.get("skipped_cnt", 0))
            passed_cnt = max(0, total - failures_cnt - errors_cnt - skipped_cnt)
            failure_msgs = list(parsed_obj.get("failures", []))
            if mode == "python_check":
                rc = int(parsed_obj.get("rc", 0 if failures_cnt == 0 else 1))
            else:
                rc = 0 if (failures_cnt == 0 and errors_cnt == 0 and total > 0) else 1
            log_text = parsed_obj.get("runner_log", "")

        if total == 0:
            return TestRunResult(
                command=cmd_str,
                exit_code=rc,
                passed=False,
                status="INCOMPLETE",
                total_tests=0,
                passed_tests=0,
                failed_tests=0,
                error_tests=errors_cnt,
                skipped_tests=skipped_cnt,
                duration_sec=round(time.perf_counter() - start, 3),
                output_summary="ZERO_TESTS_DISCOVERED: Test suite discovered 0 tests.",
                failures=["ZERO_TESTS_DISCOVERED"],
                sandbox_profile=backend.security_profile,
                pre_workspace_digest=pre_digest,
                post_workspace_digest=post_digest,
            )

        is_pass = (rc == 0 and failures_cnt == 0 and errors_cnt == 0 and passed_cnt > 0)
        return TestRunResult(
            command=cmd_str,
            exit_code=rc,
            passed=is_pass,
            status="PASS" if is_pass else "FAIL",
            total_tests=total,
            passed_tests=passed_cnt,
            failed_tests=failures_cnt,
            error_tests=errors_cnt,
            skipped_tests=skipped_cnt,
            duration_sec=round(time.perf_counter() - start, 3),
            output_summary=log_text[-2000:],
            failures=failure_msgs,
            sandbox_profile=backend.security_profile,
            pre_workspace_digest=pre_digest,
            post_workspace_digest=post_digest,
        )

    @classmethod
    def run_python_inline(
        cls,
        inline_code: str,
        *,
        cwd: Optional[str] = None,
        timeout_sec: int = 60,
        max_memory_bytes: int = 512 * 1024 * 1024,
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
        sandbox_script = (
            "import contextlib, io, json, os, sys, traceback\n"
            f"os.chdir({repr(str(ws_root))})\n"
            f"sys.path.insert(0, {repr(str(ws_root))})\n"
            "buf = io.StringIO()\n"
            "rc = 0\n"
            "failures = []\n"
            "try:\n"
            "    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):\n"
            f"        exec(compile({repr(inline_code)}, '<verify_cmd>', 'exec'), {{'__name__': '__main__'}})\n"
            "except SystemExit as exc:\n"
            "    code = exc.code\n"
            "    rc = 0 if code in (None, 0) else (int(code) if isinstance(code, int) else 1)\n"
            "    if rc != 0:\n"
            "        failures.append(f'SystemExit({code})')\n"
            "except BaseException as exc:\n"
            "    rc = 1\n"
            "    failures.append(traceback.format_exc())\n"
            "out_obj = {\n"
            "    '_univerify_status': 'OK',\n"
            "    'rc': rc,\n"
            "    'total': 1,\n"
            "    'failures_cnt': 0 if rc == 0 else 1,\n"
            "    'errors_cnt': 0,\n"
            "    'skipped_cnt': 0,\n"
            "    'failures': failures,\n"
            "    'runner_log': buf.getvalue() or ('OK' if rc == 0 else (failures[0] if failures else 'FAILED')),\n"
            "}\n"
            "print('__UNIVERIFY_JSON__' + json.dumps(out_obj))\n"
        )
        try:
            from uniexec.models import ExecutionRequest

            req = ExecutionRequest(
                source=sandbox_script,
                actor_id="univerify",
                task_id="univerify-python-check",
                timeout_seconds=float(timeout_sec),
            )
        except ImportError:
            req = SimpleNamespace(
                source=sandbox_script,
                actor_id="univerify",
                task_id="univerify-python-check",
                timeout_seconds=float(timeout_sec),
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
        ws_root = Path(cwd).resolve() if cwd else Path.cwd().resolve()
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
        )
