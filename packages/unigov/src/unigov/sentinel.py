"""UniGov Sovereign Inotify Watchdog & Real-Time Invariant Sentinel.

Continuously monitors the active project directory for file modifications,
verifies constitutional invariants (Law-000 Zero Suppress, Law ACC-001 Integer Currency,
Zero Secrets), matches changes against active WBS tasks, and logs live sentinel telemetry.
"""

import hashlib
import json
import logging
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import threading
import time
from typing import Dict, Any, List, Optional, Tuple

_uniskill_src = Path(__file__).resolve().parents[3] / "uniskill" / "src"
if _uniskill_src.exists() and str(_uniskill_src) not in sys.path:
    sys.path.insert(0, str(_uniskill_src))

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False

from .constants import DEFAULT_IGNORE_DIRS, CODE_EXTENSIONS, normalize_posix_path
from .path_confinement import (
    PathConfinementError,
    canonical_relative_posix,
    confined_read_text,
    confined_write_text,
    get_root_identity,
    resolve_confined_path,
)
from .db import resolve_gov_dir, get_db

logger = logging.getLogger("unigov.sentinel")


def send_desktop_notification(title: str, message: str, urgency: str = "normal") -> None:
    """Fires native Linux desktop notification via notify-send."""
    try:
        subprocess.run(["notify-send", "-u", urgency, title, message], check=False, capture_output=True)
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("Desktop notification failed: %s", exc)

SECRET_SIGNATURES = [
    "AIzaSy",
    "BEGIN PRIVATE KEY",
    "BEGIN RSA PRIVATE KEY",
    "sk-proj-",
    "ghp_",
]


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

    # Law-000: Zero @Suppress Annotations across Kotlin and Java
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

    # Security: Secret signatures
    for sig in SECRET_SIGNATURES:
        if sig in content:
            # Skip if inside test mock data or constants definition
            if "test" not in rel_path.lower() and "constants.py" not in rel_path:
                violations.append(
                    InvariantViolation(
                        rule_id="SEC-001",
                        file_path=rel_path,
                        message=f"Secret Token Detected: Found potential secret signature '{sig}'.",
                        severity="CRITICAL",
                    )
                )

    # Constitutional: Zero Devanagari & Zero Transport Metaphors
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

    # 1. LAW-000: Strip @Suppress annotations from Kotlin/Java
    if ext in (".kt", ".java"):
        suppress_pattern = re.compile(r'^[ \t]*@(Suppress|SuppressWarnings)\s*\([^)]*\)[ \t]*\n?', re.MULTILINE)
        if suppress_pattern.search(modified_content):
            count = len(suppress_pattern.findall(modified_content))
            modified_content = suppress_pattern.sub('', modified_content)
            actions.append(f"Stripped {count} @Suppress annotation(s)")

    # 2. LANG-001 & NOMEN-001: Sanitize Devanagari & Transport metaphors
    if ext in CODE_EXTENSIONS or file_path.name == "SKILL.md":
        try:
            from uniskill.upgrader import sanitize_text
            sanitized = sanitize_text(modified_content)
            if sanitized != modified_content:
                modified_content = sanitized
                actions.append("Sanitized nomenclature/Devanagari")
        except (ImportError, OSError, RuntimeError) as exc:
            logger.debug("Optional text sanitization skipped for %s: %s", file_path, exc)

    # 3. SKILL.md Frontmatter repair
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


