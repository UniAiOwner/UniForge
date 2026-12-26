"""
UPIS Phase 4: 7-Layer Deterministic Hybrid Project Context Assembler (`UM-PIE`).

Layers:
  L1: Exact identifier lookup (`knowledge_id`, `canonical_name`, `requirement_id`)
  L2: Project-scoped FTS5 lexical retrieval (strict `project = ?`; NO GLOBAL leak)
  L3: Project-scoped entity & alias resolution (`EntityResolver`)
  L4: Bounded graph traversal (`semantic_triplets` filtered by project provenance/entities)
  L5: Bitemporal historical & decision-evolution retrieval (`project_knowledge`, `project_source_versions`, `knowledge_proposals`, `approval_records`)
  L6: Truth & conflict awareness (`plan_status`, `implementation_status`, `verification_status`, open conflicts, unresolved items)
  L7: Upstream & downstream dependency paths (`DependencyPath` BFS)

Scoring is deterministic, versioned (`upis-det-rank-v1.0`), and explicitly separated from truth status.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
import time
from typing import Any

from unimemory.models import ProjectContext, ProjectContextItem
from unimemory.project_intelligence.context_graph import (
    DEPENDENCY_PREDICATES as _DEPENDENCY_PREDICATES,
    project_scoped_triplets,
    traverse_project_graph,
)
from unimemory.project_intelligence.context_history import (
    explain_decision_history_timeline,
    gather_historical_context,
)
from unimemory.project_intelligence.resolution import EntityResolver

logger = logging.getLogger(__name__)

SCORING_VERSION = "upis-det-rank-v1.0"

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "change", "changes",
    "did", "do", "does", "for", "from", "how", "i", "if", "in", "into", "is",
    "it", "kya", "me", "mein", "of", "on", "or", "par", "should", "the", "to",
    "what", "when", "where", "which", "who", "why", "will", "with", "would",
})

_AUTHORITY_WEIGHTS: dict[str, float] = {
    "MASTER_PLAN": 0.10,
    "ARCHITECTURE": 0.10,
    "ADR": 0.10,
    "PROJECT_VISION": 0.09,
    "INVARIANT_DOC": 0.09,
    "REQUIREMENT": 0.08,
    "MODULE_SPEC": 0.08,
    "INTERFACE_SPEC": 0.08,
    "TECHNICAL_SPEC": 0.06,
    "TASK_PLAN": 0.05,
    "VERIFICATION_REPORT": 0.09,
    "TEST_REPORT": 0.08,
    "AUDIT_REPORT": 0.08,
    "IMPLEMENTATION_REPORT": 0.07,
    "SOURCE_CODE": 0.07,
}


def _tokenize_query(query: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9_.-]+", query)
    seen: set[str] = set()
    cleaned: list[str] = []
    for tok in tokens:
        t = tok.strip(".,:;!?()[]{}\"'`")
        if len(t) < 2 or t.lower() in _STOPWORDS:
            continue
        low = t.lower()
        if low not in seen:
            seen.add(low)
            cleaned.append(t)
    return cleaned


def _fts_or_query(tokens: list[str]) -> str:
    escaped = ['"' + t.replace('"', '""') + '"' for t in tokens if t]
    return " OR ".join(escaped)


class ProjectContextAssembler:
    """7-layer deterministic assembler producing structured, explainable ProjectContext."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.resolver = EntityResolver(conn)

    def _source_lookup(self, project_scope: str) -> dict[str, sqlite3.Row]:
        rows = self.conn.execute(
            "SELECT * FROM project_sources WHERE project_scope = ?",
            (project_scope,),
        ).fetchall()
        return {str(r["source_id"]): r for r in rows}

    def _project_scoped_triplets(self, project_scope: str, known_entity_names: set[str]) -> list[dict[str, Any]]:
        return project_scoped_triplets(self.conn, project_scope, known_entity_names)

    def recall_project_context(
        self,
        *,
        project_scope: str,
        query: str,
        top_k: int = 10,
        as_of_valid_at: str | None = None,
        as_of_tx_at: str | None = None,
        max_graph_hops: int = 3,
        max_graph_edges: int = 200,
    ) -> ProjectContext:
        t0 = time.perf_counter()
        tokens = _tokenize_query(query)
        sources_by_id = self._source_lookup(project_scope)
        warnings: list[str] = []

        if as_of_valid_at or as_of_tx_at:
            clauses = ["project_scope = ?"]
            params: list[Any] = [project_scope]
            if as_of_valid_at:
                clauses.extend(["valid_from <= ?", "(valid_to IS NULL OR valid_to > ?)"])
                params.extend([as_of_valid_at, as_of_valid_at])
            if as_of_tx_at:
                clauses.extend(["tx_from <= ?", "(tx_to IS NULL OR tx_to > ?)"])
                params.extend([as_of_tx_at, as_of_tx_at])
            all_scope_rows = self.conn.execute(
                f"SELECT * FROM project_knowledge WHERE {' AND '.join(clauses)} ORDER BY revision DESC",
                tuple(params),
            ).fetchall()
        else:
            all_scope_rows = self.conn.execute(
                "SELECT * FROM project_knowledge WHERE project_scope = ? AND is_current = 1 ORDER BY revision DESC",
                (project_scope,),
            ).fetchall()

        rows_by_id: dict[str, sqlite3.Row] = {str(r["knowledge_id"]): r for r in all_scope_rows}
        rows_by_lower_name: dict[str, list[sqlite3.Row]] = {}
        for r in all_scope_rows:
            rows_by_lower_name.setdefault(str(r["canonical_name"]).lower(), []).append(r)

        scores: dict[str, float] = {}
        reasons: dict[str, list[str]] = {}

        def _add_match(kid: str, delta: float, reason: str) -> None:
            if kid not in rows_by_id:
                return
            scores[kid] = scores.get(kid, 0.0) + delta
            rs = reasons.setdefault(kid, [])
            if reason not in rs:
                rs.append(reason)

        q_lower = query.strip().lower()
        for kid, r in rows_by_id.items():
            cname_low = str(r["canonical_name"]).lower()
            meta = json.loads(r["metadata_json"] or "{}")
            req_id = str(meta.get("requirement_id", "")).lower()
            if kid.lower() == q_lower or cname_low == q_lower or (req_id and req_id == q_lower):
                _add_match(kid, 0.50, "L1_EXACT_QUERY_MATCH")
                continue
            for tok in tokens:
                tl = tok.lower()
                if kid.lower() == tl or cname_low == tl or (req_id and req_id == tl):
                    _add_match(kid, 0.50, f"L1_EXACT_TOKEN:{tok}")

        fts_query = _fts_or_query(tokens)
        if fts_query and not (as_of_valid_at or as_of_tx_at):
            try:
                fts_rows = self.conn.execute(
                    """
                    SELECT doc_id, bm25(memory_fts) AS rank_score FROM memory_fts
                    WHERE memory_fts MATCH ? AND tier_name = 'project_knowledge' AND project = ?
                    ORDER BY rank_score ASC LIMIT ?
                    """,
                    (fts_query, project_scope, top_k * 3),
                ).fetchall()
                if fts_rows:
                    raw_ranks = [float(fr["rank_score"]) for fr in fts_rows]
                    min_r, max_r = min(raw_ranks), max(raw_ranks)
                    span = abs(max_r - min_r) if max_r != min_r else 1.0
                    for fr in fts_rows:
                        kid = str(fr["doc_id"])
                        norm_bm25 = 1.0 if len(fts_rows) == 1 else (max_r - float(fr["rank_score"])) / span
                        _add_match(kid, round(0.40 * max(0.1, norm_bm25), 4), f"L2_FTS5_LEXICAL:{norm_bm25:.2f}")
            except sqlite3.OperationalError as exc:
                logger.debug("Skipping FTS5 lexical retrieval (table/query unavailable): %s", exc)
        elif fts_query and (as_of_valid_at or as_of_tx_at):
            for kid, r in rows_by_id.items():
                hay = f"{r['canonical_name']} {r['description']} {r['source_section']}".lower()
                hits = sum(1 for t in tokens if t.lower() in hay)
                if hits:
                    _add_match(kid, round(0.40 * (hits / max(len(tokens), 1)), 4), f"L5_BITEMPORAL_LEXICAL:{hits}")

        for tok in tokens:
            res = self.resolver.resolve_entity_name(project_scope, tok)
            if res["resolved"]:
                _add_match(str(res["resolved"]["knowledge_id"]), 0.35, f"L3_ENTITY_{res['match_type']}:{tok}")

        seed_names: set[str] = {
            str(rows_by_id[kid]["canonical_name"])
            for kid in scores
            if kid in rows_by_id
        }
        all_known_names = {str(r["canonical_name"]) for r in all_scope_rows}

        scoped_triplets = self._project_scoped_triplets(project_scope, all_known_names)
        traversed_triplets, dep_paths = traverse_project_graph(
            scoped_triplets,
            seed_names,
            all_known_names,
            rows_by_lower_name,
            _add_match,
            max_graph_hops=max_graph_hops,
            max_graph_edges=max_graph_edges,
        )

        context_items: list[ProjectContextItem] = []
        relevant_claims: list[dict[str, Any]] = []
        doc_ids_used: set[str] = set()
        provenance_list: list[dict[str, Any]] = []
        unresolved_items: list[dict[str, Any]] = []
        impl_counts: dict[str, int] = {}
        ver_counts: dict[str, int] = {}

        for kid, base_score in scores.items():
            r = rows_by_id[kid]
            sid = str(r["source_id"])
            src_row = sources_by_id.get(sid)
            src_type = str(src_row["source_type"]) if src_row else "UNKNOWN"
            src_path = str(src_row["relative_path"]) if src_row else sid
            meta = json.loads(r["metadata_json"] or "{}")

            final_score = base_score + _AUTHORITY_WEIGHTS.get(src_type, 0.03)
            if r["verification_status"] == "VERIFIED":
                final_score += 0.10
            if r["implementation_status"] == "IMPLEMENTED":
                final_score += 0.05
            if r["is_current"]:
                final_score += 0.10
            if r["plan_status"] in ("DRAFT", "PROPOSED"):
                final_score -= 0.03
            final_score = round(max(0.0, final_score), 4)

            certainty = str(meta.get("certainty", "EXPLICIT"))
            if r["plan_status"] == "SUPERSEDED":
                certainty = "SUPERSEDED"

            context_items.append(
                ProjectContextItem(
                    knowledge_id=kid,
                    project_scope=project_scope,
                    entity_type=str(r["entity_type"]),
                    canonical_name=str(r["canonical_name"]),
                    description=str(r["description"]),
                    source_id=sid,
                    source_path=src_path,
                    source_section=str(r["source_section"]),
                    line_start=meta.get("line_start"),
                    line_end=meta.get("line_end"),
                    plan_status=str(r["plan_status"]),
                    implementation_status=str(r["implementation_status"]),
                    verification_status=str(r["verification_status"]),
                    deployment_status=str(r["deployment_status"]),
                    certainty=certainty,
                    revision=int(r["revision"]),
                    superseded_by=r["superseded_by"],
                    is_current=bool(r["is_current"]),
                    valid_from=str(r["valid_from"]),
                    valid_to=r["valid_to"],
                    tx_from=str(r["tx_from"]),
                    tx_to=r["tx_to"],
                    retrieval_score=final_score,
                    match_reasons=reasons.get(kid, []),
                )
            )

        context_items.sort(key=lambda x: (-x.retrieval_score, x.knowledge_id))
        context_items = context_items[:top_k]

        matched_names_lower = {i.canonical_name.lower() for i in context_items}
        matched_kids = {i.knowledge_id for i in context_items}

        for item in context_items:
            doc_ids_used.add(item.source_id)
            impl_counts[item.implementation_status] = impl_counts.get(item.implementation_status, 0) + 1
            ver_counts[item.verification_status] = ver_counts.get(item.verification_status, 0) + 1
            relevant_claims.append({
                "knowledge_id": item.knowledge_id,
                "canonical_name": item.canonical_name,
                "entity_type": item.entity_type,
                "claim": item.description,
                "truth": {
                    "plan_status": item.plan_status,
                    "implementation_status": item.implementation_status,
                    "verification_status": item.verification_status,
                    "certainty": item.certainty,
                },
                "retrieval_score": item.retrieval_score,
                "source_id": item.source_id,
                "source_path": item.source_path,
                "source_section": item.source_section,
                "line_start": item.line_start,
            })
            provenance_list.append({
                "knowledge_id": item.knowledge_id,
                "canonical_name": item.canonical_name,
                "source_id": item.source_id,
                "source_path": item.source_path,
                "source_section": item.source_section,
                "line_start": item.line_start,
                "line_end": item.line_end,
            })
            if item.certainty == "UNRESOLVED":
                unresolved_items.append({
                    "kind": "AMBIGUOUS_KNOWLEDGE",
                    "knowledge_id": item.knowledge_id,
                    "canonical_name": item.canonical_name,
                    "reason": "Certainty is UNRESOLVED / ambiguous specification",
                })
            if item.verification_status != "VERIFIED":
                warnings.append(
                    f"TRUTH_NOTICE: '{item.canonical_name}' has plan_status={item.plan_status}, "
                    f"implementation_status={item.implementation_status}, verification_status={item.verification_status}"
                )

        relevant_documents: list[dict[str, Any]] = []
        for sid in sorted(doc_ids_used):
            sr = sources_by_id.get(sid)
            if not sr:
                continue
            ver_cnt = self.conn.execute(
                "SELECT count(*) FROM project_source_versions WHERE source_id = ?",
                (sid,),
            ).fetchone()[0]
            relevant_documents.append({
                "source_id": sid,
                "relative_path": sr["relative_path"],
                "source_type": sr["source_type"],
                "source_version": sr["source_version"],
                "content_hash": sr["content_hash"],
                "authority_level": sr["authority_level"],
                "version_count": int(ver_cnt),
            })

        historical_context = self._gather_historical_context(project_scope, matched_names_lower)

        conflict_rows = self.conn.execute(
            """
            SELECT * FROM project_conflicts
            WHERE project_scope = ? AND status = 'OPEN'
            ORDER BY created_at DESC
            """,
            (project_scope,),
        ).fetchall()
        relevant_conflicts: list[dict[str, Any]] = []
        for cr in conflict_rows:
            if (
                not matched_names_lower
                or str(cr["entity_name"]).lower() in matched_names_lower
                or str(cr["existing_knowledge_id"]) in matched_kids
                or str(cr["incoming_knowledge_id"]) in matched_kids
            ):
                relevant_conflicts.append(dict(cr))
                warnings.append(
                    f"OPEN_CONFLICT ({cr['conflict_type']}): {cr['entity_name']} — {cr['details']}"
                )

        cand_rows = self.conn.execute(
            """
            SELECT * FROM entity_resolution_candidates
            WHERE project_scope = ? AND status = 'PENDING'
            ORDER BY similarity_score DESC
            """,
            (project_scope,),
        ).fetchall()
        for c in cand_rows:
            if (
                str(c["target_canonical_name"]).lower() in matched_names_lower
                or any(t.lower() == str(c["source_name"]).lower() for t in tokens)
            ):
                unresolved_items.append({
                    "kind": "PENDING_ENTITY_CANDIDATE",
                    "candidate_id": c["candidate_id"],
                    "source_name": c["source_name"],
                    "target_canonical_name": c["target_canonical_name"],
                    "similarity_score": float(c["similarity_score"]),
                })

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return ProjectContext(
            project_id=project_scope,
            query=query,
            scoring_version=SCORING_VERSION,
            as_of_valid_at=as_of_valid_at,
            as_of_tx_at=as_of_tx_at,
            selected_entities=context_items,
            relevant_claims=relevant_claims,
            relevant_documents=relevant_documents,
            module_relationships=traversed_triplets,
            dependency_paths=dep_paths,
            historical_context=historical_context,
            implementation_state=impl_counts,
            verification_state=ver_counts,
            conflicts=relevant_conflicts,
            unresolved_items=unresolved_items,
            provenance=provenance_list,
            retrieval_warnings=warnings,
            retrieval_latency_ms=latency_ms,
        )

    def _gather_historical_context(
        self,
        project_scope: str,
        entity_names_lower: set[str],
    ) -> list[dict[str, Any]]:
        return gather_historical_context(self.conn, project_scope, entity_names_lower)

    def explain_decision_history(self, project_scope: str, entity_name: str) -> dict[str, Any]:
        return explain_decision_history_timeline(self.conn, self.resolver, project_scope, entity_name)


__all__ = ["ProjectContextAssembler", "SCORING_VERSION", "_DEPENDENCY_PREDICATES"]
