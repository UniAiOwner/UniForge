from __future__ import annotations

import hashlib
import logging
import re
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from rich.console import Console

from .state_machine import transition_task

logger = logging.getLogger(__name__)
console = Console()


def _exec_attr(name: str, default: Any) -> Any:
    mod = sys.modules.get("unigov.executor")
    return getattr(mod, name, default) if mod is not None else default


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


_SHELL_META_RE = re.compile(r"(?:&&|\|\||[;|`><\n\r]|\$\()")


def _parse_safe_verify_argv(cmd: str) -> list[str]:
    if _SHELL_META_RE.search(cmd):
        raise ValueError("Shell metacharacters and chaining operators are disallowed in verify_cmd")
    argv = shlex.split(cmd)
    if not argv:
        raise ValueError("Verification command parsed to empty argument vector")
    return argv


def _capture_git_head(repo_root: Path) -> Optional[str]:
    proc = _exec_attr("subprocess", subprocess).run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip() if proc.returncode == 0 else None


_FINGERPRINT_IGNORE_DIRS = frozenset({
    ".git", ".unigov", "__pycache__", ".pytest_cache", ".ruff_cache",
    ".mypy_cache", ".venv", "venv", "node_modules", "build", ".gradle",
})


def _is_ignored_fingerprint_path(rel_posix: str) -> bool:
    parts = set(Path(rel_posix).parts)
    if parts & _FINGERPRINT_IGNORE_DIRS:
        return True
    name = Path(rel_posix).name
    if name in ("state.db", "state.db-wal", "state.db-shm", "state.db-journal"):
        return True
    return name.endswith((".pyc", ".pyo", ".db-wal", ".db-shm", ".db-journal"))


