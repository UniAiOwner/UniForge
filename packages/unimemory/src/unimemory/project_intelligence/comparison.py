"""
Deterministic Plan-vs-Plan Comparison & Supersession Engine (`UM-PIE` Phase 3 Workstream B).

Compares an incoming document version against existing bitemporal `project_knowledge`
without requiring any LLM or network access. Never guesses resolution of conflicts or
ambiguous entities.
"""

from __future__ import annotations

from datetime import UTC, datetime
import hashlib
import json
import sqlite3
from typing import Any

from unimemory.project_intelligence.authority import (
    IMPLEMENTATION_AUTHORITY_SOURCES,
    VERIFICATION_AUTHORITY_SOURCES,
    classify_source_category,
    determine_allowed_statuses,
)
from unimemory.project_intelligence.comparison_builders import (
    ChangeClassification,
    build_comparison_entry,
    build_comparison_explanation,
    build_comparison_payload,
    build_source_provenance,
    resolve_existing_knowledge,
)
from unimemory.project_intelligence.extractor import (
    extract_from_json,
    extract_from_markdown,
    extract_from_source_code,
    parse_frontmatter,
)
from unimemory.project_intelligence.reconciler import _looks_contradictory
from unimemory.project_intelligence.resolution import EntityResolver

__all__ = [
    "ChangeClassification",
    "PlanComparator",
    "compare_plan_against_reality",
]


