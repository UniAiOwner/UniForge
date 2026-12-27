"""
UniMemory Unified Hybrid Retriever
==================================
Combines BM25 FTS5 lexical ranking, bitemporal knowledge graph traversal,
HippoRAG 2 Personalized PageRank, working context paging, per-tier score
normalization, cross-tier deduplication, and explainable candidate ranking.
"""

from __future__ import annotations

import json
import sqlite3
import time
import unicodedata
from pathlib import Path
from typing import Any

from unimemory.codebase_vfs import CodebaseVFSManager
from unimemory.config import BM25_THRESHOLD
from unimemory.db import get_db_connection
from unimemory.episodic import EpisodicMemoryManager
from unimemory.exceptions import RetrievalError
from unimemory.models import (
    EpisodicEntry,
    MemoryRecallResult,
    ProceduralInvariant,
    ProjectKnowledgeItem,
    RankedRecallCandidate,
    SemanticFact,
    SymbolItem,
    WorkingMemoryItem,
)
from unimemory.semantic import SemanticGraphManager
from unimemory.working import WorkingMemoryManager


class UnifiedRetriever:

    def __init__(
        self,
        db_conn: sqlite3.Connection | None = None,
        *,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ):
        self._conn = db_conn or get_db_connection()
        self.working_mgr = WorkingMemoryManager(self._conn)
        self.episodic_mgr = EpisodicMemoryManager(self._conn)
        self.semantic_mgr = SemanticGraphManager(
            self._conn,
            project_scope=project_scope,
            expected_database_path=expected_database_path,
        )
        self.vfs_mgr = CodebaseVFSManager(self._conn)

    @staticmethod
    def analyze_query(query: str, max_tokens: int = 16) -> list[str]:
        """Extract Unicode-aware lexical/entity tokens for FTS5 and graph seed lookup."""
        if max_tokens <= 0:
            return []

        normalized_query = unicodedata.normalize("NFKC", query)
        tokens: list[str] = []
        current: list[str] = []

        for char in normalized_query:
            category = unicodedata.category(char)
            is_base = category[0] in {"L", "N"} or char == "_"
            is_mark = category[0] == "M" and bool(current)
            if is_base or is_mark:
                current.append(char)
            elif current:
                tokens.append("".join(current))
                current = []
        if current:
            tokens.append("".join(current))

        seen: set[str] = set()
        ordered: list[str] = []
        for token in tokens:
            if len(token) < 2:
                continue
            dedupe_key = token.casefold()
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            ordered.append(token)
            if len(ordered) >= max_tokens:
                break
        return ordered

    @staticmethod
    def _normalize_bm25_scores(scored_ids: list[tuple[str, float]]) -> dict[str, float]:
        """
        SQLite bm25() is more negative for better matches.
        Maps raw bm25 scores deterministically into [0.0, 1.0] (1.0 = best match).
        """
        if not scored_ids:
            return {}
        raw_vals = [-float(s) for _, s in scored_ids]
        lo, hi = min(raw_vals), max(raw_vals)
        if hi == lo:
            return {doc_id: 1.0 for doc_id, _ in scored_ids}
        return {
            doc_id: round(((-float(score)) - lo) / (hi - lo), 4)
            for doc_id, score in scored_ids
        }

    def recall(
        self,
        query: str,
        project_scope: str | None = None,
        top_k: int = 5,
        *,
        raise_on_error: bool = False,
        bm25_threshold: float | None = BM25_THRESHOLD,
    ) -> MemoryRecallResult:
        """
        Executes deterministic multi-tier hybrid recall with normalized scoring,
        cross-tier deduplication, and explainable candidate provenance.
        """
        start_t = time.perf_counter()
        warnings: list[str] = []
        ranked_candidates: list[RankedRecallCandidate] = []
        seen_candidates: set[tuple[str, str]] = set()

        def _register_candidate(
            doc_id: str,
            tier: str,
            raw_score: float,
            norm_score: float,
            reason: str,
            summary: str,
        ) -> None:
            key = (tier, doc_id)
            if key in seen_candidates:
                return
            seen_candidates.add(key)
            ranked_candidates.append(
                RankedRecallCandidate(
                    doc_id=doc_id,
                    tier=tier,
                    score=norm_score,
                    raw_score=raw_score,
                    normalized_score=norm_score,
                    source_reason=reason,
                    summary=summary[:160],
                )
            )

        # 1. Tier 1: Working Context
        active_working = self.working_mgr.list_active(project_scope=project_scope, limit=10)
        matched_working: list[WorkingMemoryItem] = []
        q_lower = query.lower()
        q_words = [w for w in q_lower.split() if len(w) > 2]
        for w in active_working:
            if w.key.lower() in q_lower or any(word in w.value_json.lower() for word in q_words):
                matched_working.append(w)
                score = round(min(1.0, 0.7 + 0.1 * float(w.priority)), 4)
                _register_candidate(
                    w.key,
                    "working",
                    float(w.priority),
                    score,
                    "working_context_match",
                    f"{w.key}: {w.value_json}",
                )

        # 2. FTS5 BM25 Search across all indexed tiers
        cur = self._conn.cursor()
        clean_tokens = self.analyze_query(query)
        fts_hits: dict[str, list[tuple[str, float]]] = {
            "episodic": [],
            "semantic": [],
            "symbol": [],
            "procedural": [],
            "project_knowledge": [],
        }

        if clean_tokens:
            fts_expr = " OR ".join(f'"{t}"*' for t in clean_tokens)
            sql = """
                SELECT doc_id, tier_name, bm25(memory_fts) as rank
                FROM memory_fts
                WHERE memory_fts MATCH ?
            """
            params: list[Any] = [fts_expr]
            if project_scope and project_scope != "GLOBAL":
                sql += " AND (project = ? OR project = 'GLOBAL')"
                params.append(project_scope)
            sql += " ORDER BY rank ASC, doc_id ASC LIMIT 40;"

            try:
                cur.execute(sql, params)
                for row in cur.fetchall():
                    tier = row["tier_name"]
                    rank_val = float(row["rank"])
                    if tier in fts_hits and (bm25_threshold is None or rank_val <= abs(bm25_threshold)):
                        fts_hits[tier].append((str(row["doc_id"]), rank_val))
            except sqlite3.Error as exc:
                msg = f"FTS5 query failed: {exc}"
                if raise_on_error:
                    raise RetrievalError(msg) from exc
                warnings.append(msg)

        # 3. Tier 2: Episodic Entries
        matched_episodes: list[EpisodicEntry] = []
        ep_norm = self._normalize_bm25_scores(fts_hits["episodic"][:top_k])
        if ep_norm:
            ep_ids = list(ep_norm.keys())
            placeholders = ",".join("?" for _ in ep_ids)
            rows = cur.execute(
                f"""
                SELECT episode_id, project, goal, steps_json, errors_json, root_cause_lesson, status, created_at
                FROM episodic_ledger
                WHERE episode_id IN ({placeholders})
                ORDER BY created_at DESC, episode_id ASC;
                """,
                ep_ids,
            ).fetchall()
            for r in rows:
                ep = EpisodicEntry(
                    episode_id=r["episode_id"],
                    project=r["project"],
                    goal=r["goal"],
                    steps_taken=json.loads(r["steps_json"]),
                    errors_encountered=json.loads(r["errors_json"]),
                    root_cause_lesson=r["root_cause_lesson"],
                    status=r["status"],
                    created_at=str(r["created_at"]),
                )
                matched_episodes.append(ep)
                _register_candidate(
                    ep.episode_id,
                    "episodic",
                    next((s for did, s in fts_hits["episodic"] if did == ep.episode_id), 0.0),
                    ep_norm.get(ep.episode_id, 0.5),
                    "fts5_bm25_episodic",
                    f"[{ep.status}] {ep.goal}: {ep.root_cause_lesson}",
                )

        # 4. Tier 3: Semantic Facts + HippoRAG PPR
        matched_facts: list[SemanticFact] = []
        seen_fact_ids: set[str] = set()
        sem_norm = self._normalize_bm25_scores(fts_hits["semantic"][:top_k])
        if sem_norm:
            sem_ids = list(sem_norm.keys())
            placeholders = ",".join("?" for _ in sem_ids)
            rows = cur.execute(
                f"""
                SELECT fact_id, subject, predicate, object, confidence,
                       valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
                FROM semantic_triplets
                WHERE fact_id IN ({placeholders}) AND is_current = 1
                ORDER BY confidence DESC, fact_id ASC;
                """,
                sem_ids,
            ).fetchall()
            for r in rows:
                fact = self.semantic_mgr._row_to_fact(r)
                if fact.fact_id not in seen_fact_ids:
                    seen_fact_ids.add(fact.fact_id)
                    matched_facts.append(fact)
                    _register_candidate(
                        fact.fact_id,
                        "semantic",
                        next((s for did, s in fts_hits["semantic"] if did == fact.fact_id), 0.0),
                        sem_norm.get(fact.fact_id, 0.5),
                        "fts5_bm25_semantic",
                        f"{fact.subject} {fact.predicate} {fact.object}",
                    )

        if clean_tokens:
            associative_nodes = self.semantic_mgr.compute_hipporag_pagerank(
                start_entities=clean_tokens,
                top_k=3,
            )
            for assoc_entity, ppr_score in associative_nodes:
                extra_facts = self.semantic_mgr.query_facts(assoc_entity, is_current_only=True, limit=2)
                for ef in extra_facts:
                    if ef.fact_id not in seen_fact_ids:
                        seen_fact_ids.add(ef.fact_id)
                        matched_facts.append(ef)
                        _register_candidate(
                            ef.fact_id,
                            "semantic",
                            float(ppr_score),
                            round(min(1.0, float(ppr_score)), 4),
                            f"hipporag_ppr:{assoc_entity}",
                            f"{ef.subject} {ef.predicate} {ef.object}",
                        )

        # 5. Tier 4: Codebase Symbols
        matched_symbols: list[SymbolItem] = []
        sym_norm = self._normalize_bm25_scores(fts_hits["symbol"][:top_k])
        if fts_hits["symbol"]:
            matched_symbols = self.vfs_mgr.get_symbols_by_doc_ids(
                [did for did, _ in fts_hits["symbol"]], project=project_scope, limit=top_k
            )
            for sym in matched_symbols:
                did = f"sym_{sym.project}_{sym.file_path}_{sym.symbol_name}_{sym.line_number}"
                _register_candidate(
                    did,
                    "symbol",
                    next((s for d, s in fts_hits["symbol"] if d == did), 0.0),
                    sym_norm.get(did, 0.6),
                    "fts5_bm25_symbol",
                    f"{sym.symbol_type} {sym.symbol_name} in {sym.file_path}:{sym.line_number}",
                )
        if not matched_symbols and clean_tokens:
            matched_symbols = self.vfs_mgr.search_symbols(query, project=project_scope, limit=top_k)
            for sym in matched_symbols:
                did = f"sym_{sym.project}_{sym.file_path}_{sym.symbol_name}_{sym.line_number}"
                _register_candidate(
                    did,
                    "symbol",
                    1.0,
                    0.5,
                    "vfs_symbol_search_fallback",
                    f"{sym.symbol_type} {sym.symbol_name} in {sym.file_path}:{sym.line_number}",
                )

        # 6. Tier 5: Approved Active Procedural Invariants (UM-H05)
        matched_procedural: list[ProceduralInvariant] = []
        proc_norm = self._normalize_bm25_scores(fts_hits["procedural"][:top_k])
        if proc_norm:
            p_ids = list(proc_norm.keys())
            placeholders = ",".join("?" for _ in p_ids)
            p_rows = cur.execute(
                f"""
                SELECT * FROM procedural_invariants
                WHERE rule_id IN ({placeholders}) AND status = 'ACTIVE'
                ORDER BY updated_at DESC, rule_id ASC;
                """,
                p_ids,
            ).fetchall()
            for r in p_rows:
                pinv = ProceduralInvariant(
                    rule_id=r["rule_id"],
                    project_scope=r["project_scope"],
                    category=r["category"],
                    title=r["title"],
                    rule_text=r["rule_text"],
                    authority=r["authority"],
                    provenance=r["provenance"],
                    impact_level=r["impact_level"],
                    status=r["status"],
                    approved_by=r["approved_by"],
                    created_at=str(r["created_at"]),
                    updated_at=str(r["updated_at"]),
                )
                matched_procedural.append(pinv)
                _register_candidate(
                    pinv.rule_id,
                    "procedural",
                    next((s for d, s in fts_hits["procedural"] if d == pinv.rule_id), 0.0),
                    proc_norm.get(pinv.rule_id, 0.7),
                    "fts5_bm25_procedural_active",
                    f"[{pinv.impact_level}] {pinv.title}: {pinv.rule_text}",
                )

        # 7. Tier 6: UM-PIE Project Knowledge
        matched_project_knowledge: list[ProjectKnowledgeItem] = []
        pk_norm = self._normalize_bm25_scores(fts_hits["project_knowledge"][:top_k])
        if pk_norm:
            pk_ids = list(pk_norm.keys())
            placeholders = ",".join("?" for _ in pk_ids)
            pk_rows = cur.execute(
                f"""
                SELECT * FROM project_knowledge
                WHERE knowledge_id IN ({placeholders}) AND is_current = 1
                ORDER BY revision DESC, knowledge_id ASC;
                """,
                pk_ids,
            ).fetchall()
            for r in pk_rows:
                pk_item = ProjectKnowledgeItem(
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
                matched_project_knowledge.append(pk_item)
                _register_candidate(
                    pk_item.knowledge_id,
                    "project_knowledge",
                    next((s for d, s in fts_hits["project_knowledge"] if d == pk_item.knowledge_id), 0.0),
                    pk_norm.get(pk_item.knowledge_id, 0.75),
                    f"um_pie:{pk_item.source_id}",
                    f"[{pk_item.entity_type}] {pk_item.canonical_name} (Plan={pk_item.plan_status}, Impl={pk_item.implementation_status}, Ver={pk_item.verification_status})",
                )

        # Deterministic ranking & tie-breaking across all tiers
        ranked_candidates.sort(key=lambda c: (-c.normalized_score, c.tier, c.doc_id))
        latency = (time.perf_counter() - start_t) * 1000.0

        return MemoryRecallResult(
            query=query,
            working_context=matched_working[:top_k],
            episodic_lessons=matched_episodes[:top_k],
            semantic_facts=matched_facts[:top_k],
            codebase_symbols=matched_symbols[:top_k],
            procedural_invariants=matched_procedural[:top_k],
            project_knowledge=matched_project_knowledge[:top_k],
            ranked_candidates=ranked_candidates[: top_k * 2],
            retrieval_warnings=warnings,
            retrieval_latency_ms=round(latency, 2),
        )

    def recall_progressive_candidates(
        self,
        query: str,
        *,
        project_scope: str | None = None,
        top_k: int = 5,
    ) -> list[Any]:
        """Execute hybrid recall and return Stage 3 ContextCandidate items with provenance."""
        from unimemory.context_contracts import (
            ContextCandidate,
            ContextCategory,
            ContextProvenance,
            EpistemicKind,
            LoadingStage,
        )

        res = self.recall(
            query=query,
            project_scope=project_scope,
            top_k=top_k,
            raise_on_error=True,
        )
        tier_epistemic = {
            "semantic": EpistemicKind.FACT,
            "procedural": EpistemicKind.CONFIRMED_DECISION,
            "episodic": EpistemicKind.OBSERVATION,
            "working": EpistemicKind.OBSERVATION,
            "vfs": EpistemicKind.FACT,
        }
        candidates: list[ContextCandidate] = []
        for idx, cand in enumerate(res.ranked_candidates):
            candidates.append(
                ContextCandidate(
                    item_id=f"mem:{cand.tier}:{cand.doc_id}",
                    category=ContextCategory.RETRIEVED_EVIDENCE,
                    stage=LoadingStage.STAGE_3_RETRIEVED_EVIDENCE,
                    content=cand.summary,
                    priority=max(10, 80 - idx * 5),
                    relevance_score=max(0.01, float(cand.normalized_score)),
                    project_scope=project_scope,
                    provenance=ContextProvenance(
                        source_type=f"unimemory_{cand.tier}",
                        source_id=cand.doc_id,
                        source_ref=f"unimemory://{cand.tier}/{cand.doc_id}",
                        retrieval_method="UnifiedRetriever.recall",
                        selection_reason=cand.source_reason,
                        epistemic_kind=tier_epistemic.get(cand.tier, EpistemicKind.OBSERVATION),
                    ),
                )
            )
        return candidates

    def retrieve_structural_context(
        self,
        query: str,
        *,
        twin: Any = None,
        repo_root: Path | str | None = None,
        top_k: int = 10,
        rrf_k: int = 60,
    ) -> list[dict[str, Any]]:
        """Fuse lexical BM25/token ranking with weighted hub-pruned Twin PPR via RRF (k=60)."""
        from unimemory.digital_twin.projection_adapter import (
            TwinToGraphProjectionAdapter,
            score_structural_ppr,
        )
        from unimemory.digital_twin.scanner import DigitalTwinScanner

        active_twin = twin
        if active_twin is None and repo_root is not None:
            active_twin = DigitalTwinScanner(repo_root).scan()
        if active_twin is None or not getattr(active_twin, "entities", None):
            return []

        q_tokens = {
            tok
            for tok in "".join(ch if ch.isalnum() else " " for ch in query.lower()).split()
            if len(tok) >= 2
        }
        if not q_tokens:
            return []

        lexical_scored: list[tuple[str, float]] = []
        for eid, ent in active_twin.entities.items():
            if ent.deleted:
                continue
            doc_tokens = {
                tok
                for tok in "".join(
                    ch if ch.isalnum() else " "
                    for ch in f"{eid} {ent.name} {ent.path or ''}".lower()
                ).split()
                if len(tok) >= 2
            }
            overlap = len(q_tokens & doc_tokens)
            if overlap > 0:
                lexical_scored.append((eid, overlap / (len(doc_tokens) ** 0.5 or 1.0)))
        lexical_scored.sort(key=lambda item: (-item[1], item[0]))
        lexical_ids = [eid for eid, _ in lexical_scored[: max(top_k * 2, 10)]]
        if not lexical_ids:
            return []

        proj = TwinToGraphProjectionAdapter.to_projection(active_twin)
        ppr_scored = score_structural_ppr(proj, lexical_ids[:3], top_k=max(top_k * 2, 10))
        ppr_ids = [eid for eid, _ in ppr_scored]

        rrf_scores: dict[str, float] = {}
        for rank, eid in enumerate(lexical_ids, start=1):
            rrf_scores[eid] = rrf_scores.get(eid, 0.0) + 1.0 / (rrf_k + rank)
        for rank, eid in enumerate(ppr_ids, start=1):
            rrf_scores[eid] = rrf_scores.get(eid, 0.0) + 1.0 / (rrf_k + rank)

        fused = sorted(rrf_scores.items(), key=lambda item: (-item[1], item[0]))[:top_k]
        out: list[dict[str, Any]] = []
        for eid, score in fused:
            ent = active_twin.entities.get(eid)
            if ent is None:
                continue
            out.append(
                {
                    "entity_id": eid,
                    "entity_type": ent.entity_type.value,
                    "name": ent.name,
                    "path": ent.path,
                    "rrf_score": round(score, 8),
                    "salience": ent.salience,
                    "is_hub": ent.is_hub,
                }
            )
        return out
