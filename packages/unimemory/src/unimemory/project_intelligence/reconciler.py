"""
Deterministic Project Knowledge Reconciler (`UM-PIE`).

Compares incoming extracted knowledge against existing `project_knowledge`,
enforces source authority, preserves bitemporal history, detects conflicts,
and updates `semantic_triplets` + `memory_fts`.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from pathlib import Path
from datetime import UTC, datetime
from typing import Any

from unimemory.db import delete_fts_entry, upsert_fts_entry
from unimemory.project_intelligence.authority import (
    IMPLEMENTATION_AUTHORITY_SOURCES,
    PLAN_AUTHORITY_SOURCES,
    VERIFICATION_AUTHORITY_SOURCES,
    determine_allowed_statuses,
)
from unimemory.project_intelligence.extractor import ExtractedKnowledge, ExtractedRelation
from unimemory.semantic import SemanticGraphManager


def _deterministic_knowledge_id(project_scope: str, source_id: str, entity_type: str, canonical_name: str, rev: int) -> str:
    raw = f"{project_scope}|{source_id}|{entity_type}|{canonical_name.lower()}|{rev}"
    return f"pk-{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


def _looks_contradictory(desc_a: str, desc_b: str) -> bool:
    a = desc_a.lower()
    b = desc_b.lower()
    if a == b:
        return False
    neg_pairs = [
        ("must not", "must"),
        ("forbidden", "required"),
        ("deny", "allow"),
        ("never", "always"),
        ("disable", "enable"),
        ("offline", "cloud-only"),
    ]
    for neg, pos in neg_pairs:
        if (neg in a and pos in b and neg not in b) or (neg in b and pos in a and neg not in a):
            return True
    return False


class KnowledgeReconciler:
    """Reconciles extracted knowledge items and relations into SQLite + FTS5 + Semantic Graph."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ):
        self.conn = conn
        self.semantic = SemanticGraphManager(
            conn,
            project_scope=project_scope,
            expected_database_path=expected_database_path,
        )

    def reconcile_source_knowledge(
        self,
        *,
        project_scope: str,
        source_id: str,
        source_category: str,
        frontmatter: dict[str, Any],
        items: list[ExtractedKnowledge],
        relations: list[ExtractedRelation],
        now_iso: str | None = None,
    ) -> dict[str, Any]:
        now = now_iso or datetime.now(UTC).isoformat()
        cur = self.conn.cursor()

        plan_status, impl_status, ver_status, auth_warnings = determine_allowed_statuses(
            source_category, frontmatter
        )

        # Retire previous current items from THIS exact source_id before re-inserting updated version
        old_from_source = cur.execute(
            "SELECT knowledge_id, revision FROM project_knowledge WHERE project_scope = ? AND source_id = ? AND is_current = 1",
            (project_scope, source_id),
        ).fetchall()
        prev_rev = max([int(r["revision"]) for r in old_from_source], default=0)
        for row in old_from_source:
            cur.execute(
                "UPDATE project_knowledge SET is_current = 0, tx_to = ? WHERE knowledge_id = ?",
                (now, row["knowledge_id"]),
            )
            delete_fts_entry(self.conn, doc_id=row["knowledge_id"], tier_name="project_knowledge")

        extracted_count = 0
        conflict_count = 0
        superseded_count = 0

        for item in items:
            # Check if an older superseded item is being reintroduced
            superseded_match = cur.execute(
                """
                SELECT knowledge_id, superseded_by FROM project_knowledge
                WHERE project_scope = ? AND lower(canonical_name) = lower(?) AND plan_status = 'SUPERSEDED'
                LIMIT 1
                """,
                (project_scope, item.canonical_name),
            ).fetchone()
            if superseded_match and source_category in PLAN_AUTHORITY_SOURCES and not item.supersedes:
                # Reintroduction of superseded decision -> record conflict & keep non-current
                conflict_id = f"conf-{uuid.uuid4().hex[:12]}"
                cur.execute(
                    """
                    INSERT INTO project_conflicts (
                        conflict_id, project_scope, entity_name, conflict_type,
                        existing_knowledge_id, incoming_knowledge_id, existing_source_id, incoming_source_id,
                        details, status, created_at
                    ) VALUES (?, ?, ?, 'REINTRODUCED_SUPERSEDED', ?, ?, ?, ?, ?, 'OPEN', ?)
                    """,
                    (
                        conflict_id,
                        project_scope,
                        item.canonical_name,
                        superseded_match["knowledge_id"],
                        "blocked",
                        "superseded-history",
                        source_id,
                        f"Reintroduced '{item.canonical_name}' was already superseded by {superseded_match['superseded_by']}.",
                        now,
                    ),
                )
                conflict_count += 1
                continue

            # Check existing current items with same canonical_name in this project_scope
            existing_rows = cur.execute(
                """
                SELECT * FROM project_knowledge
                WHERE project_scope = ? AND lower(canonical_name) = lower(?) AND is_current = 1
                """,
                (project_scope, item.canonical_name),
            ).fetchall()

            # Evidence-based status promotion: strict append-only bitemporal revision
            if existing_rows and source_category in (IMPLEMENTATION_AUTHORITY_SOURCES | VERIFICATION_AUTHORITY_SOURCES):
                for ex in existing_rows:
                    new_impl = impl_status if source_category in IMPLEMENTATION_AUTHORITY_SOURCES else ex["implementation_status"]
                    new_ver = ver_status if source_category in VERIFICATION_AUTHORITY_SOURCES else ex["verification_status"]
                    next_rev = int(ex["revision"]) + 1
                    new_kid = _deterministic_knowledge_id(
                        project_scope,
                        ex["source_id"],
                        ex["entity_type"],
                        ex["canonical_name"],
                        next_rev,
                    )
                    cur.execute(
                        "UPDATE project_knowledge SET is_current = 0, tx_to = ? WHERE knowledge_id = ?",
                        (now, ex["knowledge_id"]),
                    )
                    delete_fts_entry(self.conn, doc_id=ex["knowledge_id"], tier_name="project_knowledge")
                    cur.execute(
                        """
                        INSERT INTO project_knowledge (
                            knowledge_id, project_scope, entity_type, canonical_name, description,
                            source_id, source_section, extraction_method, confidence,
                            plan_status, implementation_status, verification_status, deployment_status,
                            revision, superseded_by, valid_from, valid_to, is_current, tx_from, tx_to, metadata_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, NULL, ?)
                        """,
                        (
                            new_kid,
                            ex["project_scope"],
                            ex["entity_type"],
                            ex["canonical_name"],
                            ex["description"],
                            ex["source_id"],
                            ex["source_section"],
                            ex["extraction_method"],
                            float(ex["confidence"]),
                            ex["plan_status"],
                            new_impl,
                            new_ver,
                            ex["deployment_status"],
                            next_rev,
                            ex["superseded_by"],
                            ex["valid_from"],
                            ex["valid_to"],
                            now,
                            ex["metadata_json"],
                        ),
                    )
                    upsert_fts_entry(
                        self.conn,
                        doc_id=new_kid,
                        tier_name="project_knowledge",
                        entity_key=ex["canonical_name"],
                        content_text=f"{ex['entity_type']} {ex['canonical_name']} {ex['description']} Plan={ex['plan_status']} Impl={new_impl} Ver={new_ver}",
                        project=project_scope,
                    )
                extracted_count += 1
                continue

            # Check authority / contradiction against existing current rows from other sources
            keep_incoming_current = 1
            new_rev = prev_rev + 1
            kid = _deterministic_knowledge_id(project_scope, source_id, item.entity_type, item.canonical_name, new_rev)

            for ex in existing_rows:
                if ex["source_id"] == source_id:
                    continue
                if ex["plan_status"] == "APPROVED" and plan_status in ("DRAFT", "PROPOSED") and not item.supersedes:
                    # Draft/Proposed cannot overwrite Approved -> record AUTHORITY_VIOLATION
                    conflict_id = f"conf-{uuid.uuid4().hex[:12]}"
                    cur.execute(
                        """
                        INSERT INTO project_conflicts (
                            conflict_id, project_scope, entity_name, conflict_type,
                            existing_knowledge_id, incoming_knowledge_id, existing_source_id, incoming_source_id,
                            details, status, created_at
                        ) VALUES (?, ?, ?, 'AUTHORITY_VIOLATION', ?, ?, ?, ?, ?, 'OPEN', ?)
                        """,
                        (
                            conflict_id,
                            project_scope,
                            item.canonical_name,
                            ex["knowledge_id"],
                            kid,
                            ex["source_id"],
                            source_id,
                            f"Unapproved {plan_status} source '{source_id}' attempted to overwrite APPROVED '{item.canonical_name}'.",
                            now,
                        ),
                    )
                    conflict_count += 1
                    keep_incoming_current = 0
                elif _looks_contradictory(ex["description"], item.description):
                    conflict_id = f"conf-{uuid.uuid4().hex[:12]}"
                    cur.execute(
                        """
                        INSERT INTO project_conflicts (
                            conflict_id, project_scope, entity_name, conflict_type,
                            existing_knowledge_id, incoming_knowledge_id, existing_source_id, incoming_source_id,
                            details, status, created_at
                        ) VALUES (?, ?, ?, 'CONTRADICTORY_REQUIREMENT', ?, ?, ?, ?, ?, 'OPEN', ?)
                        """,
                        (
                            conflict_id,
                            project_scope,
                            item.canonical_name,
                            ex["knowledge_id"],
                            kid,
                            ex["source_id"],
                            source_id,
                            f"Conflict on '{item.canonical_name}': '{ex['description'][:120]}' vs '{item.description[:120]}'.",
                            now,
                        ),
                    )
                    conflict_count += 1

            # Handle explicit supersession
            if item.supersedes:
                sup_rows = cur.execute(
                    """
                    SELECT knowledge_id FROM project_knowledge
                    WHERE project_scope = ? AND (lower(canonical_name) = lower(?) OR knowledge_id = ?) AND is_current = 1
                    """,
                    (project_scope, item.supersedes, item.supersedes),
                ).fetchall()
                for sr in sup_rows:
                    cur.execute(
                        """
                        UPDATE project_knowledge
                        SET plan_status = 'SUPERSEDED', superseded_by = ?, is_current = 0, valid_to = ?, tx_to = ?
                        WHERE knowledge_id = ?
                        """,
                        (kid, now, now, sr["knowledge_id"]),
                    )
                    delete_fts_entry(self.conn, doc_id=sr["knowledge_id"], tier_name="project_knowledge")
                    superseded_count += 1

            # Handle explicit conflicts_with
            if item.conflicts_with:
                c_rows = cur.execute(
                    """
                    SELECT knowledge_id, source_id FROM project_knowledge
                    WHERE project_scope = ? AND lower(canonical_name) = lower(?) AND is_current = 1
                    """,
                    (project_scope, item.conflicts_with),
                ).fetchall()
                for cr in c_rows:
                    conflict_id = f"conf-{uuid.uuid4().hex[:12]}"
                    cur.execute(
                        """
                        INSERT INTO project_conflicts (
                            conflict_id, project_scope, entity_name, conflict_type,
                            existing_knowledge_id, incoming_knowledge_id, existing_source_id, incoming_source_id,
                            details, status, created_at
                        ) VALUES (?, ?, ?, 'EXPLICIT_CONFLICT', ?, ?, ?, ?, ?, 'OPEN', ?)
                        """,
                        (
                            conflict_id,
                            project_scope,
                            item.canonical_name,
                            cr["knowledge_id"],
                            kid,
                            cr["source_id"],
                            source_id,
                            f"'{item.canonical_name}' explicitly conflicts with '{item.conflicts_with}'.",
                            now,
                        ),
                    )
                    conflict_count += 1

            # Handle deprecation
            eff_plan_status = "DEPRECATED" if item.deprecated_by else plan_status

            cur.execute(
                """
                INSERT OR REPLACE INTO project_knowledge (
                    knowledge_id, project_scope, entity_type, canonical_name, description,
                    source_id, source_section, extraction_method, confidence,
                    plan_status, implementation_status, verification_status, deployment_status,
                    revision, superseded_by, valid_from, valid_to, is_current, tx_from, tx_to, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'NOT_DEPLOYED', ?, NULL, ?, NULL, ?, ?, NULL, ?)
                """,
                (
                    kid,
                    project_scope,
                    item.entity_type,
                    item.canonical_name,
                    item.description,
                    source_id,
                    item.source_section,
                    item.extraction_method,
                    item.confidence,
                    eff_plan_status,
                    impl_status,
                    ver_status,
                    new_rev,
                    now,
                    keep_incoming_current,
                    now,
                    json.dumps({**item.metadata, "authority_warnings": auth_warnings}),
                ),
            )
            if keep_incoming_current:
                upsert_fts_entry(
                    self.conn,
                    doc_id=kid,
                    tier_name="project_knowledge",
                    entity_key=item.canonical_name,
                    content_text=f"{item.entity_type} {item.canonical_name} {item.description} {item.source_section} Plan={eff_plan_status} Impl={impl_status} Ver={ver_status}",
                    project=project_scope,
                )
            extracted_count += 1

        # Integrate relationships into existing SemanticGraphManager (`semantic_triplets`)
        for rel in relations:
            self.semantic.add_fact(
                subject=rel.subject,
                predicate=rel.predicate,
                target_object=rel.obj,
                confidence=rel.confidence,
                provenance=f"um_pie:{project_scope}:{source_id}",
                authority=source_category,
            )

        return {
            "extracted_count": extracted_count,
            "conflict_count": conflict_count,
            "superseded_count": superseded_count,
            "relationship_count": len(relations),
            "authority_warnings": auth_warnings,
        }
