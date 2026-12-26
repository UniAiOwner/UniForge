"""
Strictly Read-Only UniGov Plan & Invariant Adapter (`UM-PIE` Phase 2).

Opens `<project_root>/.unigov/state.db` strictly via SQLite URI `?mode=ro` and
`PRAGMA query_only = ON`. Any write attempt against UniGov is impossible at
both the VFS and SQLite engine levels.
"""

from __future__ import annotations
import hashlib
import json
import logging
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote
from unimemory.db import db_transaction
from unimemory.project_intelligence.extractor import ExtractedKnowledge, ExtractedRelation
from unimemory.project_intelligence.reconciler import KnowledgeReconciler

logger = logging.getLogger(__name__)


def _open_unigov_readonly(state_db_path: Path) -> sqlite3.Connection:
    resolved = state_db_path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"UniGov state.db not found at: {resolved}")
    uri = f"file:{quote(str(resolved))}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON;")
    return conn


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name = ? LIMIT 1",
        (table_name,),
    ).fetchone()
    return row is not None


class UniGovReadOnlyAdapter:
    """Reads project_vision, tasks, task_dependencies, and invariants from .unigov/state.db."""

    def read_unigov_snapshot(self, project_root: Path | str) -> dict[str, Any]:
        root = Path(project_root).resolve()
        db_path = root / ".unigov" / "state.db"
        conn = _open_unigov_readonly(db_path)
        try:
            vision: dict[str, Any] | None = None
            if _table_exists(conn, "project_vision"):
                v_row = conn.execute("SELECT * FROM project_vision LIMIT 1").fetchone()
                if v_row:
                    vision = dict(v_row)

            tasks: list[dict[str, Any]] = []
            if _table_exists(conn, "tasks"):
                tasks = [dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY task_id ASC").fetchall()]

            deps: list[dict[str, Any]] = []
            if _table_exists(conn, "task_dependencies"):
                deps = [
                    dict(r)
                    for r in conn.execute("SELECT * FROM task_dependencies ORDER BY task_id ASC, depends_on_task_id ASC").fetchall()
                ]

            invariants: list[dict[str, Any]] = []
            if _table_exists(conn, "invariants"):
                invariants = [dict(r) for r in conn.execute("SELECT * FROM invariants ORDER BY invariant_id ASC").fetchall()]

            return {
                "db_path": str(db_path),
                "vision": vision,
                "tasks": tasks,
                "task_dependencies": deps,
                "invariants": invariants,
            }
        finally:
            conn.close()

    def sync_into_project_intelligence(
        self,
        *,
        intelligence_conn: sqlite3.Connection,
        project_root: Path | str,
        project_scope: str,
        expected_database_path: Path | str | None = None,
    ) -> dict[str, Any]:
        """Extract UniGov governance snapshot read-only and ingest into UM-PIE."""
        if expected_database_path is not None:
            rows = intelligence_conn.execute("PRAGMA database_list").fetchall()
            actual = next((str(row[2]) for row in rows if str(row[1]) == "main"), "")
            expected = Path(expected_database_path).resolve()
            if not actual or Path(actual).resolve() != expected:
                raise PermissionError(
                    f"UniGov intelligence connection for scope '{project_scope}' is bound to a different database"
                )
        snapshot = self.read_unigov_snapshot(project_root)
        items: list[ExtractedKnowledge] = []
        relations: list[ExtractedRelation] = []

        vision = snapshot["vision"]
        if vision:
            pname = str(vision.get("project_name", project_scope)).strip()
            obj = str(vision.get("core_objective", "")).strip()
            items.append(
                ExtractedKnowledge(
                    entity_type="Project",
                    canonical_name=pname[:120],
                    description=obj[:400] or "UniGov project vision",
                    source_section="UniGov:project_vision",
                    extraction_method="unigov_readonly_adapter",
                    metadata={"unigov_table": "project_vision", "unigov_id": vision.get("id", 1), "certainty": "EXPLICIT"},
                )
            )
            try:
                constraints = json.loads(vision.get("hard_constraints_json") or "[]")
                for idx, c in enumerate(constraints):
                    c_str = str(c).strip()
                    if c_str:
                        items.append(
                            ExtractedKnowledge(
                                entity_type="Constraint",
                                canonical_name=c_str[:120],
                                description=c_str[:400],
                                source_section="UniGov:hard_constraints",
                                extraction_method="unigov_readonly_adapter",
                                metadata={"unigov_table": "project_vision", "constraint_index": idx, "certainty": "EXPLICIT"},
                            )
                        )
            except (json.JSONDecodeError, TypeError) as exc:
                logger.warning("Skipping malformed hard_constraints JSON in UniGov snapshot: %s", exc)

        task_title_by_id: dict[str, str] = {}
        for t in snapshot["tasks"]:
            tid = str(t["task_id"])
            title = str(t.get("title") or tid).strip()
            task_title_by_id[tid] = title
            level = str(t.get("level", "TASK")).upper()
            etype = "Milestone" if level == "MILESTONE" else ("Module" if level == "MODULE" else "Task")
            items.append(
                ExtractedKnowledge(
                    entity_type=etype,
                    canonical_name=title[:120],
                    description=str(t.get("description") or title)[:400],
                    source_section=f"UniGov:tasks:{tid}",
                    extraction_method="unigov_readonly_adapter",
                    metadata={
                        "unigov_table": "tasks",
                        "unigov_id": tid,
                        "unigov_status": t.get("status", "PENDING"),
                        "unigov_level": level,
                        "certainty": "EXPLICIT",
                    },
                )
            )
            parent_id = t.get("parent_id")
            if parent_id and str(parent_id) in task_title_by_id:
                relations.append(
                    ExtractedRelation(task_title_by_id[str(parent_id)], "MODULE_CONTAINS_COMPONENT", title)
                )

        for d in snapshot["task_dependencies"]:
            src_title = task_title_by_id.get(str(d["task_id"]), str(d["task_id"]))
            dep_title = task_title_by_id.get(str(d["depends_on_task_id"]), str(d["depends_on_task_id"]))
            relations.append(ExtractedRelation(src_title, "COMPONENT_DEPENDS_ON_COMPONENT", dep_title))

        for inv in snapshot["invariants"]:
            inv_id = str(inv.get("invariant_id") or inv.get("title") or "INV")
            items.append(
                ExtractedKnowledge(
                    entity_type="Constraint",
                    canonical_name=inv_id[:120],
                    description=str(inv.get("title") or inv_id)[:400],
                    source_section=f"UniGov:invariants:{inv_id}",
                    extraction_method="unigov_readonly_adapter",
                    metadata={
                        "unigov_table": "invariants",
                        "unigov_id": inv_id,
                        "enforcement": inv.get("enforcement", "WARN"),
                        "source_doc": inv.get("source_doc", ""),
                        "certainty": "EXPLICIT",
                    },
                )
            )

        content_digest = hashlib.sha256(
            json.dumps(snapshot, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        sid = f"src-{hashlib.sha256(f'{project_scope}|.unigov/state.db'.encode()).hexdigest()[:16]}"
        now = datetime.now(UTC).isoformat()

        reconciler = KnowledgeReconciler(
            intelligence_conn,
            project_scope=project_scope,
            expected_database_path=expected_database_path,
        )
        with db_transaction(intelligence_conn, immediate=True):
            existing = intelligence_conn.execute(
                "SELECT content_hash FROM project_sources WHERE source_id = ?",
                (sid,),
            ).fetchone()
            if existing and existing["content_hash"] == content_digest:
                intelligence_conn.execute(
                    "UPDATE project_sources SET last_seen_at = ? WHERE source_id = ?",
                    (now, sid),
                )
                return {
                    "source_id": sid,
                    "db_path": snapshot["db_path"],
                    "skipped_unchanged": True,
                    "extracted": 0,
                    "tasks_read": len(snapshot["tasks"]),
                    "invariants_read": len(snapshot["invariants"]),
                }

            intelligence_conn.execute(
                """
                INSERT INTO project_sources (
                    source_id, project_scope, source_type, relative_path, content_hash,
                    source_version, authority_level, parser_version, status, error_message,
                    first_seen_at, last_seen_at, last_processed_at, deleted_at
                ) VALUES (?, ?, 'TASK_PLAN', '.unigov/state.db', ?, '1.0', 'TASK_PLAN', '1.0.0', 'ACTIVE', '', ?, ?, ?, NULL)
                ON CONFLICT(source_id) DO UPDATE SET
                    content_hash = excluded.content_hash,
                    last_seen_at = excluded.last_seen_at,
                    last_processed_at = excluded.last_processed_at,
                    deleted_at = NULL
                """,
                (sid, project_scope, content_digest, now, now, now),
            )
            prev_ver = intelligence_conn.execute(
                "SELECT version_id FROM project_source_versions WHERE source_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                (sid,),
            ).fetchone()
            vid = f"ver-{hashlib.sha256(f'{sid}:{content_digest}:{now}'.encode()).hexdigest()[:16]}"
            intelligence_conn.execute(
                """
                INSERT INTO project_source_versions (
                    version_id, source_id, project_scope, relative_path, content_hash,
                    source_version, authority_level, parser_version, supersedes_version_id, created_at
                ) VALUES (?, ?, ?, '.unigov/state.db', ?, '1.0', 'TASK_PLAN', '1.0.0', ?, ?)
                """,
                (vid, sid, project_scope, content_digest, prev_ver["version_id"] if prev_ver else None, now),
            )

            rec_res = reconciler.reconcile_source_knowledge(
                project_scope=project_scope,
                source_id=sid,
                source_category="TASK_PLAN",
                frontmatter={"status": "PROPOSED"},
                items=items,
                relations=relations,
            )

        return {
            "source_id": sid,
            "db_path": snapshot["db_path"],
            "skipped_unchanged": False,
            "tasks_read": len(snapshot["tasks"]),
            "dependencies_read": len(snapshot["task_dependencies"]),
            "invariants_read": len(snapshot["invariants"]),
            **rec_res,
        }