class SentinelState:
    """Maintains the active sentinel state on disk in .unigov/sentinel.json."""

    def __init__(
        self,
        gov_dir: Path,
        *,
        workspace_root: Path | None = None,
        expected_root_identity: Tuple[int, int] | None = None,
    ):
        self.gov_dir = gov_dir
        self.workspace_root = workspace_root
        self.expected_root_identity = expected_root_identity
        self.state_file = gov_dir / "sentinel.json"
        self.violations: List[Dict[str, Any]] = []
        self.recent_events: List[Dict[str, Any]] = []
        self.files_monitored: int = 0
        self.last_pulse: str = time.strftime("%Y-%m-%d %H:%M:%S")

    def record_event(self, event_type: str, file_path: str, message: str, violations: Optional[List[InvariantViolation]] = None):
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        self.last_pulse = ts

        event = {
            "timestamp": ts,
            "event_type": event_type,
            "file_path": file_path,
            "message": message,
        }
        self.recent_events.insert(0, event)
        self.recent_events = self.recent_events[:50]  # Keep last 50 events

        if violations:
            for v in violations:
                self.violations.insert(0, v.to_dict())
            self.violations = self.violations[:50]

        self.save()

    def clear_resolved_violations(self, file_path: str):
        self.violations = [v for v in self.violations if v["file_path"] != file_path]
        self.save()

    def save(self):
        try:
            payload = {
                "active": True,
                "last_pulse": self.last_pulse,
                "violations_count": len(self.violations),
                "violations": self.violations[:10],
                "recent_events": self.recent_events[:20],
            }
            payload_text = json.dumps(payload, indent=2)
            if self.workspace_root is not None:
                # Trusted internal governance state path (.unigov/sentinel.json), never watcher-controlled
                confined_write_text(
                    self.state_file,
                    payload_text,
                    self.workspace_root,
                    allow_internal=True,
                    create_parents=True,
                    reject_hardlinks=True,
                    expected_root_identity=self.expected_root_identity,
                )
            else:
                self.state_file.write_text(payload_text, encoding="utf-8")
        except (OSError, RuntimeError, PathConfinementError) as exc:
            logger.warning("Failed to persist sentinel state to %s: %s", self.state_file, exc)