def _compute_working_tree_sha256(repo_root: Path, target_files: list[str]) -> str:
    """Compute a deterministic content SHA-256 across all relevant workspace and target files."""
    candidate_paths: set[str] = set()
    for tf in target_files:
        p = Path(tf)
        if p.is_absolute():
            try:
                candidate_paths.add(p.resolve().relative_to(repo_root).as_posix())
            except ValueError:
                candidate_paths.add(p.as_posix())
        else:
            candidate_paths.add(p.as_posix())

    ls_proc = _exec_attr("subprocess", subprocess).run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=str(repo_root),
        capture_output=True,
    )
    if ls_proc.returncode == 0:
        for raw_entry in ls_proc.stdout.split(b"\x00"):
            if not raw_entry:
                continue
            rel_posix = raw_entry.decode("utf-8", errors="replace")
            if not _is_ignored_fingerprint_path(rel_posix):
                candidate_paths.add(rel_posix)
    else:
        for fpath in repo_root.rglob("*"):
            if not fpath.is_file():
                continue
            rel_posix = fpath.relative_to(repo_root).as_posix()
            if not _is_ignored_fingerprint_path(rel_posix):
                candidate_paths.add(rel_posix)

    h = hashlib.sha256()
    for rel in sorted(candidate_paths):
        p = (repo_root / rel).resolve() if not Path(rel).is_absolute() else Path(rel).resolve()
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        if p.is_file():
            h.update(hashlib.sha256(p.read_bytes()).digest())
        else:
            h.update(b"<MISSING>")
        h.update(b"\x00")

    status_proc = _exec_attr("subprocess", subprocess).run(
        ["git", "status", "--porcelain"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    if status_proc.returncode == 0:
        h.update(status_proc.stdout.encode("utf-8"))
    return h.hexdigest()


class SandboxUnavailableError(RuntimeError):
    """Raised when UniExec Bubblewrap/cgroup sandbox cannot be provisioned."""


def _classify_and_build_sandbox_source(
    argv: list[str], work_root: Path, *, allow_pytest: bool = False
) -> tuple[str, str]:
    """Translate an approved Python/Pytest verify_cmd into an in-sandbox Python bootstrap."""
    exe_name = Path(argv[0]).name.lower()
    is_python = exe_name == "python" or exe_name.startswith("python3")
    ws_literal = repr(str(work_root))

    if exe_name == "pytest":
        if allow_pytest:
            return "PYTEST", ""
        raise ValueError(
            "pytest is temporarily unsupported inside the UniExec sandbox until packaged in the approved runtime (UG-003-BL-PYTEST)"
        )

    if not is_python or len(argv) < 2:
        raise ValueError(f"Unsupported verification command '{argv[0]}': only approved Python commands are permitted")

    flag_or_script = argv[1]
    if flag_or_script == "-m":
        if len(argv) < 3:
            raise ValueError("Missing module name after -m")
        mod_name = argv[2]
        mod_args = argv[3:]
        if mod_name == "pytest":
            if allow_pytest:
                return "PYTEST", ""
            raise ValueError(
                "python -m pytest is temporarily unsupported inside the UniExec sandbox until packaged in the approved runtime (UG-003-BL-PYTEST)"
            )
        src = (
            "import runpy, sys\n"
            f"sys.path.insert(0, {ws_literal})\n"
            f"sys.argv = {repr([mod_name, *mod_args])}\n"
            f"runpy.run_module({repr(mod_name)}, run_name='__main__')\n"
        )
        return "PYTHON_MODULE", src

    if flag_or_script == "-c":
        if len(argv) < 3:
            raise ValueError("Missing inline code after -c")
        inline_code = argv[2]
        inline_args = argv[3:]
        src = (
            "import sys\n"
            f"sys.path.insert(0, {ws_literal})\n"
            f"sys.argv = {repr(['-c', *inline_args])}\n"
            f"exec(compile({repr(inline_code)}, '<verify_cmd>', 'exec'), {{'__name__': '__main__'}})\n"
        )
        return "PYTHON_INLINE", src

    if flag_or_script.startswith("-"):
        raise ValueError(f"Unsupported Python flag '{flag_or_script}' in verify_cmd")

    script_args = argv[2:]
    src = (
        "import runpy, sys\n"
        f"sys.path.insert(0, {ws_literal})\n"
        f"sys.argv = {repr([flag_or_script, *script_args])}\n"
        f"runpy.run_path({repr(flag_or_script)}, run_name='__main__')\n"
    )
    return "PYTHON_SCRIPT", src


def _run_verify_in_sandbox(
    *,
    argv: list[str],
    work_root: Path,
    task_id: str,
    timeout_seconds: float = 30.0,
) -> dict:
    """Execute an approved verification command inside UniExec LinuxBubblewrapBackend (fail-closed)."""
    classification, bootstrap_source = _classify_and_build_sandbox_source(argv, work_root)
    try:
        from uniexec.models import ExecutionRequest
        from uniexec.platforms.cgroups import CgroupV2Unavailable
        from uniexec.platforms.linux import (
            LinuxBubblewrapBackend,
            LinuxIsolationUnavailable,
            LinuxSandboxConfig,
            OutputLimitExceeded,
        )
        from uniexec.runtime import _resolve_sandbox_python, discover_delegated_cgroup_parent
    except ImportError as exc:
        raise SandboxUnavailableError(f"UniExec sandbox runtime unavailable: {exc}") from exc

    cgroup_parent = discover_delegated_cgroup_parent()
    if not cgroup_parent:
        raise SandboxUnavailableError("Delegated cgroup v2 parent is unavailable; refusing unsandboxed execution")

    config = LinuxSandboxConfig(
        cgroup_parent=cgroup_parent,
        python_executable=_resolve_sandbox_python(),
        workspace_ro_dir=str(work_root),
        enable_scratch_tmp=True,
        allow_unverified_for_testing=False,
        trust_mode="VERIFIED_LOCAL",
        max_timeout_seconds=timeout_seconds,
    )
    backend = LinuxBubblewrapBackend(config)
    preflight = backend.preflight()
    if not preflight.ready:
        reasons = "; ".join(f"{c.name}: {c.detail}" for c in preflight.failures)
        raise SandboxUnavailableError(f"Sandbox preflight failed: {reasons}")

    req = ExecutionRequest(
        source=bootstrap_source,
        actor_id="unigov-verifier",
        task_id=task_id,
        timeout_seconds=timeout_seconds,
    )
    try:
        res = backend.execute(req)
    except (LinuxIsolationUnavailable, CgroupV2Unavailable) as exc:
        raise SandboxUnavailableError(str(exc)) from exc
    except (TimeoutError, OutputLimitExceeded, RuntimeError) as exc:
        msg = str(exc)
        exit_code = 1
        m = re.search(r"exited with status (\d+)", msg)
        if m:
            exit_code = int(m.group(1))
        return {
            "exit_code": exit_code,
            "stdout": "",
            "stderr": msg,
            "sandbox_backend": "LinuxBubblewrapBackend",
            "sandbox_profile": backend.security_profile,
            "command_classification": classification,
            "cgroup_parent": cgroup_parent,
            "failure_category": "TIMEOUT" if isinstance(exc, TimeoutError) else "VERIFICATION_FAILED",
        }

    return {
        "exit_code": 0,
        "stdout": res.stdout,
        "stderr": res.stderr,
        "sandbox_backend": "LinuxBubblewrapBackend",
        "sandbox_profile": backend.security_profile,
        "command_classification": classification,
        "cgroup_parent": cgroup_parent,
        "failure_category": None,
    }


def _record_verification_failure(
    conn,
    *,
    run_id: str,
    task_id: str,
    task_revision: str,
    command_executed: Optional[str],
    exit_code: Optional[int],
    status: str,
    output_text: str,
    git_before: Optional[str],
    git_after: Optional[str],
    wt_before: Optional[str],
    wt_after: Optional[str],
    started_at: str,
    sandbox_backend: Optional[str] = None,
    sandbox_profile: Optional[str] = None,
    command_classification: Optional[str] = None,
    workspace_sha256: Optional[str] = None,
    cgroup_parent: Optional[str] = None,
    failure_category: Optional[str] = None,
    mark_failed: bool = True,
) -> None:
    finished_at = _utc_now_iso()
    digest = hashlib.sha256(output_text.encode("utf-8", errors="replace")).hexdigest()
    with conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO verification_runs (
                run_id, task_id, task_revision, command_executed, exit_code, status,
                passed, output_sha256, output_snippet, git_revision_before, git_revision_after,
                working_tree_sha256_before, working_tree_sha256_after,
                sandbox_backend, sandbox_profile, command_classification, workspace_sha256,
                cgroup_parent, failure_category, started_at, finished_at
            ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                task_id,
                task_revision,
                command_executed,
                exit_code,
                status,
                digest,
                output_text[:1000],
                git_before,
                git_after,
                wt_before,
                wt_after,
                sandbox_backend,
                sandbox_profile,
                command_classification,
                workspace_sha256,
                cgroup_parent,
                failure_category or status,
                started_at,
                finished_at,
            ),
        )
        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, 0, ?)",
            (task_id, status, output_text[:1000]),
        )
        if mark_failed:
            transition_task(
                conn,
                task_id,
                "FAILED",
                actor="verifier",
                expected_revision=None if status == "STALE_EVIDENCE" else task_revision,
                failure_reason=status,
                reason=f"Verification failed ({status})",
                require_evidence=False,
            )


