"""Builder and query helpers for PlanComparator."""

from __future__ import annotations

import sqlite3
from typing import Any, Literal

ChangeClassification = Literal[
    "ADDITION",
    "EXTENSION",
    "REPLACEMENT",
    "SUPERSESSION",
    "CONFLICT",
    "UNRESOLVED",
]


def resolve_existing_knowledge(
    conn: sqlite3.Connection,
    *,
    project_scope: str,
    canonical_name: str,
    as_of_valid_at: str | None,
    as_of_tx_at: str | None,
) -> list[sqlite3.Row]:
    """Query current or bitemporal point-in-time knowledge rows for a canonical name."""
    if as_of_valid_at or as_of_tx_at:
        clauses = ["project_scope = ?", "lower(canonical_name) = lower(?)"]
        params: list[Any] = [project_scope, canonical_name]
        if as_of_valid_at:
            clauses.extend(["valid_from <= ?", "(valid_to IS NULL OR valid_to > ?)"])
            params.extend([as_of_valid_at, as_of_valid_at])
        if as_of_tx_at:
            clauses.extend(["tx_from <= ?", "(tx_to IS NULL OR tx_to > ?)"])
            params.extend([as_of_tx_at, as_of_tx_at])
        where_sql = " AND ".join(clauses)
        return conn.execute(
            f"SELECT * FROM project_knowledge WHERE {where_sql} ORDER BY revision DESC",
            tuple(params),
        ).fetchall()
    return conn.execute(
        """
        SELECT * FROM project_knowledge
        WHERE project_scope = ? AND lower(canonical_name) = lower(?) AND is_current = 1
        ORDER BY revision DESC
        """,
        (project_scope, canonical_name),
    ).fetchall()


def build_source_provenance(
    *,
    relative_path: str,
    source_document_id: str,
    source_version_id: str,
    item: Any,
) -> dict[str, Any]:
    """Build deterministic source provenance metadata for a compared item."""
    return {
        "relative_path": relative_path,
        "source_document_id": source_document_id,
        "source_version_id": source_version_id,
        "source_section": item.source_section,
        "line_start": item.metadata.get("line_start"),
        "line_end": item.metadata.get("line_end"),
        "extraction_method": item.extraction_method,
    }


def build_comparison_payload(
    *,
    plan_status: str,
    impl_status: str,
    ver_status: str,
    metadata: dict[str, Any],
    **extra: Any,
) -> dict[str, Any]:
    """Build the standardized payload dictionary for a compared item."""
    payload: dict[str, Any] = {
        "plan_status": plan_status,
        "implementation_status": impl_status,
        "verification_status": ver_status,
        "metadata": metadata,
    }
    payload.update(extra)
    return payload


def build_comparison_entry(
    *,
    order_idx: int,
    entity_type: str,
    canonical_name: str,
    description: str,
    classification: ChangeClassification,
    recommended_operation: str,
    provenance: dict[str, Any],
    confidence: float,
    certainty: str,
    evidence: list[str],
    payload: dict[str, Any],
    conflict_type: str | None = None,
    existing_knowledge_id: str | None = None,
    existing_canonical_name: str | None = None,
    existing_source_id: str | None = None,
    unresolved_reasons: list[str] | None = None,
) -> dict[str, Any]:
    """Build a standardized comparison result entry for one extracted item."""
    return {
        "order": order_idx,
        "entity_type": entity_type,
        "canonical_name": canonical_name,
        "description": description,
        "classification": classification,
        "conflict_type": conflict_type,
        "recommended_operation": recommended_operation,
        "existing_knowledge_id": existing_knowledge_id,
        "existing_canonical_name": existing_canonical_name,
        "existing_source_id": existing_source_id,
        "evidence": evidence,
        "source_provenance": provenance,
        "confidence": float(confidence),
        "certainty": certainty,
        "unresolved_reasons": unresolved_reasons if unresolved_reasons is not None else [],
        "payload": payload,
    }


def build_comparison_explanation(
    *,
    relative_path: str,
    source_category: str,
    source_version_id: str,
    content_hash: str,
    compared_items: list[dict[str, Any]],
    conflicts: list[dict[str, Any]],
    supersessions: list[dict[str, Any]],
    unresolved_items: list[dict[str, Any]],
    auth_warnings: list[str],
) -> tuple[str, dict[str, Any]]:
    """Compute deterministic impact level (I1..I4) and structured explanation."""
    impact_level = "I1"
    if conflicts:
        impact_level = "I4"
    elif supersessions or any(c["classification"] == "REPLACEMENT" for c in compared_items):
        impact_level = "I3"
    elif compared_items:
        impact_level = "I2"

    affected_names = sorted(
        {
            c["existing_canonical_name"]
            for c in compared_items
            if c.get("existing_canonical_name")
        }
    )
    uncertain_list = [
        f"{u['canonical_name']}: {', '.join(u['unresolved_reasons'])}"
        for u in unresolved_items
    ]
    explanation = {
        "what_changed": f"{len(compared_items)} candidate items across {relative_path} ({source_category})",
        "source_document": f"{relative_path} (version_id={source_version_id}, hash={content_hash[:12]})",
        "affected_existing_items": affected_names,
        "why_change_needed": (
            f"Detected {len(conflicts)} conflict(s), {len(supersessions)} supersession(s), "
            f"{sum(1 for c in compared_items if c['classification'] == 'ADDITION')} addition(s), "
            f"{sum(1 for c in compared_items if c['classification'] == 'EXTENSION')} extension(s), "
            f"{sum(1 for c in compared_items if c['classification'] == 'REPLACEMENT')} replacement(s)."
        ),
        "supporting_evidence": auth_warnings or [f"Parsed deterministically from {relative_path}"],
        "uncertain_items": uncertain_list,
        "if_approved": "Approved operations integrate atomically as new bitemporal revisions.",
        "if_rejected": "Authoritative current project_knowledge, tx_to, and source history remain untouched.",
    }
    return impact_level, explanation
