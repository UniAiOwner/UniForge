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
import json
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


class SemanticGraphManager:

    def __init__(self, db_conn: sqlite3.Connection | None = None, cache_capacity: int = 128):
        self._conn = db_conn
        self._cache_capacity = cache_capacity
        self._neighborhood_cache: OrderedDict[tuple[tuple[str, ...], int, int], list[tuple[str, str, float]]] = OrderedDict()

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        return get_db_connection()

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

    def resolve_entities(self, seeds: list[str]) -> list[str]:
        """
        Resolves query seed strings via exact case-insensitive match against
        entity_aliases and active subject/object entities in semantic_triplets.
        Never uses substring matching and never falls back to unknown entities.
        """
        cleaned = [s.strip() for s in seeds if s and s.strip()]
        if not cleaned:
            return []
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
                """
                SELECT DISTINCT subject AS entity FROM semantic_triplets
                WHERE is_current = 1 AND LOWER(subject) = LOWER(?)
                UNION
                SELECT DISTINCT object AS entity FROM semantic_triplets
                WHERE is_current = 1 AND LOWER(object) = LOWER(?)
                """,
                (target, target),
            ).fetchall()
            found_exact = False
            for r in exact_rows:
                found_exact = True
                ent = str(r["entity"])
                if ent not in seen:
                    seen.add(ent)
                    resolved.append(ent)

            # Fallback: whole-token boundary match (e.g., "Shoeb" -> "Shoeb Ahmad"), never partial substring ("Uni" -> "UniForge")
            if not found_exact and len(target) >= 3:
                token_pattern = re.compile(rf"\b{re.escape(target.lower())}\b")
                like_rows = conn.execute(
                    """
                    SELECT DISTINCT subject AS entity FROM semantic_triplets
                    WHERE is_current = 1 AND LOWER(subject) LIKE ?
                    UNION
                    SELECT DISTINCT object AS entity FROM semantic_triplets
                    WHERE is_current = 1 AND LOWER(object) LIKE ?
                    LIMIT 50
                    """,
                    (f"%{target.lower()}%", f"%{target.lower()}%"),
                ).fetchall()
                for r in like_rows:
                    ent = str(r["entity"])
                    if token_pattern.search(ent.lower()) and ent not in seen:
                        seen.add(ent)
                        resolved.append(ent)

        return resolved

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
        Adds a bitemporal semantic fact. If an active fact with identical
        (subject, predicate) has a different target_object, it is retired
        (is_current=0, valid_to=now, tx_to=now) and removed from active FTS5.
        """
        conn = self._get_conn()
        now_str = datetime.now(UTC).isoformat()
        eff_valid_from = valid_from or now_str
        eff_tx_from = tx_from or now_str

        if not fact_id:
            raw = f"{subject}:{predicate}:{target_object}:{eff_valid_from}"
            fact_id = f"fact_{hashlib.sha256(raw.encode()).hexdigest()[:12]}"

        with db_transaction(conn):
            retired_rows = conn.execute(
                """
                SELECT fact_id FROM semantic_triplets
                WHERE subject = ? AND predicate = ? AND object != ? AND is_current = 1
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
                    WHERE subject = ? AND predicate = ? AND object != ? AND is_current = 1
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
        if not seed_entities:
            return []
        cache_key = (tuple(sorted(seed_entities)), max_hops, max_edges)
        if cache_key in self._neighborhood_cache:
            self._neighborhood_cache.move_to_end(cache_key)
            return self._neighborhood_cache[cache_key]

        conn = self._get_conn()
        frontier: set[str] = set(seed_entities)
        visited: set[str] = set()
        collected_edges: list[tuple[str, str, float]] = []
        seen_edge_keys: set[tuple[str, str, float]] = set()

        for _ in range(max_hops):
            batch = sorted(frontier - visited)
            if not batch or len(collected_edges) >= max_edges:
                break
            visited.update(batch)
            next_frontier: set[str] = set()

            placeholders = ",".join("?" for _ in batch)
            remaining = max_edges - len(collected_edges)
            rows = conn.execute(
                f"""
                SELECT subject, object, confidence
                FROM semantic_triplets
                WHERE is_current = 1 AND (subject IN ({placeholders}) OR object IN ({placeholders}))
                ORDER BY confidence DESC, fact_id ASC
                LIMIT ?
                """,
                [*batch, *batch, remaining],
            ).fetchall()

            for r in rows:
                u, v, w = str(r["subject"]), str(r["object"]), float(r["confidence"])
                edge = (u, v, w)
                if edge not in seen_edge_keys:
                    seen_edge_keys.add(edge)
                    collected_edges.append(edge)
                if u not in visited:
                    next_frontier.add(u)
                if v not in visited:
                    next_frontier.add(v)
            frontier = next_frontier

        self._neighborhood_cache[cache_key] = collected_edges
        if len(self._neighborhood_cache) > self._cache_capacity:
            self._neighborhood_cache.popitem(last=False)
        return collected_edges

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
        if not edges:
            return []

        adj: dict[str, list[tuple[str, float]]] = {}
        all_nodes: set[str] = set()
        for u, v, w in edges:
            all_nodes.add(u)
            all_nodes.add(v)
            adj.setdefault(u, []).append((v, w))
            adj.setdefault(v, []).append((u, w))

        ordered_nodes = sorted(all_nodes)
        p0: dict[str, float] = {node: 0.0 for node in ordered_nodes}
        weight = 1.0 / len(matched_starts)
        for s in matched_starts:
            if s in p0:
                p0[s] = weight

        p = dict(p0)
        for _ in range(iterations):
            p_next: dict[str, float] = {node: (1.0 - damping) * p0[node] for node in ordered_nodes}
            for u in ordered_nodes:
                neighbors = adj.get(u, [])
                if not neighbors or p[u] == 0.0:
                    continue
                deg = sum(w for _, w in neighbors)
                if deg == 0.0:
                    continue
                for v, w in neighbors:
                    p_next[v] += damping * p[u] * (w / deg)
            p = p_next

        matched_set = set(matched_starts)
        ranked = [(node, score) for node, score in p.items() if node not in matched_set]
        ranked.sort(key=lambda x: (-x[1], x[0]))
        return ranked[:top_k]

    def export_sync_jsonl(self, out_path) -> int:
        """Export semantic facts (with full bitemporal metadata) to deterministic JSONL."""
        conn = self._get_conn()
        rows = conn.execute(
            """
            SELECT fact_id, subject, predicate, object, confidence,
                   valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
            FROM semantic_triplets
            ORDER BY valid_from ASC, fact_id ASC
            """
        ).fetchall()
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        lines: list[str] = []
        for r in rows:
            content_hash = hashlib.sha256(f"{r['subject']}|{r['predicate']}|{r['object']}".encode()).hexdigest()[:16]
            rec = {
                "fact_id": r["fact_id"],
                "subject": r["subject"],
                "predicate": r["predicate"],
                "object": r["object"],
                "confidence": r["confidence"],
                "valid_from": r["valid_from"],
                "valid_to": r["valid_to"],
                "is_current": bool(r["is_current"]),
                "tx_from": r["tx_from"],
                "tx_to": r["tx_to"],
                "provenance": r["provenance"],
                "authority": r["authority"],
                "content_hash": content_hash,
            }
            lines.append(json.dumps(rec, ensure_ascii=False))
        p.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        return len(lines)

    def import_sync_jsonl(self, in_path) -> dict[str, int]:
        """Atomically and idempotently merges JSONL semantic facts preserving historical timestamps."""
        p = Path(in_path)
        if not p.is_file():
            return {"imported": 0, "skipped_duplicates": 0}
        conn = self._get_conn()
        existing_keys: set[tuple[str, str, str | None]] = set()
        existing_hashes: set[str] = set()
        for r in conn.execute("SELECT subject, predicate, object, valid_from FROM semantic_triplets").fetchall():
            h = hashlib.sha256(f"{r['subject']}|{r['predicate']}|{r['object']}".encode()).hexdigest()[:16]
            existing_hashes.add(h)
            existing_keys.add((h, str(r["valid_from"]), None))

        imported = 0
        skipped = 0
        now_str = datetime.now(UTC).isoformat()
        with db_transaction(conn):
            for raw_line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                h = rec.get("content_hash") or hashlib.sha256(
                    f"{rec['subject']}|{rec['predicate']}|{rec['object']}".encode()
                ).hexdigest()[:16]
                if h in existing_hashes:
                    skipped += 1
                    continue
                existing_hashes.add(h)

                valid_from = rec.get("valid_from") or now_str
                fact_id = rec.get("fact_id") or f"fact_{hashlib.sha256(f'{h}:{valid_from}'.encode()).hexdigest()[:12]}"
                valid_to = rec.get("valid_to")
                is_current = 1 if rec.get("is_current", True) else 0
                tx_from = rec.get("tx_from") or valid_from
                tx_to = rec.get("tx_to")
                provenance = rec.get("provenance") or "sync"
                authority = rec.get("authority") or "imported"

                conn.execute(
                    """
                    INSERT OR REPLACE INTO semantic_triplets (
                        fact_id, subject, predicate, object, confidence,
                        valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        fact_id,
                        rec["subject"],
                        rec["predicate"],
                        rec["object"],
                        float(rec.get("confidence", 1.0)),
                        valid_from,
                        valid_to,
                        is_current,
                        tx_from,
                        tx_to,
                        provenance,
                        authority,
                    ),
                )
                if is_current:
                    upsert_fts_entry(
                        conn,
                        doc_id=fact_id,
                        tier_name="semantic",
                        entity_key=rec["subject"],
                        content_text=f"{rec['subject']} {rec['predicate']} {rec['object']}",
                        project="GLOBAL",
                    )
                else:
                    delete_fts_entry(conn, doc_id=fact_id, tier_name="semantic")
                imported += 1

        self.invalidate_cache()
        return {"imported": imported, "skipped_duplicates": skipped}