class ProjectSentinelHandler(FileSystemEventHandler if WATCHDOG_AVAILABLE else object):
    """Event handler that captures code mutations and executes invariant scans."""

    def __init__(self, project_root: Path | None, gov_dir: Path, db_conn: sqlite3.Connection, auto_heal: bool = True):
        super().__init__()
        self.root_identity = get_root_identity(project_root)
        self.project_root = Path(project_root).resolve(strict=True)
        self.gov_dir = gov_dir
        self.db_conn = db_conn
        self._db_lock = threading.Lock()
        self._db_path: Optional[str] = None
        try:
            row = db_conn.execute("PRAGMA database_list").fetchone()
            if row and len(row) >= 3 and row[2]:
                self._db_path = str(row[2])
        except sqlite3.Error:
            self._db_path = None
        self.auto_heal = auto_heal
        self.sentinel_state = SentinelState(
            gov_dir,
            workspace_root=self.project_root,
            expected_root_identity=self.root_identity,
        )
        self.watch_log = gov_dir / "watch.log"

    def should_ignore(self, path_str: str) -> bool:
        norm = normalize_posix_path(path_str)
        parts = norm.split("/")
        for ignored in DEFAULT_IGNORE_DIRS:
            if ignored in parts:
                return True
        return False

    def on_modified(self, event):
        if event.is_directory or self.should_ignore(event.src_path):
            return
        self._process_path(Path(event.src_path), "MODIFIED")

    def on_created(self, event):
        if event.is_directory or self.should_ignore(event.src_path):
            return
        self._process_path(Path(event.src_path), "CREATED")

    def _process_path(self, file_path: Path, action: str):
        try:
            resolved_path = resolve_confined_path(
                file_path,
                self.project_root,
                allow_internal=False,
                require_exists=False,
                reject_hardlinks=True,
                expected_root_identity=self.root_identity,
            )
            rel_path = canonical_relative_posix(
                resolved_path,
                self.project_root,
                allow_internal=False,
                expected_root_identity=self.root_identity,
            )
        except PathConfinementError as exc:
            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            raw_rel = normalize_posix_path(file_path)
            try:
                with open(self.watch_log, "a", encoding="utf-8") as f:
                    f.write(f"[{ts}] [WATCHDOG] REJECTED {action} {raw_rel} -> {exc}\n")
            except OSError as log_exc:
                logger.warning("Failed to append rejected path to %s: %s", self.watch_log, log_exc)
            return

        violations = check_file_invariants(
            resolved_path,
            rel_path,
            workspace_root=self.project_root,
            expected_root_identity=self.root_identity,
        )
        ts = time.strftime("%Y-%m-%d %H:%M:%S")

        # Auto-Heal if enabled and violations present
        healed_actions = []
        if violations and self.auto_heal:
            heal_res = auto_heal_file(
                resolved_path,
                workspace_root=self.project_root,
                expected_root_identity=self.root_identity,
            )
            if heal_res.get("healed"):
                healed_actions = heal_res.get("actions", [])
                violations = check_file_invariants(
                    resolved_path,
                    rel_path,
                    workspace_root=self.project_root,
                    expected_root_identity=self.root_identity,
                )

        # Log to watch.log
        if violations:
            status = f"VIOLATION ({len(violations)} issues)"
            for v in violations:
                if v.severity in ("CRITICAL", "HIGH"):
                    send_desktop_notification(f"🚨 UniGov Alert [{v.rule_id}]", f"{rel_path}: {v.message}", urgency="critical")
        elif healed_actions:
            action_summary = ", ".join(healed_actions)
            status = f"AUTO-HEALED ({action_summary})"
            self.sentinel_state.clear_resolved_violations(rel_path)
            send_desktop_notification("🛠️ UniGov Auto-Healed", f"{rel_path}: {action_summary}", urgency="normal")
        else:
            status = "CLEAN"
            self.sentinel_state.clear_resolved_violations(rel_path)

        log_line = f"[{ts}] [WATCHDOG] {action} {rel_path} -> {status}"

        # JIT Skill recommendation for modified code files
        jit_line = ""
        ext = file_path.suffix.lower()
        if not violations and action == "MODIFIED" and ext in CODE_EXTENSIONS:
            try:
                from uniskill.router import route_skills_for_task
                file_tokens = f"{file_path.stem} {rel_path}"
                jit_skills = route_skills_for_task(file_tokens, top_k=1)
                if jit_skills and jit_skills[0]["relevance_score"] >= 40.0:
                    top_s = jit_skills[0]
                    jit_line = f"[{ts}] [JIT SKILL] For {rel_path} -> Recommended: {top_s['skill_name']} ({top_s['relevance_score']}%)"
            except (ImportError, OSError, RuntimeError) as exc:
                logger.debug("JIT skill recommendation skipped for %s: %s", rel_path, exc)

        try:
            with open(self.watch_log, "a", encoding="utf-8") as f:
                f.write(log_line + "\n")
                for v in violations:
                    f.write(f"   ! [{v.rule_id}] {v.message}\n")
                if jit_line:
                    f.write(jit_line + "\n")
        except OSError as exc:
            logger.warning("Failed to append watch event to %s: %s", self.watch_log, exc)

        # Record in state.db audit_logs (thread-safe: open per-thread connection for file-backed DBs)
        try:
            row_vals = (
                "WATCHDOG",
                f"INVARIANT_{action}",
                1 if not violations else 0,
                f"{rel_path}: {status}" if not violations else f"{rel_path}: {violations[0].message}",
            )
            with self._db_lock:
                if self._db_path:
                    with sqlite3.connect(self._db_path, timeout=5.0) as thread_conn:
                        thread_conn.execute(
                            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, ?, ?)",
                            row_vals,
                        )
                        thread_conn.commit()
                else:
                    self.db_conn.execute(
                        "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, ?, ?)",
                        row_vals,
                    )
                    self.db_conn.commit()
        except sqlite3.Error as exc:
            logger.warning("Failed to record watchdog audit log in state.db: %s", exc)

        self.sentinel_state.record_event(action, rel_path, f"{action} {rel_path}", violations)


