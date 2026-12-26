"""UniGov Universal Error Telemetry, Fingerprinting, PII Scrubbing & Shareable Bug Bundle Engine."""

import hashlib
import json
import logging
import os
import platform
import re
import sqlite3
import sys
import traceback
import urllib.error
import urllib.request
import uuid
import zipfile
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional
from .db import resolve_gov_dir

logger = logging.getLogger(__name__)

_BREADCRUMBS: Deque[Dict[str, str]] = deque(maxlen=20)

_PII_PATTERNS = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9]{16,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"(password|passwd|secret|token|api_key)\s*[:=]\s*['\"]?[^\s'\";,]+", re.IGNORECASE), r"\1=[REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+91[-\s]?)?[6-9]\d{9}(?!\d)"), "[REDACTED_PHONE]"),
]


def scrub_pii(text: str) -> str:
    """Redact API keys, tokens, passwords, emails, and phone numbers."""
    if not text:
        return ""
    cleaned = text
    for pattern, replacement in _PII_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def record_breadcrumb(action: str, detail: str = "") -> None:
    """Append an action breadcrumb to the 20-step in-memory ring buffer."""
    _BREADCRUMBS.append(
        {
            "ts": datetime.now(timezone.utc).isoformat(),
            "action": scrub_pii(action),
            "detail": scrub_pii(detail),
        }
    )


def get_breadcrumbs() -> List[Dict[str, str]]:
    return list(_BREADCRUMBS)


def clear_breadcrumbs() -> None:
    _BREADCRUMBS.clear()


def compute_fingerprint(error_type: str, stack_trace: str, module_or_screen: str = "") -> str:
    """Deterministic SHA-256 fingerprint for deduplicating repeated errors."""
    crash_frame = ""
    for line in stack_trace.splitlines():
        stripped = line.strip()
        if stripped.startswith("File "):
            # Python tracebacks list outermost -> innermost; keep updating to capture crash site
            crash_frame = stripped
        elif not crash_frame and "at " in stripped:
            crash_frame = stripped
    raw = f"{error_type}|{crash_frame}|{module_or_screen}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _error_dir(project_root: Path = Path(".")) -> Path:
    gov_dir = resolve_gov_dir(project_root)
    err_dir = gov_dir / "error_logs"
    err_dir.mkdir(parents=True, exist_ok=True)
    return err_dir