class PlanComparator:
    """Deterministically compares incoming plan/doc versions against active/historical project knowledge."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.resolver = EntityResolver(conn)

    def compare_document(
        self,
        *,
        project_scope: str,
        relative_path: str,
        raw_text: str,
        source_document_id: str,
        source_version_id: str,
        as_of_valid_at: str | None = None,
        as_of_tx_at: str | None = None,
    ) -> dict[str, Any]:
        """Parse and deterministically compare an incoming document against project knowledge."""
        content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
        fm, body = parse_frontmatter(raw_text) if relative_path.lower().endswith(".md") else ({}, raw_text)
        if relative_path.lower().endswith(".json"):
            try:
                parsed_json = json.loads(raw_text)
                if isinstance(parsed_json, dict):
                    fm = parsed_json
            except json.JSONDecodeError:
                fm = {}
        source_category = classify_source_category(relative_path, fm)
        plan_status, impl_status, ver_status, auth_warnings = determine_allowed_statuses(source_category, fm)

        if relative_path.lower().endswith(".md"):
            items, relations = extract_from_markdown(
                relative_path=relative_path,
                text=body,
                frontmatter=fm,
                source_category=source_category,
            )
        elif relative_path.lower().endswith(".json"):
            items, relations = extract_from_json(
                relative_path=relative_path,
                text=raw_text,
                source_category=source_category,
            )
        else:
            items, relations = extract_from_source_code(
                relative_path=relative_path,
                text=raw_text,
            )

        compared_items: list[dict[str, Any]] = []
        conflicts: list[dict[str, Any]] = []
        supersessions: list[dict[str, Any]] = []
        unresolved_items: list[dict[str, Any]] = []

        for order_idx, item in enumerate(items):
            entry = self._compare_single_item(
                project_scope=project_scope,
                source_document_id=source_document_id,
                source_version_id=source_version_id,
                relative_path=relative_path,
                source_category=source_category,
                plan_status=plan_status,
                impl_status=impl_status,
                ver_status=ver_status,
                item=item,
                order_idx=order_idx,
                as_of_valid_at=as_of_valid_at,
                as_of_tx_at=as_of_tx_at,
            )
            compared_items.append(entry)
            if entry["classification"] == "CONFLICT":
                conflicts.append(entry)
            elif entry["classification"] == "SUPERSESSION":
                supersessions.append(entry)
            elif entry["classification"] == "UNRESOLVED":
                unresolved_items.append(entry)

        impact_level, explanation = build_comparison_explanation(
            relative_path=relative_path,
            source_category=source_category,
            source_version_id=source_version_id,
            content_hash=content_hash,
            compared_items=compared_items,
            conflicts=conflicts,
            supersessions=supersessions,
            unresolved_items=unresolved_items,
            auth_warnings=auth_warnings,
        )

        return {
            "project_scope": project_scope,
            "source_document_id": source_document_id,
            "source_version_id": source_version_id,
            "source_path": relative_path,
            "source_category": source_category,
            "source_content_hash": content_hash,
            "plan_status": plan_status,
            "implementation_status": impl_status,
            "verification_status": ver_status,
            "authority_warnings": auth_warnings,
            "impact_level": impact_level,
            "items": compared_items,
            "relations": [
                {"subject": r.subject, "predicate": r.predicate, "obj": r.obj, "confidence": r.confidence}
                for r in relations
            ],
            "conflicts": conflicts,
            "supersessions": supersessions,
            "unresolved_items": unresolved_items,
            "explanation": explanation,
        }

    def _lookup_existing(
        self,
        *,
        project_scope: str,
        canonical_name: str,
        as_of_valid_at: str | None,
        as_of_tx_at: str | None,
    ) -> list[sqlite3.Row]:
        return resolve_existing_knowledge(
            self.conn,
            project_scope=project_scope,
            canonical_name=canonical_name,
            as_of_valid_at=as_of_valid_at,
            as_of_tx_at=as_of_tx_at,
        )

    def _compare_single_item(
        self,
        *,
        project_scope: str,
        source_document_id: str,
        source_version_id: str,
        relative_path: str,
        source_category: str,
        plan_status: str,
        impl_status: str,
        ver_status: str,
        item: Any,
        order_idx: int,
        as_of_valid_at: str | None,
        as_of_tx_at: str | None,
    ) -> dict[str, Any]:
        provenance = build_source_provenance(
            relative_path=relative_path,
            source_document_id=source_document_id,
            source_version_id=source_version_id,
            item=item,
        )
        certainty = str(item.metadata.get("certainty", "EXPLICIT"))
        base_payload = build_comparison_payload(
            plan_status=plan_status,
            impl_status=impl_status,
            ver_status=ver_status,
            metadata=item.metadata,
        )

        # 1. Check historical superseded collision
        sup_hist = self.conn.execute(
            """
            SELECT knowledge_id, superseded_by, source_id FROM project_knowledge
            WHERE project_scope = ? AND lower(canonical_name) = lower(?) AND plan_status = 'SUPERSEDED'
            ORDER BY revision DESC LIMIT 1
            """,
            (project_scope, item.canonical_name),
        ).fetchone()
        if sup_hist and not item.supersedes:
            return build_comparison_entry(
                order_idx=order_idx,
                entity_type=item.entity_type,
                canonical_name=item.canonical_name,
                description=item.description,
                classification="CONFLICT",
                conflict_type="REINTRODUCED_SUPERSEDED",
                recommended_operation="CONFLICT_HOLD",
                existing_knowledge_id=sup_hist["knowledge_id"],
                existing_canonical_name=item.canonical_name,
                existing_source_id=sup_hist["source_id"],
                evidence=[f"Entity '{item.canonical_name}' was superseded by '{sup_hist['superseded_by']}'."],
                provenance=provenance,
                confidence=item.confidence,
                certainty="CONFLICTED",
                payload={
                    **base_payload,
                    "supersedes": item.supersedes,
                    "conflicts_with": item.conflicts_with,
                    "deprecated_by": item.deprecated_by,
                },
            )

        # 2. Explicit supersession
        if item.supersedes:
            sup_targets = self._lookup_existing(
                project_scope=project_scope,
                canonical_name=item.supersedes,
                as_of_valid_at=as_of_valid_at,
                as_of_tx_at=as_of_tx_at,
            )
            if not sup_targets:
                sup_targets = self.conn.execute(
                    "SELECT * FROM project_knowledge WHERE project_scope = ? AND knowledge_id = ? AND is_current = 1",
                    (project_scope, item.supersedes),
                ).fetchall()
            if not sup_targets:
                return build_comparison_entry(
                    order_idx=order_idx,
                    entity_type=item.entity_type,
                    canonical_name=item.canonical_name,
                    description=item.description,
                    classification="UNRESOLVED",
                    recommended_operation="UNRESOLVED_HOLD",
                    existing_canonical_name=item.supersedes,
                    evidence=[f"Declared supersedes target '{item.supersedes}' was not found in active knowledge."],
                    provenance=provenance,
                    confidence=item.confidence,
                    certainty="UNRESOLVED",
                    unresolved_reasons=[f"missing_supersession_target:{item.supersedes}"],
                    payload={**base_payload, "supersedes": item.supersedes},
                )

            target_row = sup_targets[0]
            if target_row["plan_status"] == "APPROVED" and plan_status in ("DRAFT", "PROPOSED"):
                return build_comparison_entry(
                    order_idx=order_idx,
                    entity_type=item.entity_type,
                    canonical_name=item.canonical_name,
                    description=item.description,
                    classification="CONFLICT",
                    conflict_type="AUTHORITY_VIOLATION",
                    recommended_operation="CONFLICT_HOLD",
                    existing_knowledge_id=target_row["knowledge_id"],
                    existing_canonical_name=target_row["canonical_name"],
                    existing_source_id=target_row["source_id"],
                    evidence=[
                        f"Unapproved {plan_status} source attempts to supersede APPROVED '{target_row['canonical_name']}'."
                    ],
                    provenance=provenance,
                    confidence=item.confidence,
                    certainty="CONFLICTED",
                    unresolved_reasons=["insufficient_authority_to_supersede_approved"],
                    payload={**base_payload, "supersedes": item.supersedes},
                )

            return build_comparison_entry(
                order_idx=order_idx,
                entity_type=item.entity_type,
                canonical_name=item.canonical_name,
                description=item.description,
                classification="SUPERSESSION",
                recommended_operation="SUPERSEDE",
                existing_knowledge_id=target_row["knowledge_id"],
                existing_canonical_name=target_row["canonical_name"],
                existing_source_id=target_row["source_id"],
                evidence=[
                    f"Explicitly supersedes '{target_row['canonical_name']}' ({target_row['knowledge_id']}) with authority {plan_status}."
                ],
                provenance=provenance,
                confidence=item.confidence,
                certainty=certainty,
                payload={
                    **base_payload,
                    "supersedes": item.supersedes,
                    "superseded_target_ids": [r["knowledge_id"] for r in sup_targets],
                },
            )

        # 3. Explicit conflicts_with declaration
        if item.conflicts_with:
            c_rows = self._lookup_existing(
                project_scope=project_scope,
                canonical_name=item.conflicts_with,
                as_of_valid_at=as_of_valid_at,
                as_of_tx_at=as_of_tx_at,
            )
            return build_comparison_entry(
                order_idx=order_idx,
                entity_type=item.entity_type,
                canonical_name=item.canonical_name,
                description=item.description,
                classification="CONFLICT",
                conflict_type="EXPLICIT_CONFLICT",
                recommended_operation="CONFLICT_HOLD",
                existing_knowledge_id=c_rows[0]["knowledge_id"] if c_rows else None,
                existing_canonical_name=item.conflicts_with,
                existing_source_id=c_rows[0]["source_id"] if c_rows else None,
                evidence=[f"Explicitly declared conflicts_with '{item.conflicts_with}'."],
                provenance=provenance,
                confidence=item.confidence,
                certainty="CONFLICTED",
                payload={**base_payload, "conflicts_with": item.conflicts_with},
            )

        # 4. Existing entity resolution (including ambiguity detection without auto-merge)
        existing_rows = self._lookup_existing(
            project_scope=project_scope,
            canonical_name=item.canonical_name,
            as_of_valid_at=as_of_valid_at,
            as_of_tx_at=as_of_tx_at,
        )
        if not existing_rows:
            res_check = self.resolver.resolve_entity_name(project_scope, item.canonical_name)
            if res_check["ambiguous"]:
                return build_comparison_entry(
                    order_idx=order_idx,
                    entity_type=item.entity_type,
                    canonical_name=item.canonical_name,
                    description=item.description,
                    classification="UNRESOLVED",
                    recommended_operation="UNRESOLVED_HOLD",
                    evidence=[f"Ambiguous entity match candidates found: {json.dumps(res_check['candidates'])}"],
                    provenance=provenance,
                    confidence=item.confidence,
                    certainty="UNRESOLVED",
                    unresolved_reasons=["ambiguous_entity_candidates"],
                    payload={**base_payload, "candidates": res_check["candidates"]},
                )
            if res_check["resolved"]:
                existing_rows = self._lookup_existing(
                    project_scope=project_scope,
                    canonical_name=res_check["resolved"]["canonical_name"],
                    as_of_valid_at=as_of_valid_at,
                    as_of_tx_at=as_of_tx_at,
                )

        if existing_rows:
            ex = existing_rows[0]
            if source_category in (IMPLEMENTATION_AUTHORITY_SOURCES | VERIFICATION_AUTHORITY_SOURCES):
                new_impl = impl_status if source_category in IMPLEMENTATION_AUTHORITY_SOURCES else ex["implementation_status"]
                new_ver = ver_status if source_category in VERIFICATION_AUTHORITY_SOURCES else ex["verification_status"]
                return build_comparison_entry(
                    order_idx=order_idx,
                    entity_type=ex["entity_type"],
                    canonical_name=ex["canonical_name"],
                    description=ex["description"],
                    classification="EXTENSION",
                    recommended_operation="EXTEND",
                    existing_knowledge_id=ex["knowledge_id"],
                    existing_canonical_name=ex["canonical_name"],
                    existing_source_id=ex["source_id"],
                    evidence=[f"{source_category} evidence promotes Impl={new_impl}, Ver={new_ver}."],
                    provenance=provenance,
                    confidence=ex["confidence"],
                    certainty="EXPLICIT",
                    payload=build_comparison_payload(
                        plan_status=ex["plan_status"],
                        impl_status=new_impl,
                        ver_status=new_ver,
                        metadata={**(json.loads(ex["metadata_json"] or "{}")), **(item.metadata or {})},
                    ),
                )

            if ex["plan_status"] == "APPROVED" and plan_status in ("DRAFT", "PROPOSED"):
                return build_comparison_entry(
                    order_idx=order_idx,
                    entity_type=item.entity_type,
                    canonical_name=item.canonical_name,
                    description=item.description,
                    classification="CONFLICT",
                    conflict_type="AUTHORITY_VIOLATION",
                    recommended_operation="CONFLICT_HOLD",
                    existing_knowledge_id=ex["knowledge_id"],
                    existing_canonical_name=ex["canonical_name"],
                    existing_source_id=ex["source_id"],
                    evidence=[f"Incoming {plan_status} source cannot overwrite APPROVED '{ex['canonical_name']}'."],
                    provenance=provenance,
                    confidence=item.confidence,
                    certainty="CONFLICTED",
                    payload=base_payload,
                )

            if ex["source_id"] != source_document_id and _looks_contradictory(ex["description"], item.description):
                return build_comparison_entry(
                    order_idx=order_idx,
                    entity_type=item.entity_type,
                    canonical_name=item.canonical_name,
                    description=item.description,
                    classification="CONFLICT",
                    conflict_type="CONTRADICTORY_REQUIREMENT",
                    recommended_operation="CONFLICT_HOLD",
                    existing_knowledge_id=ex["knowledge_id"],
                    existing_canonical_name=ex["canonical_name"],
                    existing_source_id=ex["source_id"],
                    evidence=[
                        f"Contradictory description vs '{ex['knowledge_id']}': '{ex['description'][:80]}' vs '{item.description[:80]}'."
                    ],
                    provenance=provenance,
                    confidence=item.confidence,
                    certainty="CONFLICTED",
                    payload=base_payload,
                )

            if item.metadata.get("ambiguous"):
                unresolved_reasons = list(item.metadata.get("ambiguity_reasons") or ["ambiguous_statement"])
                return build_comparison_entry(
                    order_idx=order_idx,
                    entity_type=item.entity_type,
                    canonical_name=item.canonical_name,
                    description=item.description,
                    classification="UNRESOLVED",
                    recommended_operation="UNRESOLVED_HOLD",
                    existing_knowledge_id=ex["knowledge_id"],
                    existing_canonical_name=ex["canonical_name"],
                    existing_source_id=ex["source_id"],
                    evidence=["Incoming revision contains ambiguous terminology."],
                    provenance=provenance,
                    confidence=item.confidence,
                    certainty="UNRESOLVED",
                    unresolved_reasons=unresolved_reasons,
                    payload=base_payload,
                )

            classification: ChangeClassification = (
                "REPLACEMENT" if ex["source_id"] == source_document_id else "EXTENSION"
            )
            op = "REPLACE" if classification == "REPLACEMENT" else "EXTEND"
            return build_comparison_entry(
                order_idx=order_idx,
                entity_type=item.entity_type,
                canonical_name=item.canonical_name,
                description=item.description,
                classification=classification,
                recommended_operation=op,
                existing_knowledge_id=ex["knowledge_id"],
                existing_canonical_name=ex["canonical_name"],
                existing_source_id=ex["source_id"],
                evidence=[
                    f"{classification} against existing '{ex['canonical_name']}' ({ex['knowledge_id']}, rev={ex['revision']})."
                ],
                provenance=provenance,
                confidence=item.confidence,
                certainty=certainty,
                payload=base_payload,
            )

        # 5. Ambiguous brand-new item stays UNRESOLVED
        if item.metadata.get("ambiguous") or certainty == "UNRESOLVED":
            unresolved_reasons = list(item.metadata.get("ambiguity_reasons") or ["ambiguous_statement"])
            return build_comparison_entry(
                order_idx=order_idx,
                entity_type=item.entity_type,
                canonical_name=item.canonical_name,
                description=item.description,
                classification="UNRESOLVED",
                recommended_operation="UNRESOLVED_HOLD",
                evidence=["Requirement contains unresolved/ambiguous terms; cannot auto-promote as established fact."],
                provenance=provenance,
                confidence=item.confidence,
                certainty="UNRESOLVED",
                unresolved_reasons=unresolved_reasons,
                payload=base_payload,
            )

        # 6. Clean new entity -> ADDITION
        return build_comparison_entry(
            order_idx=order_idx,
            entity_type=item.entity_type,
            canonical_name=item.canonical_name,
            description=item.description,
            classification="ADDITION",
            recommended_operation="ADD",
            evidence=[f"New {item.entity_type} '{item.canonical_name}' not present in current project knowledge."],
            provenance=provenance,
            confidence=item.confidence,
            certainty=certainty,
            payload=base_payload,
        )


def _parse_ts(raw_ts: str | None) -> datetime | None:
    if not raw_ts:
        return None
    text = str(raw_ts).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


def _normalize_plan_items(plan_items: list[dict[str, Any] | str] | str) -> list[dict[str, Any]]:
    if isinstance(plan_items, str):
        extracted, _ = extract_from_markdown(
            relative_path="PLAN.md",
            text=plan_items,
            frontmatter={},
            source_category="PLAN",
        )
        if extracted:
            return [
                {
                    "name": it.canonical_name,
                    "expected_file": it.metadata.get("file_path"),
                    "expected_hash": it.metadata.get("symbol_hash"),
                    "description": it.description,
                }
                for it in extracted
            ]
        return [
            {
                "name": ln.lstrip("-*# ").strip(),
                "expected_file": None,
                "expected_hash": None,
                "description": ln.strip(),
            }
            for ln in plan_items.splitlines()
            if ln.strip()
        ]

    normalized: list[dict[str, Any]] = []
    for raw in plan_items:
        if isinstance(raw, str):
            normalized.append(
                {
                    "name": raw.strip(),
                    "expected_file": None,
                    "expected_hash": None,
                    "description": raw.strip(),
                }
            )
        elif isinstance(raw, dict):
            name = str(
                raw.get("name")
                or raw.get("canonical_name")
                or raw.get("symbol")
                or raw.get("title")
                or ""
            ).strip()
            normalized.append(
                {
                    "name": name,
                    "expected_file": raw.get("file_path") or raw.get("expected_file"),
                    "expected_hash": raw.get("symbol_hash") or raw.get("expected_hash") or raw.get("content_hash"),
                    "description": str(raw.get("description") or ""),
                }
            )
    return normalized


def compare_plan_against_reality(
    conn: sqlite3.Connection,
    *,
    project_scope: str,
    plan_items: list[dict[str, Any] | str] | str,
    stale_after_hours: float = 24.0,
) -> dict[str, Any]:
    """Compare planned items against codebase_symbols_vfs and project_sources reality."""
    normalized = _normalize_plan_items(plan_items)

    vfs_rows = conn.execute(
        """
        SELECT symbol_name, symbol_type, file_path, line_number, doc_summary, symbol_hash, indexed_at
        FROM codebase_symbols_vfs
        WHERE project = ?
        """,
        (project_scope,),
    ).fetchall()

    source_rows = conn.execute(
        """
        SELECT source_id, relative_path, content_hash, status, last_seen_at, last_processed_at, deleted_at
        FROM project_sources
        WHERE project_scope = ?
        """,
        (project_scope,),
    ).fetchall()

    by_symbol_lower: dict[str, list[dict[str, Any]]] = {}
    latest_vfs_dt: datetime | None = None
    for r in vfs_rows:
        rd = dict(r)
        by_symbol_lower.setdefault(str(rd["symbol_name"]).lower(), []).append(rd)
        dt = _parse_ts(rd.get("indexed_at"))
        if dt is not None and (latest_vfs_dt is None or dt > latest_vfs_dt):
            latest_vfs_dt = dt

    sources_by_path: dict[str, dict[str, Any]] = {}
    latest_source_dt: datetime | None = None
    for r in source_rows:
        rd = dict(r)
        sources_by_path[str(rd["relative_path"])] = rd
        dt = _parse_ts(rd.get("last_processed_at") or rd.get("last_seen_at"))
        if dt is not None and (latest_source_dt is None or dt > latest_source_dt):
            latest_source_dt = dt

    stale_vfs_warning: str | None = None
    now = datetime.now(UTC)
    if not vfs_rows:
        stale_vfs_warning = (
            f"codebase_symbols_vfs is empty for project_scope '{project_scope}'; reality diff may be incomplete."
        )
    elif latest_vfs_dt is not None:
        age_hours = (now - latest_vfs_dt).total_seconds() / 3600.0
        if age_hours > stale_after_hours:
            stale_vfs_warning = (
                f"codebase_symbols_vfs for '{project_scope}' is stale ({age_hours:.1f}h old > {stale_after_hours}h)."
            )
        elif latest_source_dt is not None and latest_source_dt > latest_vfs_dt:
            stale_vfs_warning = (
                f"codebase_symbols_vfs for '{project_scope}' is older than latest project_sources update."
            )

    already_implemented: list[dict[str, Any]] = []
    drifted: list[dict[str, Any]] = []
    new_items: list[dict[str, Any]] = []

    for item in normalized:
        name = item["name"]
        exp_file = item["expected_file"]
        exp_hash = item["expected_hash"]
        matches = by_symbol_lower.get(name.lower(), []) if name else []

        if matches:
            src_row = sources_by_path.get(exp_file) if exp_file else None
            if exp_file and not any(m["file_path"] == exp_file for m in matches):
                drifted.append({
                    **item,
                    "drift_reason": "file_path_mismatch",
                    "actual_files": [m["file_path"] for m in matches],
                })
            elif exp_hash and not any(m.get("symbol_hash") == exp_hash for m in matches):
                drifted.append({
                    **item,
                    "drift_reason": "symbol_hash_mismatch",
                    "actual_hashes": [m.get("symbol_hash") for m in matches],
                })
            elif src_row and (src_row.get("deleted_at") is not None or src_row.get("status") != "ACTIVE"):
                drifted.append({
                    **item,
                    "drift_reason": "source_inactive_or_deleted",
                    "source_status": src_row.get("status"),
                })
            else:
                already_implemented.append({
                    **item,
                    "matched_symbols": matches,
                })
            continue

        if exp_file and exp_file in sources_by_path:
            src_row = sources_by_path[exp_file]
            if src_row.get("deleted_at") is not None or src_row.get("status") != "ACTIVE":
                drifted.append({
                    **item,
                    "drift_reason": "source_inactive_or_deleted",
                    "source_status": src_row.get("status"),
                })
            elif exp_hash and src_row.get("content_hash") != exp_hash:
                drifted.append({
                    **item,
                    "drift_reason": "content_hash_mismatch",
                    "actual_hash": src_row.get("content_hash"),
                })
            else:
                already_implemented.append({
                    **item,
                    "matched_source": src_row,
                })
            continue

        new_items.append(item)

    return {
        "project_scope": project_scope,
        "already_implemented": already_implemented,
        "drifted": drifted,
        "new_items": new_items,
        "stale_vfs_warning": stale_vfs_warning,
        "total_plan_items": len(normalized),
        "vfs_symbol_count": len(vfs_rows),
        "source_count": len(source_rows),
    }
