"""
UniMemory Tier 3: Bi-Temporal Semantic Knowledge Graph
======================================================
Implements valid-time + transaction-time (bitemporal) edge evolution,
exact + alias entity resolution, bounded SQLite k-hop neighborhood retrieval,
cached deterministic Personalized PageRank (HippoRAG 2), FTS5 retirement sync,
and atomic historical JSONL synchronization.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from collections import OrderedDict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.db import (
    db_transaction,
    delete_fts_entry,
    get_db_connection,
    upsert_fts_entry,
)
from unimemory.models import SemanticFact
from unimemory.semantic_neighborhood import (
    NeighborhoodQueryResult,
    compute_hipporag_pagerank_scores,
    query_local_neighborhood,
    query_typed_local_neighborhood,
)
from unimemory.semantic_sync import export_semantic_jsonl, import_semantic_jsonl


class SemanticGraphManager:

    def __init__(
        self,
        db_conn: sqlite3.Connection | None = None,
        cache_capacity: int = 128,
        *,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ):
        self._conn = db_conn
        self._cache_capacity = cache_capacity
        self.project_scope = project_scope
        self._expected_database_path = (
            Path(expected_database_path).resolve() if expected_database_path is not None else None
        )
        self._neighborhood_cache: OrderedDict[
            tuple[str, int, int, tuple[str, ...], int, int],
            tuple[tuple[str, str, float], ...],
        ] = OrderedDict()

    def _get_conn(self) -> sqlite3.Connection:
        conn = self._conn if self._conn is not None else get_db_connection()
        if self._expected_database_path is not None:
            row = conn.execute("PRAGMA database_list").fetchone()
            actual_path = str(row[2]) if row and row[2] else ""
            if not actual_path or Path(actual_path).resolve() != self._expected_database_path:
                raise PermissionError(
                    f"SemanticGraphManager scope '{self.project_scope}' is bound to a different database"
                )
        return conn

    def invalidate_cache(self) -> None:
        self._neighborhood_cache.clear()

    def register_alias(self, alias: str, canonical_entity: str) -> None:
        """Registers a canonical alias mapping for exact entity resolution."""
        conn = self._get_conn()
        with db_transaction(conn):
            conn.execute(
                """
                INSERT OR REPLACE INTO entity_aliases (alias, canonical_entity)
                VALUES (?, ?)
                """,
                (alias.strip().lower(), canonical_entity.strip()),
            )
        self.invalidate_cache()

    def resolve_entities(
        self,
        seeds: list[str],
        *,
        valid_at: str | None = None,
        tx_at: str | None = None,
    ) -> list[str]:
        """Resolve exact/alias entities using current or requested temporal state.

        Without temporal arguments, only current facts are considered. When a
        time axis is supplied, the matching interval is used instead, allowing
        historical graph queries to resolve entities that are no longer current.
        """
        cleaned = [seed.strip() for seed in seeds if seed and seed.strip()]
        if not cleaned:
            return []

        time_clauses: list[str] = []
        time_params: list[str] = []
        if valid_at is not None:
            time_clauses.append("valid_from <= ? AND (valid_to IS NULL OR valid_to > ?)")
            time_params.extend([valid_at, valid_at])
        if tx_at is not None:
            time_clauses.append(
                "COALESCE(tx_from, valid_from) <= ? AND (tx_to IS NULL OR tx_to > ?)"
            )
            time_params.extend([tx_at, tx_at])
        if not time_clauses:
            time_clauses.append("is_current = 1")
        time_filter = " AND ".join(time_clauses)

        conn = self._get_conn()
        resolved: list[str] = []
        seen: set[str] = set()

        for raw in cleaned:
            low = raw.lower()
            alias_row = conn.execute(
                "SELECT canonical_entity FROM entity_aliases WHERE LOWER(alias) = ? LIMIT 1",
                (low,),
            ).fetchone()
            target = alias_row["canonical_entity"] if alias_row else raw

            exact_rows = conn.execute(
                f"""
                SELECT DISTINCT subject AS entity FROM semantic_triplets
                WHERE {time_filter} AND LOWER(subject) = LOWER(?)
                UNION
                SELECT DISTINCT object AS entity FROM semantic_triplets
                WHERE {time_filter} AND LOWER(object) = LOWER(?)
                """,
                [*time_params, target, *time_params, target],
            ).fetchall()
            found_exact = False
            for row in exact_rows:
                found_exact = True
                entity = str(row["entity"])
                if entity not in seen:
                    seen.add(entity)
                    resolved.append(entity)

            # Whole-token boundary fallback avoids partial matches such as
            # "Uni" matching "UniForge".
            if not found_exact and len(target) >= 3:
                token_pattern = re.compile(rf"\b{re.escape(target.lower())}\b")
                like_rows = conn.execute(
                    f"""
                    SELECT DISTINCT subject AS entity FROM semantic_triplets
                    WHERE {time_filter} AND LOWER(subject) LIKE ?
                    UNION
                    SELECT DISTINCT object AS entity FROM semantic_triplets
                    WHERE {time_filter} AND LOWER(object) LIKE ?
                    LIMIT 50
                    """,
                    [*time_params, f"%{target.lower()}%", *time_params, f"%{target.lower()}%"],
                ).fetchall()
                for row in like_rows:
                    entity = str(row["entity"])
                    if token_pattern.search(entity.lower()) and entity not in seen:
                        seen.add(entity)
                        resolved.append(entity)

        return resolved

    def set_predicate_policy(
        self,
        predicate: str,
        cardinality: str,
        description: str = "",
    ) -> None:
        """Persist whether a predicate has one or multiple current objects.

        Unknown predicates default to MULTI. FUNCTIONAL must be an explicit,
        reviewed decision because it retires older current objects.
        """
        clean_predicate = predicate.strip()
        clean_cardinality = cardinality.strip().upper()
        if not clean_predicate:
            raise ValueError("predicate must not be empty")
        if clean_cardinality not in {"FUNCTIONAL", "MULTI"}:
            raise ValueError("cardinality must be FUNCTIONAL or MULTI")

        conn = self._get_conn()
        with db_transaction(conn):
            conn.execute(
                """
                INSERT INTO semantic_predicate_policies
                    (predicate, cardinality, description, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(predicate) DO UPDATE SET
                    cardinality = excluded.cardinality,
                    description = excluded.description,
                    updated_at = excluded.updated_at
                """,
                (clean_predicate, clean_cardinality, description.strip(), datetime.now(UTC).isoformat()),
            )
        self.invalidate_cache()

    def get_predicate_policy(self, predicate: str) -> str:
        """Return FUNCTIONAL or MULTI; unknown predicates are safely MULTI."""
        row = self._get_conn().execute(
            """
            SELECT cardinality FROM semantic_predicate_policies
            WHERE predicate = ? COLLATE NOCASE
            """,
            (predicate.strip(),),
        ).fetchone()
        return str(row["cardinality"]) if row else "MULTI"

    def add_fact(
        self,
        subject: str,
        predicate: str,
        target_object: str,
        confidence: float = 1.0,
        fact_id: str | None = None,
        valid_from: str | None = None,
        tx_from: str | None = None,
        provenance: str = "system",
        authority: str = "agent",
    ) -> SemanticFact:
        """
        Adds a bitemporal semantic fact.

        Only explicitly FUNCTIONAL predicates retire a previous current object.
        Unknown predicates default to MULTI to prevent accidental relationship
        loss. Retired facts are removed from active FTS5 but remain historical.
        """
        conn = self._get_conn()
        now_str = datetime.now(UTC).isoformat()
        eff_valid_from = valid_from or now_str
        eff_tx_from = tx_from or now_str

        if not fact_id:
            raw = f"{subject}:{predicate}:{target_object}:{eff_valid_from}"
            fact_id = f"fact_{hashlib.sha256(raw.encode()).hexdigest()[:12]}"

        with db_transaction(conn):
            policy_row = conn.execute(
                """
                SELECT cardinality FROM semantic_predicate_policies
                WHERE predicate = ? COLLATE NOCASE
                """,
                (predicate.strip(),),
            ).fetchone()
            cardinality = str(policy_row["cardinality"]) if policy_row else "MULTI"
            retired_rows = []
            if cardinality == "FUNCTIONAL":
                retired_rows = conn.execute(
                    """
                    SELECT fact_id FROM semantic_triplets
                    WHERE subject = ? AND predicate = ? COLLATE NOCASE
                      AND object != ? AND is_current = 1
                    """,
                    (subject, predicate, target_object),
                ).fetchall()

            if retired_rows:
                conn.execute(
                    """
                    UPDATE semantic_triplets
                    SET is_current = 0,
                        valid_to = COALESCE(valid_to, ?),
                        tx_to = COALESCE(tx_to, ?)
                    WHERE subject = ? AND predicate = ? COLLATE NOCASE
                      AND object != ? AND is_current = 1
                    """,
                    (now_str, now_str, subject, predicate, target_object),
                )
                for rr in retired_rows:
                    delete_fts_entry(conn, doc_id=str(rr["fact_id"]), tier_name="semantic")

            conn.execute(
                """
                INSERT OR REPLACE INTO semantic_triplets (
                    fact_id, subject, predicate, object, confidence,
                    valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
                ) VALUES (?, ?, ?, ?, ?, ?, NULL, 1, ?, NULL, ?, ?)
                """,
                (
                    fact_id,
                    subject,
                    predicate,
                    target_object,
                    confidence,
                    eff_valid_from,
                    eff_tx_from,
                    provenance,
                    authority,
                ),
            )

            upsert_fts_entry(
                conn,
                doc_id=fact_id,
                tier_name="semantic",
                entity_key=subject,
                content_text=f"{subject} {predicate} {target_object}",
                project="GLOBAL",
            )

        self.invalidate_cache()
        return SemanticFact(
            fact_id=fact_id,
            subject=subject,
            predicate=predicate,
            object=target_object,
            confidence=confidence,
            valid_from=eff_valid_from,
            valid_to=None,
            is_current=True,
            tx_from=eff_tx_from,
            tx_to=None,
            provenance=provenance,
            authority=authority,
        )

    @staticmethod
    def _row_to_fact(r: sqlite3.Row) -> SemanticFact:
        keys = set(r.keys())
        return SemanticFact(
            fact_id=r["fact_id"],
            subject=r["subject"],
            predicate=r["predicate"],
            object=r["object"],
            confidence=r["confidence"],
            valid_from=str(r["valid_from"]),
            valid_to=str(r["valid_to"]) if r["valid_to"] else None,
            is_current=bool(r["is_current"]),
            tx_from=str(r["tx_from"]) if "tx_from" in keys and r["tx_from"] else None,
            tx_to=str(r["tx_to"]) if "tx_to" in keys and r["tx_to"] else None,
            provenance=str(r["provenance"]) if "provenance" in keys and r["provenance"] else "system",
            authority=str(r["authority"]) if "authority" in keys and r["authority"] else "agent",
        )

    def query_facts(
        self,
        entity: str,
        is_current_only: bool = True,
        limit: int = 10,
    ) -> list[SemanticFact]:
        """Queries facts where entity matches exact/alias or LIKE when explicitly requested."""
        conn = self._get_conn()
        resolved = self.resolve_entities([entity])
        condition = "AND is_current = 1" if is_current_only else ""

        if resolved:
            placeholders = ",".join("?" for _ in resolved)
            sql = f"""
                SELECT fact_id, subject, predicate, object, confidence,
                       valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
                FROM semantic_triplets
                WHERE (subject IN ({placeholders}) OR object IN ({placeholders})) {condition}
                ORDER BY confidence DESC, valid_from DESC, fact_id ASC
                LIMIT ?
            """
            params: list[Any] = [*resolved, *resolved, limit]
        else:
            sql = f"""
                SELECT fact_id, subject, predicate, object, confidence,
                       valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
                FROM semantic_triplets
                WHERE (subject LIKE ? OR object LIKE ?) {condition}
                ORDER BY confidence DESC, valid_from DESC, fact_id ASC
                LIMIT ?
            """
            wildcard = f"%{entity.strip()}%"
            params = [wildcard, wildcard, limit]

        rows = conn.execute(sql, params).fetchall()
        return [self._row_to_fact(r) for r in rows]

    def query_facts_at(
        self,
        entity: str,
        *,
        valid_at: str | None = None,
        tx_at: str | None = None,
        limit: int = 20,
    ) -> list[SemanticFact]:
        """Bitemporal point-in-time query across independent valid-time and transaction-time axes."""
        conn = self._get_conn()
        clauses = ["(LOWER(subject) = LOWER(?) OR LOWER(object) = LOWER(?))"]
        params: list[Any] = [entity.strip(), entity.strip()]

        if valid_at is not None:
            clauses.append("valid_from <= ? AND (valid_to IS NULL OR valid_to > ?)")
            params.extend([valid_at, valid_at])
        if tx_at is not None:
            clauses.append("COALESCE(tx_from, valid_from) <= ? AND (tx_to IS NULL OR tx_to > ?)")
            params.extend([tx_at, tx_at])

        sql = f"""
            SELECT fact_id, subject, predicate, object, confidence,
                   valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
            FROM semantic_triplets
            WHERE {' AND '.join(clauses)}
            ORDER BY valid_from DESC, fact_id ASC
            LIMIT ?
        """
        params.append(limit)
        rows = conn.execute(sql, params).fetchall()
        return [self._row_to_fact(r) for r in rows]

    def get_local_neighborhood(
        self,
        seed_entities: list[str],
        *,
        max_hops: int = 2,
        max_edges: int = 500,
    ) -> list[tuple[str, str, float]]:
        """
        Fetches a bounded k-hop SQLite neighborhood around resolved seed entities.
        Never loads the entire semantic graph into RAM.
        """
        return query_local_neighborhood(
            self._get_conn(),
            self._neighborhood_cache,
            self._cache_capacity,
            seed_entities,
            max_hops=max_hops,
            max_edges=max_edges,
        )

    def get_typed_local_neighborhood_result(
        self,
        seed_entities: list[str],
        *,
        max_hops: int = 2,
        max_edges: int = 500,
        valid_at: str | None = None,
        tx_at: str | None = None,
    ) -> NeighborhoodQueryResult:
        """Return typed facts plus explicit scope, temporal and truncation metadata."""
        if max_hops < 1:
            raise ValueError("max_hops must be at least 1")
        if max_edges < 1:
            raise ValueError("max_edges must be at least 1")

        conn = self._get_conn()
        resolved = self.resolve_entities(seed_entities, valid_at=valid_at, tx_at=tx_at)
        return query_typed_local_neighborhood(
            conn,
            resolved,
            self._row_to_fact,
            project_scope=self.project_scope,
            max_hops=max_hops,
            max_edges=max_edges,
            valid_at=valid_at,
            tx_at=tx_at,
        )

    def get_typed_local_neighborhood(
        self,
        seed_entities: list[str],
        *,
        max_hops: int = 2,
        max_edges: int = 500,
        valid_at: str | None = None,
        tx_at: str | None = None,
    ) -> list[SemanticFact]:
        """Compatibility wrapper returning only typed facts from the richer result."""
        result = self.get_typed_local_neighborhood_result(
            seed_entities,
            max_hops=max_hops,
            max_edges=max_edges,
            valid_at=valid_at,
            tx_at=tx_at,
        )
        return list(result.facts)

    def compute_hipporag_pagerank(
        self,
        start_entities: list[str],
        damping: float = 0.85,
        iterations: int = 10,
        top_k: int = 5,
        max_hops: int = 3,
        max_edges: int = 1000,
    ) -> list[tuple[str, float]]:
        """
        Computes deterministic Personalized PageRank (HippoRAG 2) over a bounded
        SQLite k-hop neighborhood of resolved seed entities.
        Returns [] when no seed entities resolve (no uniform graph-wide fallback).
        """
        matched_starts = self.resolve_entities(start_entities)
        if not matched_starts:
            return []

        edges = self.get_local_neighborhood(matched_starts, max_hops=max_hops, max_edges=max_edges)
        return compute_hipporag_pagerank_scores(
            matched_starts,
            edges,
            damping=damping,
            iterations=iterations,
            top_k=top_k,
        )

    def export_sync_jsonl(self, out_path) -> int:
        """Export semantic facts (with full bitemporal metadata) to deterministic JSONL."""
        return export_semantic_jsonl(self._get_conn(), out_path)

    def import_sync_jsonl(self, in_path) -> dict[str, int]:
        """Atomically and idempotently merges JSONL semantic facts preserving historical timestamps."""
        result = import_semantic_jsonl(self._get_conn(), in_path)
        self.invalidate_cache()
        return result


__all__ = ["NeighborhoodQueryResult", "SemanticGraphManager"]
