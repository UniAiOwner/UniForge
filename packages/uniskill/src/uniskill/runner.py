"""Universal Skill Script Runner (UniExec Fail-Closed Boundary).

Enables Antigravity and subagents to discover helper scripts inside a skill's
scripts/ directory and execute them strictly through an explicit UniExec
sandbox adapter. Direct unsandboxed subprocess execution is permanently removed.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

from uniskill.registry import DEFAULT_DB_PATH, get_skill


class UniExecAdapter(Protocol):
    """Explicit execution boundary adapter delegating to UniExec."""

    def execute_script(
        self,
        *,
        skill_name: str,
        script_path: Path,
        args: List[str],
        timeout: int,
    ) -> Dict[str, Any]:
        """Executes a confined skill script inside a verified UniExec sandbox."""
        ...


class UniExecEngineAdapter:
    """Adapter wrapping uniexec.UniExecEngine with fail-closed policy enforcement."""

    def __init__(self, engine: Any, actor_id: str = "uniskill-runner") -> None:
        self._engine = engine
        self._actor_id = actor_id

    def execute_script(
        self,
        *,
        skill_name: str,
        script_path: Path,
        args: List[str],
        timeout: int,
    ) -> Dict[str, Any]:
        from uniexec.models import ExecutionRequest, ExecutionStatus
        from uniexec.policy import PolicyContext

        source = script_path.read_text(encoding="utf-8")
        backend_cfg = getattr(getattr(self._engine, "backend", None), "config", None)
        ws_ro = getattr(backend_cfg, "workspace_ro_dir", None)
        if args:
            argv_list = [script_path.name, *[str(a) for a in args]]
            source = f"import sys\nsys.argv = {argv_list!r}\n{source}"
        if ws_ro:
            source = f"import sys\nsys.path.insert(0, {ws_ro!r})\n{source}"
        task_id = f"uniskill:{skill_name}:{script_path.name}"
        request = ExecutionRequest(
            source=source,
            actor_id=self._actor_id,
            task_id=task_id,
            timeout_seconds=float(timeout),
            metadata={
                "skill_name": skill_name,
                "script_path": str(script_path),
                "args": " ".join(args),
            },
        )
        context = PolicyContext(
            actor_id=self._actor_id,
            task_id=task_id,
            execution_approved=True,
        )
        result = self._engine.execute(request, context)
        succeeded = result.status == ExecutionStatus.SUCCESS
        payload: Dict[str, Any] = {
            "success": succeeded,
            "exit_code": 0 if succeeded else 1,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
            "execution_backend": "uniexec",
            "status": str(result.status),
        }
        if result.error_code:
            payload["error_code"] = result.error_code
        if result.error_message:
            payload["error"] = result.error_message
        return payload


_DEFAULT_UNIEXEC_ADAPTER: Optional[UniExecAdapter] = None


def configure_uniexec_adapter(adapter: Optional[UniExecAdapter]) -> None:
    """Configures the process-wide UniExec adapter for skill script execution."""
    global _DEFAULT_UNIEXEC_ADAPTER
    _DEFAULT_UNIEXEC_ADAPTER = adapter


def get_uniexec_adapter() -> Optional[UniExecAdapter]:
    """Returns the currently configured UniExec adapter, or None if unconfigured."""
    return _DEFAULT_UNIEXEC_ADAPTER


def create_bwrap_uniexec_adapter(
    actor_id: str = "uniskill-cli",
    workspace_ro_dir: Optional[str] = None,
) -> Optional[UniExecEngineAdapter]:
    """Creates a live LinuxBubblewrapBackend UniExec adapter, or None if isolation is unavailable."""
    try:
        from uniexec.engine import UniExecEngine
        from uniexec.platforms.linux import (
            LinuxBubblewrapBackend,
            LinuxIsolationUnavailable,
            LinuxSandboxConfig,
            verify_sandbox_trust_posture,
        )
        from uniexec.runtime import _resolve_sandbox_python, discover_delegated_cgroup_parent

        posture = verify_sandbox_trust_posture("bwrap")
        cgroup_parent = discover_delegated_cgroup_parent()
        if not posture.get("verified") or cgroup_parent is None:
            return None
        cfg = LinuxSandboxConfig(
            cgroup_parent=cgroup_parent,
            trust_mode="VERIFIED_LOCAL",
            python_executable=_resolve_sandbox_python(),
            workspace_ro_dir=workspace_ro_dir,
        )
        try:
            backend = LinuxBubblewrapBackend(cfg)
        except LinuxIsolationUnavailable:
            return None
        return UniExecEngineAdapter(UniExecEngine(backend=backend), actor_id=actor_id)
    except Exception:
        return None


def _resolve_confined_script_path(scripts_dir: Path, script_name: str) -> tuple[Optional[Path], Optional[str]]:
    """Resolves script_name strictly inside scripts_dir, blocking path traversal."""
    if not script_name or Path(script_name).is_absolute():
        return None, f"Invalid script path '{script_name}': absolute paths are forbidden."

    if not scripts_dir.exists() or not scripts_dir.is_dir():
        return None, f"Scripts directory does not exist: {scripts_dir}"

    scripts_root = scripts_dir.resolve()
    candidates = [scripts_dir / script_name]
    if not script_name.endswith(".py"):
        candidates.append(scripts_dir / f"{script_name}.py")

    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError as exc:
            return None, f"Failed to resolve script path '{script_name}': {exc}"

        if not resolved.is_relative_to(scripts_root):
            return None, (
                f"Path traversal blocked: '{script_name}' resolves outside '{scripts_root}'."
            )
        if resolved.is_file():
            return resolved, None

    avail = sorted([f.name for f in scripts_root.iterdir() if f.is_file()])
    return None, f"Script '{script_name}' not found in {scripts_root}. Available: {avail}"


def list_skill_scripts(skill_name: str, db_path: Path = DEFAULT_DB_PATH) -> List[str]:
    """Lists all executable scripts in a skill's scripts/ directory."""
    skill = get_skill(skill_name, db_path=db_path)
    if not skill:
        return []
    skill_file = Path(skill["file_path"])
    scripts_dir = skill_file.parent / "scripts"
    if not scripts_dir.exists():
        return []
    return sorted([f.name for f in scripts_dir.iterdir() if f.is_file()])


