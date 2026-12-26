"""Constitutional invariant checking, auto-healing, and desktop notifications for UniGov Sentinel."""

from __future__ import annotations

import logging
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .constants import CODE_EXTENSIONS
from .path_confinement import (
    confined_read_text,
    confined_write_text,
    resolve_confined_path,
)

logger = logging.getLogger("unigov.sentinel")

SECRET_SIGNATURES = [
    "AIzaSy",
    "BEGIN " + "PRIVATE KEY",
    "BEGIN RSA " + "PRIVATE KEY",
    "sk-proj-",
    "ghp_",
]


def send_desktop_notification(title: str, message: str, urgency: str = "normal") -> None:
    """Fires native Linux desktop notification via notify-send."""
    try:
        subprocess.run(["notify-send", "-u", urgency, title, message], check=False, capture_output=True)
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("Desktop notification failed: %s", exc)


class InvariantViolation:
    def __init__(self, rule_id: str, file_path: str, message: str, severity: str = "ERROR"):
        self.rule_id = rule_id
        self.file_path = file_path
        self.message = message
        self.severity = severity
        self.timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "file_path": self.file_path,
            "message": self.message,
            "severity": self.severity,
            "timestamp": self.timestamp,
        }


def check_file_invariants(
    file_path: Path,
    rel_path: str,
    *,
    workspace_root: Path | None = None,
    expected_root_identity: Tuple[int, int] | None = None,
) -> List[InvariantViolation]:
    """Inspects a modified code file against Constitutional Laws."""
    violations: List[InvariantViolation] = []
    ext = file_path.suffix.lower()

    if ext not in CODE_EXTENSIONS:
        return violations

    try:
        resolved = resolve_confined_path(
            file_path,
            workspace_root,
            allow_internal=False,
            require_exists=True,
            reject_hardlinks=True,
            expected_root_identity=expected_root_identity,
        )
        content = confined_read_text(
            resolved,
            workspace_root,
            allow_internal=False,
            reject_hardlinks=True,
            expected_root_identity=expected_root_identity,
        )
    except Exception as exc:
        violations.append(
            InvariantViolation(
                rule_id="INSPECTION_FAILED",
                file_path=rel_path,
                message=f"Fail-closed sentinel inspection failure: {type(exc).__name__}: {exc}",
                severity="CRITICAL",
            )
        )
        return violations

    if ext in (".kt", ".java"):
        if "@Suppress" in content or "@SuppressWarnings" in content:
            violations.append(
                InvariantViolation(
                    rule_id="LAW-000",
                    file_path=rel_path,
                    message="Constitutional Violation: @Suppress annotation detected in production code.",
                    severity="CRITICAL",
                )
            )

    for sig in SECRET_SIGNATURES:
        if sig in content:
            if "test" not in rel_path.lower() and "constants.py" not in rel_path:
                violations.append(
                    InvariantViolation(
                        rule_id="SEC-001",
                        file_path=rel_path,
                        message=f"Secret Token Detected: Found potential secret signature '{sig}'.",
                        severity="CRITICAL",
                    )
                )

    try:
        from uniskill.invariants import check_devanagari_invariant, check_vehicle_metaphor_invariant

        devs = check_devanagari_invariant(content)
        if devs:
            violations.append(
                InvariantViolation(
                    rule_id="LANG-001",
                    file_path=rel_path,
                    message=f"Devanagari script detected at line {devs[0][0]}: '{devs[0][1]}'",
                    severity="HIGH",
                )
            )
        metas = check_vehicle_metaphor_invariant(content)
        if metas:
            violations.append(
                InvariantViolation(
                    rule_id="NOMEN-001",
                    file_path=rel_path,
                    message=f"Forbidden application module metaphor '{metas[0][1]}' detected at line {metas[0][0]}",
                    severity="HIGH",
                )
            )
    except (ImportError, OSError, RuntimeError) as exc:
        logger.debug("Optional uniskill invariant check skipped for %s: %s", rel_path, exc)

    return violations


def auto_heal_file(
    file_path: Path,
    *,
    workspace_root: Path | None = None,
    expected_root_identity: Tuple[int, int] | None = None,
) -> Dict[str, Any]:
    """Surgically repairs constitutional violations and formatting issues.

    Repairs:
    1. LAW-000: Strips @Suppress / @SuppressWarnings from Kotlin/Java.
    2. NOMEN-001 & LANG-001: Sanitizes transport metaphors and Devanagari.
    3. SKILL.md Frontmatter: Repairs multi-line YAML frontmatter using description: >- block scalar.
    """
    try:
        resolved_path = resolve_confined_path(
            file_path,
            workspace_root,
            allow_internal=False,
            require_exists=True,
            reject_hardlinks=True,
            expected_root_identity=expected_root_identity,
        )
        if not resolved_path.is_file():
            return {"healed": False, "actions": []}
        content = confined_read_text(
            resolved_path,
            workspace_root,
            allow_internal=False,
            reject_hardlinks=True,
            expected_root_identity=expected_root_identity,
        )
    except Exception as e:
        return {"healed": False, "error": str(e), "actions": []}

    actions = []
    modified_content = content
    ext = file_path.suffix.lower()

    if ext in (".kt", ".java"):
        suppress_pattern = re.compile(r'^[ \t]*@(Suppress|SuppressWarnings)\s*\([^)]*\)[ \t]*\n?', re.MULTILINE)
        if suppress_pattern.search(modified_content):
            count = len(suppress_pattern.findall(modified_content))
            modified_content = suppress_pattern.sub('', modified_content)
            actions.append(f"Stripped {count} @Suppress annotation(s)")

    if ext in CODE_EXTENSIONS or file_path.name == "SKILL.md":
        try:
            from uniskill.upgrader import sanitize_text

            sanitized = sanitize_text(modified_content)
            if sanitized != modified_content:
                modified_content = sanitized
                actions.append("Sanitized nomenclature/Devanagari")
        except (ImportError, OSError, RuntimeError) as exc:
            logger.debug("Optional text sanitization skipped for %s: %s", file_path, exc)

    if file_path.name == "SKILL.md":
        try:
            from uniskill.invariants import validate_skill_file

            val = validate_skill_file(file_path)
            if not val.get("valid"):
                from uniskill.upgrader import upgrade_skill_file

                upg_ok, _upg_msg, upg_details = upgrade_skill_file(file_path)
                if upg_ok and upg_details.get("promoted"):
                    actions.append("Repaired SKILL.md YAML 1.2 frontmatter")
                    return {"healed": True, "actions": actions}
                if upg_ok:
                    actions.append(f"Staged governed SKILL.md repair proposal ({upg_details.get('proposal_id')})")
                    return {"healed": False, "proposal_id": upg_details.get("proposal_id"), "actions": actions}
        except (ImportError, OSError, RuntimeError) as exc:
            logger.debug("Optional SKILL.md frontmatter auto-repair skipped for %s: %s", file_path, exc)

    if actions and modified_content != content:
        try:
            confined_write_text(
                resolved_path,
                modified_content,
                workspace_root,
                allow_internal=False,
                create_parents=False,
                reject_hardlinks=True,
                expected_root_identity=expected_root_identity,
            )
            return {"healed": True, "actions": actions}
        except Exception as e:
            return {"healed": False, "error": str(e), "actions": []}

    return {"healed": len(actions) > 0, "actions": actions}