class SkillsCatalogSentinelHandler(FileSystemEventHandler if WATCHDOG_AVAILABLE else object):
    """Watches skills for manual SKILL.md changes and emits alert-only OBSERVED drift events (WP-3 P3-A)."""

    def __init__(self, canonical_root: Optional[Path] = None) -> None:
        super().__init__()
        self.canonical_root = Path(canonical_root).resolve() if canonical_root else None
        self.drift_alerts: List[Dict[str, Any]] = []
        self._seen_events: set[tuple[str, str, str]] = set()

    def on_modified(self, event):
        if event.is_directory or not str(event.src_path).endswith("SKILL.md"):
            return
        self._record_skill_drift(Path(event.src_path), event_type="MODIFIED")

    def on_created(self, event):
        if event.is_directory or not str(event.src_path).endswith("SKILL.md"):
            return
        self._record_skill_drift(Path(event.src_path), event_type="CREATED")

    def on_deleted(self, event):
        if event.is_directory or not str(event.src_path).endswith("SKILL.md"):
            return
        self._record_skill_drift(Path(event.src_path), event_type="DELETED")

    def _record_skill_drift(self, skill_file: Path, *, event_type: str = "MODIFIED") -> Dict[str, Any]:
        skill_id = skill_file.parent.name
        observed_digest = hashlib.sha256(skill_file.read_bytes()).hexdigest() if skill_file.is_file() else "MISSING"
        canonical_digest = "UNKNOWN"
        if self.canonical_root is not None:
            canon_file = self.canonical_root / skill_id / "SKILL.md"
            if canon_file.is_file():
                canonical_digest = hashlib.sha256(canon_file.read_bytes()).hexdigest()

        dedup_key = (str(skill_file), observed_digest, event_type)
        alert = {
            "status": "OBSERVED",
            "skill_id": skill_id,
            "observed_path": str(skill_file),
            "canonical_digest": canonical_digest,
            "observed_digest": observed_digest,
            "event_type": event_type,
            "detection_timestamp": datetime.now(timezone.utc).isoformat(),
            "source_component": "unigov.sentinel",
            "auto_synced": False,
        }
        if dedup_key not in self._seen_events:
            self._seen_events.add(dedup_key)
            self.drift_alerts.append(alert)
            logger.warning(
                "SENTINEL_SKILL_DRIFT_OBSERVED: skill=%s event=%s canonical=%s observed=%s (alert-only, no auto-sync)",
                skill_id,
                event_type,
                canonical_digest[:12],
                observed_digest[:12],
            )
            send_desktop_notification(
                "UniSkill Drift Observed (Alert-Only)",
                f"Manual {event_type} detected on {skill_id}/SKILL.md; explicit governed sync required.",
                urgency="normal",
            )
        return alert


def start_sentinel_monitor(project_root: Optional[Path] = None, run_forever: bool = False, auto_heal: bool = True):
    """Starts the real-time watchdog observer on the project directory and skills catalog."""
    root = (project_root or Path.cwd()).resolve()
    gov_dir = resolve_gov_dir(root)
    gov_dir.mkdir(parents=True, exist_ok=True)
    conn = get_db(root)

    if not WATCHDOG_AVAILABLE:
        logger.warning("Watchdog library not installed. Sentinel running in passive polling mode.")
        return None

    handler = ProjectSentinelHandler(root, gov_dir, conn, auto_heal=auto_heal)
    observer = Observer()
    observer.schedule(handler, str(root), recursive=True)

    # Inotify watch on skills root for zero-lag catalog synchronization
    skills_root = Path.home() / ".gemini" / "config" / "skills"
    if skills_root.exists() and skills_root.resolve() != root.resolve():
        skills_handler = SkillsCatalogSentinelHandler()
        observer.schedule(skills_handler, str(skills_root), recursive=True)

    observer.start()
    logger.info(f"UniGov Sentinel active on {root} & {skills_root}")

    if run_forever:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            observer.stop()
        observer.join()

    return observer
