"""
State, bitemporal, conflict, provenance, and diagnostic query helpers
for ProjectIntelligenceEngine.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from typing import Any

from unimemory.db import db_transaction
from unimemory.models import ProjectKnowledgeItem


def row_to_knowledge_item(r: sqlite3.Row) -> ProjectKnowledgeItem:
    """Convert a project_knowledge SQLite row into a ProjectKnowledgeItem model."""
    return ProjectKnowledgeItem(
        knowledge_id=r["knowledge_id"],
        project_scope=r["project_scope"],
        entity_type=r["entity_type"],
        canonical_name=r["canonical_name"],
        description=r["description"],
        source_id=r["source_id"],
        source_section=r["source_section"],
        extraction_method=r["extraction_method"],
        confidence=float(r["confidence"]),
        plan_status=r["plan_status"],
        implementation_status=r["implementation_status"],
        verification_status=r["verification_status"],
        deployment_status=r["deployment_status"],
        revision=int(r["revision"]),
        superseded_by=r["superseded_by"],
        is_current=bool(r["is_current"]),
        valid_from=str(r["valid_from"]),
        valid_to=r["valid_to"],
        tx_from=str(r["tx_from"]),
        tx_to=r["tx_to"],
    )


def get_project_state_rows(conn: sqlite3.Connection, project_scope: str = "GLOBAL") -> list[ProjectKnowledgeItem]:
    rows = conn.execute(
        """
        SELECT * FROM project_knowledge
        WHERE project_scope = ? AND is_current = 1
        ORDER BY entity_type ASC, canonical_name ASC
        """,
        (project_scope,),
    ).fetchall()
    return [row_to_knowledge_item(r) for r in rows]


def query_project_state_at(
    conn: sqlite3.Connection,
    project_scope: str = "GLOBAL",
    valid_at: str | None = None,
    tx_at: str | None = None,
) -> list[ProjectKnowledgeItem]:
    """Reconstruct bitemporal project knowledge state at optional valid_at / tx_at timestamps."""
    clauses = ["project_scope = ?"]
    params: list[Any] = [project_scope]

    if valid_at is not None:
        clauses.append("valid_from <= ?")
        clauses.append("(valid_to IS NULL OR valid_to > ?)")
        params.extend([valid_at, valid_at])

    if tx_at is not None:
        clauses.append("tx_from <= ?")
        clauses.append("(tx_to IS NULL OR tx_to > ?)")
        params.extend([tx_at, tx_at])

    if valid_at is None and tx_at is None:
        clauses.append("is_current = 1")

    where_sql = " AND ".join(clauses)
    rows = conn.execute(
        f"""
        SELECT * FROM project_knowledge
        WHERE {where_sql}
        ORDER BY entity_type ASC, canonical_name ASC, revision ASC
        """,
        tuple(params),
    ).fetchall()
    return [row_to_knowledge_item(r) for r in rows]


def get_document_versions_rows(
    conn: sqlite3.Connection,
    project_scope: str = "GLOBAL",
    relative_path: str | None = None,
) -> list[dict[str, Any]]:
    """Return immutable document version history for a project (or specific path)."""
    if relative_path is not None:
        rows = conn.execute(
            """
            SELECT * FROM project_source_versions
            WHERE project_scope = ? AND relative_path = ?
            ORDER BY created_at ASC, rowid ASC
            """,
            (project_scope, relative_path),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT * FROM project_source_versions
            WHERE project_scope = ?
            ORDER BY relative_path ASC, created_at ASC, rowid ASC
            """,
            (project_scope,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_history_rows(
    conn: sqlite3.Connection,
    project_scope: str,
    canonical_name: str,
) -> list[ProjectKnowledgeItem]:
    rows = conn.execute(
        """
        SELECT * FROM project_knowledge
        WHERE project_scope = ? AND lower(canonical_name) = lower(?)
        ORDER BY revision ASC, valid_from ASC, tx_from ASC
        """,
        (project_scope, canonical_name),
    ).fetchall()
    return [row_to_knowledge_item(r) for r in rows]


def list_conflict_rows(
    conn: sqlite3.Connection,
    project_scope: str = "GLOBAL",
    status: str = "OPEN",
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM project_conflicts
        WHERE project_scope = ? AND status = ?
        ORDER BY created_at DESC
        """,
        (project_scope, status),
    ).fetchall()
    return [dict(r) for r in rows]


def resolve_conflict_record(
    conn: sqlite3.Connection,
    conflict_id: str,
    resolved_by: str,
    resolution_note: str,
) -> dict[str, Any]:
    now = datetime.now(UTC).isoformat()
    with db_transaction(conn, immediate=True):
        row = conn.execute("SELECT * FROM project_conflicts WHERE conflict_id = ?", (conflict_id,)).fetchone()
        if not row:
            raise ValueError(f"Conflict '{conflict_id}' not found.")
        conn.execute(
            """
            UPDATE project_conflicts
            SET status = 'RESOLVED', resolved_by = ?, resolution_note = ?, resolved_at = ?
            WHERE conflict_id = ?
            """,
            (resolved_by, resolution_note, now, conflict_id),
        )
    return dict(conn.execute("SELECT * FROM project_conflicts WHERE conflict_id = ?", (conflict_id,)).fetchone())


def get_provenance_record(conn: sqlite3.Connection, knowledge_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT pk.*, ps.relative_path, ps.source_type, ps.content_hash, ps.source_version
        FROM project_knowledge pk
        JOIN project_sources ps ON pk.source_id = ps.source_id
        WHERE pk.knowledge_id = ?
        """,
        (knowledge_id,),
    ).fetchone()
    return dict(row) if row else None


def recover_incomplete_runs_records(conn: sqlite3.Connection, project_scope: str | None = None) -> int:
    """Mark interrupted RUNNING runs as FAILED so startup state is clean and auditable."""
    now = datetime.now(UTC).isoformat()
    with db_transaction(conn, immediate=True):
        if project_scope:
            cur = conn.execute(
                "UPDATE project_processing_runs SET status = 'FAILED', error_message = 'Recovered after interrupted run', completed_at = ? WHERE project_scope = ? AND status = 'RUNNING'",
                (now, project_scope),
            )
        else:
            cur = conn.execute(
                "UPDATE project_processing_runs SET status = 'FAILED', error_message = 'Recovered after interrupted run', completed_at = ? WHERE status = 'RUNNING'",
                (now,),
            )
        return cur.rowcount


def compute_diagnostics(conn: sqlite3.Connection, project_scope: str | None = None) -> dict[str, Any]:
    scope_clause = " WHERE project_scope = ?" if project_scope else ""
    params = (project_scope,) if project_scope else ()
    src_cnt = conn.execute(f"SELECT count(*) FROM project_sources{scope_clause}", params).fetchone()[0]
    err_cnt = conn.execute(
        "SELECT count(*) FROM project_sources WHERE status = 'ERROR'" + (" AND project_scope = ?" if project_scope else ""),
        params,
    ).fetchone()[0]
    pk_cnt = conn.execute(
        "SELECT count(*) FROM project_knowledge WHERE is_current = 1" + (" AND project_scope = ?" if project_scope else ""),
        params,
    ).fetchone()[0]
    open_conf = conn.execute(
        "SELECT count(*) FROM project_conflicts WHERE status = 'OPEN'" + (" AND project_scope = ?" if project_scope else ""),
        params,
    ).fetchone()[0]
    running_runs = conn.execute(
        "SELECT count(*) FROM project_processing_runs WHERE status = 'RUNNING'" + (" AND project_scope = ?" if project_scope else ""),
        params,
    ).fetchone()[0]
    return {
        "sources_registered": int(src_cnt),
        "source_errors": int(err_cnt),
        "current_knowledge_items": int(pk_cnt),
        "open_conflicts": int(open_conf),
        "interrupted_runs": int(running_runs),
    }


__all__ = [
    "compute_diagnostics",
    "get_document_versions_rows",
    "get_history_rows",
    "get_project_state_rows",
    "get_provenance_record",
    "list_conflict_rows",
    "query_project_state_at",
    "recover_incomplete_runs_records",
    "resolve_conflict_record",
    "row_to_knowledge_item",
]
