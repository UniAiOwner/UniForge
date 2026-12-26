"""
Bounded SQLite k-hop neighborhood queries and HippoRAG 2 Personalized PageRank
for Tier 3 Bi-Temporal Semantic Knowledge Graph.
"""

from __future__ import annotations

import sqlite3
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from unimemory.models import SemanticFact


@dataclass(frozen=True)
class NeighborhoodQueryResult:
    """Bounded typed-neighborhood result with explicit completeness metadata."""

    facts: tuple[SemanticFact, ...]
    complete: bool
    truncated: bool
    truncation_reasons: tuple[str, ...]
    max_hops: int
    max_edges: int
    valid_at: str | None
    tx_at: str | None
    database_identity: str
    project_scope: str | None


def compute_database_identity(conn: sqlite3.Connection) -> str:
    """Compute a filesystem/WAL-aware identity string for cache isolation."""
    database_row = conn.execute("PRAGMA database_list").fetchone()
    raw_database_path = str(database_row[2]) if database_row and database_row[2] else ""
    if not raw_database_path:
        return f":memory:{id(conn)}"

    database_path = Path(raw_database_path).resolve()
    main_stat = database_path.stat()
    try:
        wal_stat = Path(f"{database_path}-wal").stat()
        wal_identity = (
            wal_stat.st_dev,
            wal_stat.st_ino,
            wal_stat.st_mtime_ns,
            wal_stat.st_size,
        )
    except FileNotFoundError:
        wal_identity = None
    return (
        f"{database_path}:{main_stat.st_dev}:{main_stat.st_ino}:"
        f"{main_stat.st_mtime_ns}:{main_stat.st_size}:{wal_identity}"
    )


def query_local_neighborhood(
    conn: sqlite3.Connection,
    cache: OrderedDict[
        tuple[str, int, int, tuple[str, ...], int, int],
        tuple[tuple[str, str, float], ...],
    ],
    cache_capacity: int,
    seed_entities: list[str],
    *,
    max_hops: int = 2,
    max_edges: int = 500,
) -> list[tuple[str, str, float]]:
    """Fetch a bounded k-hop SQLite neighborhood around resolved seed entities."""
    if not seed_entities:
        return []
    database_identity = compute_database_identity(conn)
    data_version = int(conn.execute("PRAGMA data_version").fetchone()[0])
    cache_key = (
        database_identity,
        data_version,
        int(conn.total_changes),
        tuple(sorted(seed_entities)),
        max_hops,
        max_edges,
    )
    if cache_key in cache:
        cache.move_to_end(cache_key)
        return list(cache[cache_key])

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

    cache[cache_key] = tuple(collected_edges)
    if len(cache) > cache_capacity:
        cache.popitem(last=False)
    return list(collected_edges)


def query_typed_local_neighborhood(
    conn: sqlite3.Connection,
    resolved: list[str],
    row_to_fact: Callable[[sqlite3.Row], SemanticFact],
    *,
    project_scope: str | None,
    max_hops: int = 2,
    max_edges: int = 500,
    valid_at: str | None = None,
    tx_at: str | None = None,
) -> NeighborhoodQueryResult:
    """Return typed facts plus explicit scope, temporal and truncation metadata."""
    database_row = conn.execute("PRAGMA database_list").fetchone()
    raw_database_path = str(database_row[2]) if database_row and database_row[2] else ""
    database_identity = (
        str(Path(raw_database_path).resolve()) if raw_database_path else f":memory:{id(conn)}"
    )
    if not resolved:
        return NeighborhoodQueryResult(
            facts=(),
            complete=True,
            truncated=False,
            truncation_reasons=(),
            max_hops=max_hops,
            max_edges=max_edges,
            valid_at=valid_at,
            tx_at=tx_at,
            database_identity=database_identity,
            project_scope=project_scope,
        )

    frontier = set(resolved)
    visited: set[str] = set()
    facts_by_id: dict[str, SemanticFact] = {}
    truncation_reasons: set[str] = set()

    for hop_index in range(max_hops):
        batch = sorted(frontier - visited)
        if not batch:
            break
        visited.update(batch)

        placeholders = ",".join("?" for _ in batch)
        clauses = [f"(subject IN ({placeholders}) OR object IN ({placeholders}))"]
        params: list[Any] = [*batch, *batch]
        if valid_at is None and tx_at is None:
            clauses.append("is_current = 1")
        if facts_by_id:
            known_ids = sorted(facts_by_id)
            known_placeholders = ",".join("?" for _ in known_ids)
            clauses.append(f"fact_id NOT IN ({known_placeholders})")
            params.extend(known_ids)
        if valid_at is not None:
            clauses.append("valid_from <= ? AND (valid_to IS NULL OR valid_to > ?)")
            params.extend([valid_at, valid_at])
        if tx_at is not None:
            clauses.append(
                "COALESCE(tx_from, valid_from) <= ? "
                "AND (tx_to IS NULL OR tx_to > ?)"
            )
            params.extend([tx_at, tx_at])

        remaining = max_edges - len(facts_by_id)
        if remaining <= 0:
            truncation_reasons.add("max_edges")
            break
        params.append(remaining + 1)
        rows = conn.execute(
            f"""
            SELECT fact_id, subject, predicate, object, confidence,
                   valid_from, valid_to, is_current, tx_from, tx_to,
                   provenance, authority
            FROM semantic_triplets
            WHERE {' AND '.join(clauses)}
            ORDER BY confidence DESC, fact_id ASC
            LIMIT ?
            """,
            params,
        ).fetchall()
        if len(rows) > remaining:
            truncation_reasons.add("max_edges")
            rows = rows[:remaining]

        next_frontier: set[str] = set()
        for row in rows:
            fact = row_to_fact(row)
            facts_by_id[fact.fact_id] = fact
            if fact.subject not in visited:
                next_frontier.add(fact.subject)
            if fact.object not in visited:
                next_frontier.add(fact.object)

        if len(facts_by_id) >= max_edges:
            if next_frontier:
                truncation_reasons.add("max_edges")
                if hop_index + 1 == max_hops:
                    truncation_reasons.add("max_hops")
            break
        frontier = next_frontier
        if hop_index + 1 == max_hops and frontier - visited:
            truncation_reasons.add("max_hops")

    ordered_facts = tuple(
        sorted(facts_by_id.values(), key=lambda fact: (-fact.confidence, fact.fact_id))
    )
    reasons = tuple(sorted(truncation_reasons))
    return NeighborhoodQueryResult(
        facts=ordered_facts,
        complete=not reasons,
        truncated=bool(reasons),
        truncation_reasons=reasons,
        max_hops=max_hops,
        max_edges=max_edges,
        valid_at=valid_at,
        tx_at=tx_at,
        database_identity=database_identity,
        project_scope=project_scope,
    )


def compute_hipporag_pagerank_scores(
    matched_starts: list[str],
    edges: list[tuple[str, str, float]],
    *,
    damping: float = 0.85,
    iterations: int = 10,
    top_k: int = 5,
) -> list[tuple[str, float]]:
    """Compute deterministic Personalized PageRank (HippoRAG 2) over bounded edges."""
    if not matched_starts or not edges:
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


__all__ = [
    "NeighborhoodQueryResult",
    "compute_database_identity",
    "compute_hipporag_pagerank_scores",
    "query_local_neighborhood",
    "query_typed_local_neighborhood",
]