def _open_error_db(project_root: Path = Path(".")) -> sqlite3.Connection:
    db_path = _error_dir(project_root) / "events.db"
    conn = sqlite3.connect(str(db_path), timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS error_events (
            fingerprint TEXT PRIMARY KEY,
            event_id TEXT NOT NULL,
            project_id TEXT NOT NULL,
            platform TEXT NOT NULL,
            app_version TEXT NOT NULL,
            severity TEXT NOT NULL,
            error_type TEXT NOT NULL,
            message TEXT NOT NULL,
            stack_trace TEXT NOT NULL,
            module_or_screen TEXT NOT NULL,
            breadcrumbs_json TEXT NOT NULL,
            device_info_json TEXT NOT NULL,
            occurrence_count INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'OPEN' CHECK(status IN ('OPEN', 'FIXED', 'REGRESSION')),
            first_seen TEXT NOT NULL,
            last_seen TEXT NOT NULL,
            synced_at TEXT
        )
        """
    )
    return conn


def capture_error(
    exc: BaseException | str,
    *,
    project_root: Path = Path("."),
    project_id: Optional[str] = None,
    app_version: str = "1.0.0",
    severity: str = "ERROR",
    module_or_screen: str = "",
    platform_name: str = "python",
) -> Dict[str, Any]:
    """Capture, scrub, fingerprint-deduplicate, and synchronously persist an error offline-first."""
    now = datetime.now(timezone.utc).isoformat()
    root = Path(project_root).resolve()
    proj_id = project_id or root.name

    if isinstance(exc, BaseException):
        error_type = type(exc).__name__
        message = scrub_pii(str(exc))
        stack_trace = scrub_pii("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    else:
        error_type = "CapturedError"
        message = scrub_pii(str(exc))
        stack_trace = scrub_pii("".join(traceback.format_stack()))

    fingerprint = compute_fingerprint(error_type, stack_trace, module_or_screen)
    breadcrumbs = get_breadcrumbs()
    device_info = {
        "os": platform.system(),
        "release": platform.release(),
        "python": platform.python_version(),
    }

    conn = _open_error_db(root)
    try:
        existing = conn.execute(
            "SELECT occurrence_count, status, first_seen, event_id FROM error_events WHERE fingerprint = ?",
            (fingerprint,),
        ).fetchone()

        if existing:
            new_count = int(existing["occurrence_count"]) + 1
            new_status = "REGRESSION" if existing["status"] == "FIXED" else existing["status"]
            event_id = existing["event_id"]
            first_seen = existing["first_seen"]
            with conn:
                conn.execute(
                    """
                    UPDATE error_events
                    SET message = ?, stack_trace = ?, app_version = ?, breadcrumbs_json = ?,
                        occurrence_count = ?, status = ?, last_seen = ?, synced_at = NULL
                    WHERE fingerprint = ?
                    """,
                    (
                        message,
                        stack_trace,
                        app_version,
                        json.dumps(breadcrumbs),
                        new_count,
                        new_status,
                        now,
                        fingerprint,
                    ),
                )
        else:
            event_id = str(uuid.uuid4())
            new_count = 1
            new_status = "OPEN"
            first_seen = now
            with conn:
                conn.execute(
                    """
                    INSERT INTO error_events (
                        fingerprint, event_id, project_id, platform, app_version, severity,
                        error_type, message, stack_trace, module_or_screen, breadcrumbs_json,
                        device_info_json, occurrence_count, status, first_seen, last_seen, synced_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                    """,
                    (
                        fingerprint,
                        event_id,
                        proj_id,
                        platform_name,
                        app_version,
                        severity,
                        error_type,
                        message,
                        stack_trace,
                        module_or_screen,
                        json.dumps(breadcrumbs),
                        json.dumps(device_info),
                        new_count,
                        new_status,
                        first_seen,
                        now,
                    ),
                )
    finally:
        conn.close()

    payload = {
        "fingerprint": fingerprint,
        "event_id": event_id,
        "project_id": proj_id,
        "platform": platform_name,
        "app_version": app_version,
        "severity": severity,
        "error_type": error_type,
        "message": message,
        "stack_trace": stack_trace,
        "module_or_screen": module_or_screen,
        "breadcrumbs": breadcrumbs,
        "device_info": device_info,
        "occurrence_count": new_count,
        "status": new_status,
        "first_seen": first_seen,
        "last_seen": now,
    }

    # Crash-safe queue snapshot for offline-to-Firebase sync
    queue_dir = _error_dir(root) / "queue"
    queue_dir.mkdir(parents=True, exist_ok=True)
    (queue_dir / f"{fingerprint}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def list_errors(project_root: Path = Path("."), status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = _open_error_db(project_root)
    try:
        if status_filter:
            rows = conn.execute(
                "SELECT * FROM error_events WHERE status = ? ORDER BY last_seen DESC",
                (status_filter,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM error_events ORDER BY last_seen DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def mark_error_status(fingerprint: str, status: str, project_root: Path = Path(".")) -> bool:
    if status not in {"OPEN", "FIXED", "REGRESSION"}:
        raise ValueError(f"Invalid error status: {status}")
    conn = _open_error_db(project_root)
    try:
        with conn:
            cur = conn.execute(
                "UPDATE error_events SET status = ?, synced_at = NULL WHERE fingerprint = ?",
                (status, fingerprint),
            )
        return cur.rowcount > 0
    finally:
        conn.close()


def export_bug_bundle(project_root: Path = Path("."), out_path: Optional[Path] = None) -> Path:
    """Create a shareable, PII-redacted .zip diagnostic bundle from local error_events."""
    root = Path(project_root).resolve()
    err_dir = _error_dir(root)
    bundle_path = out_path or (err_dir / f"bug_bundle_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.zip")
    events = list_errors(root)

    summary_lines = [
        f"# Diagnostic Bug Bundle — {root.name}",
        f"- Generated: {datetime.now(timezone.utc).isoformat()}",
        f"- Total Unique Errors: {len(events)}",
        "",
    ]
    for ev in events:
        summary_lines.append(
            f"- [{ev['status']}] `{ev['fingerprint']}` ({ev['error_type']} x{ev['occurrence_count']}): {ev['message']}"
        )

    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("summary.md", "\n".join(summary_lines) + "\n")
        zf.writestr("events.json", json.dumps(events, indent=2))
        zf.writestr(
            "metadata.json",
            json.dumps({"project": root.name, "os": platform.system(), "python": platform.python_version()}, indent=2),
        )
    return bundle_path


def _to_firestore_fields(event: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "fields": {
            "fingerprint": {"stringValue": str(event["fingerprint"])},
            "event_id": {"stringValue": str(event["event_id"])},
            "project_id": {"stringValue": str(event["project_id"])},
            "platform": {"stringValue": str(event["platform"])},
            "app_version": {"stringValue": str(event["app_version"])},
            "severity": {"stringValue": str(event["severity"])},
            "error_type": {"stringValue": str(event["error_type"])},
            "message": {"stringValue": str(event["message"])[:2000]},
            "stack_trace": {"stringValue": str(event["stack_trace"])[:8000]},
            "occurrence_count": {"integerValue": str(event["occurrence_count"])},
            "status": {"stringValue": str(event["status"])},
            "last_seen": {"stringValue": str(event["last_seen"])},
        }
    }


def sync_errors_to_firebase(
    project_root: Path = Path("."),
    firebase_project_id: Optional[str] = None,
    auth_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Sync queued error events to Firebase Firestore REST API when configured; offline-safe."""
    fb_project = firebase_project_id or os.environ.get("FIREBASE_PROJECT_ID")
    token = auth_token or os.environ.get("FIREBASE_AUTH_TOKEN")
    if not fb_project:
        return {"synced": 0, "skipped": True, "reason": "FIREBASE_PROJECT_ID not configured"}

    root = Path(project_root).resolve()
    queue_dir = _error_dir(root) / "queue"
    if not queue_dir.exists():
        return {"synced": 0, "skipped": False, "errors": 0}

    synced = 0
    failed = 0
    conn = _open_error_db(root)
    try:
        for qfile in sorted(queue_dir.glob("*.json")):
            event = json.loads(qfile.read_text(encoding="utf-8"))
            url = (
                f"https://firestore.googleapis.com/v1/projects/{fb_project}"
                f"/databases/(default)/documents/telemetry_errors/{event['project_id']}/events/{event['fingerprint']}"
            )
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            req = urllib.request.Request(
                url,
                data=json.dumps(_to_firestore_fields(event)).encode("utf-8"),
                headers=headers,
                method="PATCH",
            )
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    if 200 <= resp.status < 300:
                        synced += 1
                        with conn:
                            conn.execute(
                                "UPDATE error_events SET synced_at = ? WHERE fingerprint = ?",
                                (datetime.now(timezone.utc).isoformat(), event["fingerprint"]),
                            )
                        qfile.unlink(missing_ok=True)
            except (urllib.error.URLError, TimeoutError, OSError):
                failed += 1
    finally:
        conn.close()

    return {"synced": synced, "failed": failed, "skipped": False}


def install_excepthook(project_root: Path = Path("."), app_version: str = "1.0.0") -> None:
    """Install sys.excepthook so unhandled Python crashes auto-save synchronously to .unigov/error_logs/."""
    orig_hook = sys.excepthook

    def _hook(exc_type, exc_value, exc_tb):
        try:
            capture_error(exc_value, project_root=project_root, app_version=app_version, severity="FATAL")
        except (OSError, sqlite3.Error, RuntimeError) as exc:
            logger.warning("Crash capture inside excepthook failed: %s", exc)
        orig_hook(exc_type, exc_value, exc_tb)

    sys.excepthook = _hook