def run_skill_script(
    skill_name: str,
    script_name: str,
    args: Optional[List[str]] = None,
    db_path: Path = DEFAULT_DB_PATH,
    timeout: int = 10,
    adapter: Optional[UniExecAdapter] = None,
) -> Dict[str, Any]:
    """Executes a helper script inside a skill's scripts/ directory via UniExec.

    Fails closed if the script escapes scripts/ or if no UniExec adapter is configured.
    """
    if timeout <= 0:
        return {"success": False, "error": "Timeout must be a positive integer."}

    skill = get_skill(skill_name, db_path=db_path)
    if not skill:
        return {"success": False, "error": f"Skill '{skill_name}' not found."}

    skill_file = Path(skill["file_path"])
    scripts_dir = skill_file.parent / "scripts"
    script_path, path_err = _resolve_confined_script_path(scripts_dir, script_name)
    if path_err or script_path is None:
        return {
            "success": False,
            "blocked": "traversal" in (path_err or "").lower() or "absolute" in (path_err or "").lower(),
            "error": path_err or "Invalid script path.",
        }

    active_adapter = adapter if adapter is not None else _DEFAULT_UNIEXEC_ADAPTER
    if active_adapter is None:
        return {
            "success": False,
            "blocked": True,
            "error_code": "NO_UNIEXEC_ADAPTER",
            "error": (
                "Execution blocked: UniExec sandbox adapter is required "
                "(direct unsandboxed execution is disabled)."
            ),
        }

    try:
        return active_adapter.execute_script(
            skill_name=skill_name,
            script_path=script_path,
            args=list(args or []),
            timeout=timeout,
        )
    except Exception as exc:
        return {
            "success": False,
            "blocked": True,
            "error_code": "UNIEXEC_ADAPTER_ERROR",
            "error": f"UniExec adapter failed: {exc}",
        }
