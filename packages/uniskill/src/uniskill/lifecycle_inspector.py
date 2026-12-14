"""UF-MA-02 WP-4A: Read-Only Unified Learning Lifecycle Inspection API.

Queries .unigov/state.db strictly in SQLite read-only URI mode (?mode=ro) so
inspection can never create tables, write rows, or mutate lifecycle state.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

INSPECTED_TABLES: tuple[str, ...] = (
    "skill_learning_proposals",
    "skill_promotion_journal",
    "skill_version_history",
    "skill_env_sync_status",
    "skill_quarantine_state",
)


def inspect_learning_lifecycle(
    state_db_path: Path,
    *,
    skill_id: Optional[str] = None,
    limit: int = 50,
) -> Dict[str, Any]:
    """Return a read-only snapshot of all governed learning lifecycle tables."""
    db_path = Path(state_db_path).resolve()
    if not db_path.is_file():
        return {
            "db_exists": False,
            "state_db_path": str(db_path),
            "skill_filter": skill_id,
            "tables_present": [],
            "counts": {t: 0 for t in INSPECTED_TABLES},
            **{t: [] for t in INSPECTED_TABLES},
        }

    uri = f"file:{db_path.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        present = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        snapshot: Dict[str, Any] = {
            "db_exists": True,
            "state_db_path": str(db_path),
            "skill_filter": skill_id,
            "tables_present": [t for t in INSPECTED_TABLES if t in present],
            "counts": {},
        }
        safe_limit = max(1, min(int(limit), 500))
        for table in INSPECTED_TABLES:
            if table not in present:
                snapshot["counts"][table] = 0
                snapshot[table] = []
                continue
            if skill_id:
                count_row = conn.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE skill_id = ?",
                    (skill_id,),
                ).fetchone()
                rows = conn.execute(
                    f"SELECT * FROM {table} WHERE skill_id = ? ORDER BY rowid DESC LIMIT ?",
                    (skill_id, safe_limit),
                ).fetchall()
            else:
                count_row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
                rows = conn.execute(
                    f"SELECT * FROM {table} ORDER BY rowid DESC LIMIT ?",
                    (safe_limit,),
                ).fetchall()
            snapshot["counts"][table] = int(count_row[0]) if count_row else 0
            snapshot[table] = [dict(r) for r in rows]
        return snapshot
    finally:
        conn.close()
