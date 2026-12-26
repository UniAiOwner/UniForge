"""P12.7: Engineering Governance, Security, Path Isolation & Command Policy."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_ALLOWED_EXECUTABLES = {"./gradlew", "gradlew", "gradle", "adb", "pytest", "python3", "python"}
_SECRET_ENV_RE = re.compile(r"(TOKEN|SECRET|KEY|PASSWORD|CREDENTIAL|AUTH)", re.IGNORECASE)
_DISALLOWED_AUTONOMOUS_ACTIONS = {
    "git_commit",
    "git_push",
    "prod_deploy",
    "app_store_publish",
    "live_db_mutation",
    "credential_creation",
}


class GovernanceSecurityError(PermissionError):
    """Raised when a path, command, or approval boundary is violated."""


class GovernanceController:
    """Enforces workspace isolation, bounded command execution, secret redaction, and approval gates."""

    def __init__(
        self,
        *,
        max_generated_files: int = 500,
        max_refinement_iterations: int = 3,
        max_command_timeout_s: int = 300,
    ) -> None:
        self.max_generated_files = max_generated_files
        self.max_refinement_iterations = max_refinement_iterations
        self.max_command_timeout_s = max_command_timeout_s

    def validate_workspace_path(self, workspace_root: Path, target_path: Path) -> Path:
        root = Path(workspace_root).resolve()
        candidate = Path(target_path)
        if candidate.is_symlink():
            raise GovernanceSecurityError(f"Symlink path blocked in workspace: {target_path}")
        resolved = candidate.resolve()
        if not resolved.is_relative_to(root):
            raise GovernanceSecurityError(f"Path '{resolved}' escapes isolated workspace '{root}'.")
        return resolved

    def redact_secrets(self, text: str) -> str:
        redacted = text
        for key, val in os.environ.items():
            if val and len(val) >= 6 and _SECRET_ENV_RE.search(key):
                redacted = redacted.replace(val, "[REDACTED]")
        return redacted

    def check_approval_boundary(self, action: str, *, approved_by: Optional[str] = None) -> None:
        if action in _DISALLOWED_AUTONOMOUS_ACTIONS and not (approved_by and approved_by.strip()):
            raise GovernanceSecurityError(
                f"Action '{action}' is outside autonomous boundaries and requires explicit human approval."
            )

    def run_bounded_command(
        self,
        cmd: List[str],
        *,
        cwd: Path,
        timeout_seconds: Optional[int] = None,
    ) -> Tuple[int, str, str]:
        if not cmd:
            raise GovernanceSecurityError("Empty command rejected.")
        exe_name = Path(cmd[0]).name
        if exe_name not in _ALLOWED_EXECUTABLES:
            raise GovernanceSecurityError(f"Executable '{exe_name}' is not in GovernanceController allowlist.")

        safe_cwd = Path(cwd).resolve(strict=True)
        safe_env: Dict[str, str] = {
            k: v
            for k, v in os.environ.items()
            if k in {"PATH", "HOME", "ANDROID_HOME", "ANDROID_SDK_ROOT", "JAVA_HOME", "GRADLE_USER_HOME", "LANG", "LC_ALL"}
        }
        timeout = min(self.max_command_timeout_s, timeout_seconds or self.max_command_timeout_s)
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(safe_cwd),
                env=safe_env,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            return proc.returncode, self.redact_secrets(proc.stdout), self.redact_secrets(proc.stderr)
        except subprocess.TimeoutExpired as exc:
            return 124, "", f"Command timed out after {timeout}s: {exc}"
        except OSError as exc:
            return 1, "", f"Command execution failed: {exc}"
