"""
Bitemporal historical revision and decision-evolution timeline reconstruction (Layer 5)
for ProjectContextAssembler.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from unimemory.project_intelligence.resolution import EntityResolver


def gather_historical_context(
    conn: sqlite3.Connection,
    project_scope: str,
    entity_names_lower: set[str],
) -> list[dict[str, Any]]:
    """Reconstruct revision, supersession, and proposal/approval evolution timeline."""
    if not entity_names_lower:
        return []
    history_entries: list[dict[str, Any]] = []
    placeholders = ",".join("?" for _ in entity_names_lower)
    rows = conn.execute(
        f"""
        SELECT * FROM project_knowledge
        WHERE project_scope = ? AND lower(canonical_name) IN ({placeholders})
        ORDER BY canonical_name ASC, revision ASC, tx_from ASC
        """,
        (project_scope, *sorted(entity_names_lower)),
    ).fetchall()

    proposal_ids: set[str] = set()
    for r in rows:
        meta = json.loads(r["metadata_json"] or "{}")
        pid = meta.get("proposal_id")
        if pid:
            proposal_ids.add(str(pid))
        history_entries.append({
            "kind": "KNOWLEDGE_REVISION",
            "knowledge_id": r["knowledge_id"],
            "canonical_name": r["canonical_name"],
            "revision": int(r["revision"]),
            "plan_status": r["plan_status"],
            "implementation_status": r["implementation_status"],
            "verification_status": r["verification_status"],
            "superseded_by": r["superseded_by"],
            "is_current": bool(r["is_current"]),
            "valid_from": r["valid_from"],
            "valid_to": r["valid_to"],
            "tx_from": r["tx_from"],
            "tx_to": r["tx_to"],
            "source_id": r["source_id"],
            "proposal_id": pid,
            "approval_id": meta.get("approval_id"),
        })

    for pid in sorted(proposal_ids):
        pr = conn.execute(
            "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
            (pid, project_scope),
        ).fetchone()
        if pr:
            apprs = [
                dict(a)
                for a in conn.execute(
                    "SELECT actor_id, actor_type, decision, rationale, decided_at FROM approval_records WHERE proposal_id = ? ORDER BY decided_at ASC",
                    (pid,),
                ).fetchall()
            ]
            history_entries.append({
                "kind": "PROPOSAL_DECISION",
                "proposal_id": pid,
                "proposal_type": pr["proposal_type"],
                "lifecycle_status": pr["lifecycle_status"],
                "source_path": pr["source_path"],
                "summary": pr["summary"],
                "approvals": apprs,
            })
    return history_entries


def explain_decision_history_timeline(
    conn: sqlite3.Connection,
    resolver: EntityResolver,
    project_scope: str,
    entity_name: str,
) -> dict[str, Any]:
    """Deterministically answer 'Why did <entity> change?' from historical revisions, supersessions, and approvals."""
    resolved = resolver.resolve_entity_name(project_scope, entity_name)
    target_name = resolved["resolved"]["canonical_name"] if resolved["resolved"] else entity_name

    revisions = [
        dict(r)
        for r in conn.execute(
            """
            SELECT * FROM project_knowledge
            WHERE project_scope = ? AND lower(canonical_name) = lower(?)
            ORDER BY revision ASC, tx_from ASC
            """,
            (project_scope, target_name),
        ).fetchall()
    ]
    superseded_targets = [
        dict(r)
        for r in conn.execute(
            """
            SELECT * FROM project_knowledge
            WHERE project_scope = ? AND superseded_by IN (
                SELECT knowledge_id FROM project_knowledge WHERE project_scope = ? AND lower(canonical_name) = lower(?)
            )
            ORDER BY revision ASC, tx_from ASC
            """,
            (project_scope, project_scope, target_name),
        ).fetchall()
    ]
    names_for_hist = {target_name.lower()} | {str(r["canonical_name"]).lower() for r in superseded_targets}
    timeline = gather_historical_context(conn, project_scope, names_for_hist)

    return {
        "project_scope": project_scope,
        "queried_entity": entity_name,
        "resolved_canonical_name": target_name,
        "revision_count": len(revisions),
        "superseded_predecessors": [
            {
                "knowledge_id": r["knowledge_id"],
                "canonical_name": r["canonical_name"],
                "source_id": r["source_id"],
                "valid_to": r["valid_to"],
                "superseded_by": r["superseded_by"],
            }
            for r in superseded_targets
        ],
        "timeline": timeline,
    }


__all__ = ["explain_decision_history_timeline", "gather_historical_context"]