def _run_verify_with_univerify(
    *,
    task_id: str,
    work_root: Path,
    exec_cmd: str,
    classification: str,
    adapter: Any = None,
) -> dict:
    """Delegate verification to UniVerify's UniGovVerificationAdapter (default UV-C3 path)."""
    from .verification_policy import map_decision_to_governance_action, validate_univerify_response

    if adapter is None:
        try:
            from univerify.integrations.unigov_adapter import UniGovVerificationAdapter
        except ImportError as exc:
            raise SandboxUnavailableError(f"UniVerify adapter unavailable: {exc}") from exc
        adapter = UniGovVerificationAdapter()

    res = adapter.verify_task_workspace(
        task_id=task_id,
        workspace_root=work_root,
        test_command=exec_cmd,
    )
    valid_resp, val_errors = validate_univerify_response(res, expected_task_id=task_id)
    if not valid_resp:
        return {
            "exit_code": 2,
            "stdout": "",
            "stderr": "; ".join(val_errors),
            "sandbox_backend": "univerify-uniexec-adapter",
            "sandbox_profile": str(res.get("sandbox_profile") or "univerify-policy-v2")
            if isinstance(res, dict)
            else "univerify-policy-v2",
            "command_classification": classification,
            "cgroup_parent": None,
            "failure_category": "UNIVERIFY_INVALID_RESPONSE",
            "decision_status": "INVALID",
            "governance_action": "ESCALATE",
        }

    decision_status = str(res["decision_status"])
    governance_action = map_decision_to_governance_action(decision_status)
    passed = bool(res.get("passed")) and decision_status == "PASS" and governance_action == "ALLOW"
    exit_code = 0 if passed else (int(res.get("exit_code") or 1))
    failure_category = None if passed else f"UNIVERIFY_{decision_status}"
    failures = res.get("failures") or []
    stderr_text = "\n".join(str(f) for f in failures)
    stdout_text = str(res.get("summary") or "")
    combined_lower = (stderr_text + "\n" + stdout_text).lower()
    if decision_status == "INCOMPLETE" and any(
        tok in combined_lower for tok in ("unavailable", "preflight_failed", "cgroup", "bubblewrap")
    ):
        raise SandboxUnavailableError(stderr_text or stdout_text or "UniExec sandbox unavailable")
    return {
        "exit_code": exit_code,
        "stdout": stdout_text,
        "stderr": stderr_text,
        "sandbox_backend": "univerify-uniexec-adapter",
        "sandbox_profile": str(res.get("sandbox_profile") or "univerify-policy-v2"),
        "command_classification": classification,
        "cgroup_parent": None,
        "failure_category": failure_category,
        "decision_status": decision_status,
        "governance_action": governance_action,
        "artifact_digest": str(res.get("artifact_digest") or ""),
        "evidence_digest": str(res.get("evidence_digest") or ""),
    }


