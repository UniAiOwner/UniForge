"""
UniMemory Cognitive Light Beacon Manager
========================================
Sovereign Living Mission Anchor & Anti-Drift Trajectory Sentinel.
Pins root mission and active milestones in an immutable database table,
injects ambient turn headers (< 35 tokens), and blocks out-of-scope actions.
"""

import fnmatch
import json
import os
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

from unimemory.db import get_db_connection
from unimemory.models import BeaconDriftCheckResult, CognitiveBeacon


class BeaconManager:
    """
    Manages the lifecycle of Living Cognitive Beacons.
    Enforces the single-active-beacon invariant and validates action alignment.
    """

    def __init__(self, db_conn: sqlite3.Connection | None = None, db_path: Path | None = None):
        self._conn = db_conn
        self.db_path = db_path

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        return get_db_connection(self.db_path)

    def set_active_beacon(
        self,
        mission_name: str,
        parent_goal: str,
        active_milestone: str,
        in_scope_paths: list[str],
        forbidden_domains: list[str]
    ) -> CognitiveBeacon:
        """
        Activates a new Cognitive Beacon.
        Automatically marks any previously active beacon as 'COMPLETED'.
        """
        conn = self._get_conn()
        cur = conn.cursor()
        now = datetime.now(UTC).isoformat()
        beacon_id = f"beacon-{uuid.uuid4().hex[:12]}"

        # Close any existing active beacon
        cur.execute(
            "UPDATE cognitive_beacons SET status = 'COMPLETED', updated_at = ? WHERE status = 'ACTIVE'",
            (now,)
        )

        cur.execute("""
            INSERT INTO cognitive_beacons (
                beacon_id, mission_name, parent_goal, active_milestone,
                in_scope_paths_json, forbidden_domains_json, status,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
        """, (
            beacon_id,
            mission_name,
            parent_goal,
            active_milestone,
            json.dumps(in_scope_paths),
            json.dumps(forbidden_domains),
            now,
            now
        ))

        conn.commit()

        return CognitiveBeacon(
            id=beacon_id,
            mission_name=mission_name,
            parent_goal=parent_goal,
            active_milestone=active_milestone,
            in_scope_paths=in_scope_paths,
            forbidden_domains=forbidden_domains,
            status="ACTIVE",
            created_at=now,
            updated_at=now
        )

    def get_active_beacon(self) -> CognitiveBeacon | None:
        """Fetches the currently active living beacon in sub-millisecond time."""
        conn = self._get_conn()
        cur = conn.cursor()
        row = cur.execute(
            "SELECT * FROM cognitive_beacons WHERE status = 'ACTIVE' LIMIT 1"
        ).fetchone()

        if not row:
            return None

        return CognitiveBeacon(
            id=row["beacon_id"],
            mission_name=row["mission_name"],
            parent_goal=row["parent_goal"],
            active_milestone=row["active_milestone"],
            in_scope_paths=json.loads(row["in_scope_paths_json"]),
            forbidden_domains=json.loads(row["forbidden_domains_json"]),
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    @staticmethod
    def _canonicalize_target(target_path: str, workspace_root: Path | None = None) -> tuple[str | None, str | None]:
        """
        Canonicalizes target_path and enforces workspace boundary & symlink confinement.
        Returns (canonical_relative_or_posix_path, error_reason_code).
        """
        raw = target_path.replace("\\", "/").strip()
        if not raw:
            return None, "EMPTY_TARGET_PATH"

        if workspace_root is not None:
            ws_resolved = Path(workspace_root).resolve()
            candidate = Path(target_path)
            if not candidate.is_absolute():
                candidate = ws_resolved / target_path
            resolved = candidate.resolve(strict=False)
            try:
                rel = resolved.relative_to(ws_resolved)
            except ValueError:
                return None, "SYMLINK_OR_PATH_ESCAPE"
            return str(rel).replace("\\", "/"), None

        # Without workspace_root, reject explicit '..' traversal segments and resolve symlinks if path exists
        parts = Path(raw).parts
        if ".." in parts:
            return None, "PATH_TRAVERSAL_REJECTED"
        candidate = Path(target_path)
        if candidate.is_symlink() or candidate.exists():
            resolved_str = str(candidate.resolve(strict=False)).replace("\\", "/")
            if ".." in Path(resolved_str).parts:
                return None, "SYMLINK_OR_PATH_ESCAPE"
            # If user passed a relative symlink pointing outside CWD, check relative_to(CWD)
            if not candidate.is_absolute():
                try:
                    rel_cwd = candidate.resolve(strict=False).relative_to(Path.cwd().resolve())
                    return str(rel_cwd).replace("\\", "/"), None
                except ValueError:
                    return None, "SYMLINK_OR_PATH_ESCAPE"
        return raw.lstrip("./") if raw.startswith("./") else raw, None

    @staticmethod
    def _matches_scope_pattern(canonical_path: str, pattern: str) -> bool:
        """Canonical boundary matching without substring bypass."""
        pattern_clean = pattern.replace("\\", "/").strip()
        if not pattern_clean:
            return False
        pattern_clean = pattern_clean.removeprefix("./")
        if canonical_path == pattern_clean:
            return True
        if pattern_clean.endswith("/**"):
            prefix = pattern_clean[:-3].rstrip("/")
            return canonical_path == prefix or canonical_path.startswith(prefix + "/")
        if pattern_clean.endswith("/"):
            prefix = pattern_clean.rstrip("/")
            return canonical_path.startswith(prefix + "/")
        return fnmatch.fnmatch(canonical_path, pattern_clean)

    def check_drift(
        self,
        target_path: str | None = None,
        intent_summary: str = "",
        *,
        strict_mode: bool = True,
        workspace_root: Path | None = None,
    ) -> BeaconDriftCheckResult:
        """
        Validates whether a proposed file path or action intent aligns with the active beacon.
        Fails closed when strict_mode=True and no active beacon exists, or on path/symlink escapes.
        """
        beacon = self.get_active_beacon()
        if not beacon:
            env_mode = os.environ.get("UNIMEMORY_ENV", "production").strip().lower()
            allow_dev = os.environ.get("UNIMEMORY_ALLOW_PERMISSIVE_BEACON", "").strip().lower() in ("1", "true", "yes")
            if not strict_mode and (env_mode in ("development", "dev", "test") or allow_dev):
                return BeaconDriftCheckResult(
                    allowed=True,
                    beacon_id=None,
                    reason_code="NO_ACTIVE_BEACON_DEV_OVERRIDE",
                    strict_mode=False,
                )
            reason = (
                "PERMISSIVE_OVERRIDE_FORBIDDEN_IN_PROD"
                if not strict_mode
                else "NO_ACTIVE_BEACON_STRICT_DENY"
            )
            return BeaconDriftCheckResult(
                allowed=False,
                beacon_id=None,
                reason_code=reason,
                strict_mode=True,
                violation_reason="Strict mode enforced (permissive override forbidden in production): no active cognitive beacon found.",
            )

        intent_lower = intent_summary.lower()
        canonical_target: str | None = None
        if target_path is not None:
            canonical_target, err_code = self._canonicalize_target(target_path, workspace_root=workspace_root)
            if err_code is not None:
                return BeaconDriftCheckResult(
                    allowed=False,
                    beacon_id=beacon.id,
                    reason_code=err_code,
                    canonical_path=canonical_target,
                    strict_mode=strict_mode,
                    violation_reason=f"Target path '{target_path}' rejected by canonical confinement ({err_code}).",
                )

        # Check forbidden domain keywords
        for forbidden in beacon.forbidden_domains:
            forbidden_clean = forbidden.lower().strip()
            if not forbidden_clean:
                continue
            if forbidden_clean in intent_lower:
                return BeaconDriftCheckResult(
                    allowed=False,
                    beacon_id=beacon.id,
                    reason_code="FORBIDDEN_DOMAIN_INTENT",
                    canonical_path=canonical_target,
                    strict_mode=strict_mode,
                    violation_reason=f"Action intent references forbidden domain keyword: '{forbidden}'. Active mission is locked to: '{beacon.mission_name}'."
                )
            if canonical_target and forbidden_clean in canonical_target.lower():
                return BeaconDriftCheckResult(
                    allowed=False,
                    beacon_id=beacon.id,
                    reason_code="FORBIDDEN_DOMAIN_PATH",
                    canonical_path=canonical_target,
                    strict_mode=strict_mode,
                    violation_reason=f"Target path '{target_path}' contains forbidden domain keyword: '{forbidden}'."
                )

        # Check in-scope file paths using canonical matching (no substring bypass)
        if canonical_target is not None and beacon.in_scope_paths:
            matched = any(self._matches_scope_pattern(canonical_target, p) for p in beacon.in_scope_paths)
            if not matched:
                return BeaconDriftCheckResult(
                    allowed=False,
                    beacon_id=beacon.id,
                    reason_code="PATH_OUT_OF_SCOPE",
                    canonical_path=canonical_target,
                    strict_mode=strict_mode,
                    violation_reason=f"Target file '{target_path}' is outside allowed in-scope boundaries for active milestone '{beacon.active_milestone}'."
                )

        return BeaconDriftCheckResult(
            allowed=True,
            beacon_id=beacon.id,
            reason_code="ALLOWED",
            canonical_path=canonical_target,
            strict_mode=strict_mode,
        )

    def complete_beacon(self, beacon_id: str | None = None) -> bool:
        """Marks the active or specified beacon as COMPLETED."""
        conn = self._get_conn()
        cur = conn.cursor()
        now = datetime.now(UTC).isoformat()
        if beacon_id:
            cur.execute(
                "UPDATE cognitive_beacons SET status = 'COMPLETED', updated_at = ? WHERE beacon_id = ?",
                (now, beacon_id)
            )
        else:
            cur.execute(
                "UPDATE cognitive_beacons SET status = 'COMPLETED', updated_at = ? WHERE status = 'ACTIVE'",
                (now,)
            )
        changed = cur.rowcount > 0
        conn.commit()
        return changed

    def revoke_beacon(self, beacon_id: str | None = None) -> bool:
        """Revokes / cancels the active or specified beacon."""
        conn = self._get_conn()
        cur = conn.cursor()
        now = datetime.now(UTC).isoformat()
        if beacon_id:
            cur.execute(
                "UPDATE cognitive_beacons SET status = 'REVOKED', updated_at = ? WHERE beacon_id = ?",
                (now, beacon_id)
            )
        else:
            cur.execute(
                "UPDATE cognitive_beacons SET status = 'REVOKED', updated_at = ? WHERE status = 'ACTIVE'",
                (now,)
            )
        changed = cur.rowcount > 0
        conn.commit()
        return changed

    def format_beacon_header(self) -> str:
        """Generates an ambient < 35 token header for instant turn awareness."""
        beacon = self.get_active_beacon()
        if not beacon:
            return "⬢ [NO ACTIVE BEACON: Run 'unimemory beacon set' to anchor mission]"
        return beacon.to_ambient_header()
