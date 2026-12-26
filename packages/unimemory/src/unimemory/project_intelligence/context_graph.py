"""
Project-scoped graph traversal and dependency path construction (Layers 4 & 7)
for ProjectContextAssembler.
"""

from __future__ import annotations

import sqlite3
from collections import deque
from collections.abc import Callable
from typing import Any

from unimemory.models import DependencyPath

DEPENDENCY_PREDICATES = frozenset({
    "DEPENDS_ON",
    "COMPONENT_DEPENDS_ON_COMPONENT",
    "TASK_DEPENDS_ON_TASK",
    "REQUIRES",
    "USES",
    "IMPLEMENTS",
    "TASK_IMPLEMENTS_FEATURE",
    "MODULE_CONTAINS_COMPONENT",
    "FEATURE_BELONGS_TO_MODULE",
    "PROJECT_CONTAINS_MODULE",
    "INTERFACE_EXPOSED_BY_MODULE",
    "TEST_VERIFIES_REQUIREMENT",
    "DECISION_SUPERSEDES_DECISION",
    "OWNED_BY",
})


def project_scoped_triplets(
    conn: sqlite3.Connection,
    project_scope: str,
    known_entity_names: set[str],
) -> list[dict[str, Any]]:
    """
    Retrieve `semantic_triplets` strictly scoped to `project_scope`:
    - Includes edges whose `provenance` belongs to this `project_scope` (`um_pie:<project_scope>:%` or `upis_proposal:<project_scope>:%`),
    - Or edges whose `provenance` does NOT belong to another `um_pie:<other>:` / `upis_proposal:<other>:` scope AND connects known entities of this project.
    """
    rows = conn.execute(
        "SELECT * FROM semantic_triplets WHERE is_current = 1 ORDER BY fact_id ASC"
    ).fetchall()
    own_prefix_pie = f"um_pie:{project_scope}:"
    own_prefix_prop = f"upis_proposal:{project_scope}:"
    known_lower = {n.lower() for n in known_entity_names}

    scoped: list[dict[str, Any]] = []
    for r in rows:
        prov = str(r["provenance"] or "")
        if prov.startswith((own_prefix_pie, own_prefix_prop)):
            scoped.append(dict(r))
            continue
        if prov.startswith(("um_pie:", "upis_proposal:")):
            continue
        subj_low = str(r["subject"]).lower()
        obj_low = str(r["object"]).lower()
        if subj_low in known_lower or obj_low in known_lower:
            scoped.append(dict(r))
    return scoped


def traverse_project_graph(
    scoped_triplets: list[dict[str, Any]],
    seed_names: set[str],
    all_known_names: set[str],
    rows_by_lower_name: dict[str, list[sqlite3.Row]],
    add_match: Callable[[str, float, str], None],
    *,
    max_graph_hops: int,
    max_graph_edges: int,
) -> tuple[list[dict[str, Any]], list[DependencyPath]]:
    """Execute bounded BFS over project-scoped triplets for L4 expansion and L7 paths."""
    outgoing: dict[str, list[dict[str, Any]]] = {}
    incoming: dict[str, list[dict[str, Any]]] = {}
    for tr in scoped_triplets:
        outgoing.setdefault(str(tr["subject"]).lower(), []).append(tr)
        incoming.setdefault(str(tr["object"]).lower(), []).append(tr)

    visited_nodes: dict[str, int] = {n.lower(): 0 for n in seed_names}
    canonical_casing: dict[str, str] = {n.lower(): n for n in all_known_names}
    for tr in scoped_triplets:
        canonical_casing.setdefault(str(tr["subject"]).lower(), str(tr["subject"]))
        canonical_casing.setdefault(str(tr["object"]).lower(), str(tr["object"]))

    bfs_q: deque[tuple[str, int, list[str]]] = deque(
        (n.lower(), 0, [n]) for n in sorted(seed_names)
    )
    traversed_triplets: list[dict[str, Any]] = []
    seen_fact_ids: set[str] = set()
    dep_paths: list[DependencyPath] = []
    edge_budget = 0

    while bfs_q and edge_budget < max_graph_edges:
        curr_low, hop, path = bfs_q.popleft()
        if hop >= max_graph_hops:
            continue

        for tr in outgoing.get(curr_low, []):
            if edge_budget >= max_graph_edges:
                break
            edge_budget += 1
            fid = str(tr["fact_id"])
            if fid not in seen_fact_ids:
                seen_fact_ids.add(fid)
                traversed_triplets.append(tr)
            tgt = str(tr["object"])
            tgt_low = tgt.lower()
            new_path = [*path, tgt]
            if str(tr["predicate"]).upper() in DEPENDENCY_PREDICATES:
                dep_paths.append(
                    DependencyPath(
                        direction="DOWNSTREAM",
                        source=str(tr["subject"]),
                        predicate=str(tr["predicate"]),
                        target=tgt,
                        hop_distance=hop + 1,
                        path_nodes=new_path,
                        provenance=str(tr["provenance"] or ""),
                    )
                )
            if tgt_low not in visited_nodes or hop + 1 < visited_nodes[tgt_low]:
                visited_nodes[tgt_low] = hop + 1
                bfs_q.append((tgt_low, hop + 1, new_path))
                for matched_r in rows_by_lower_name.get(tgt_low, []):
                    add_match(
                        str(matched_r["knowledge_id"]),
                        round(0.25 / (hop + 1), 4),
                        f"L4_GRAPH_HOP_{hop + 1}:via:{canonical_casing.get(curr_low, curr_low)}",
                    )

        for tr in incoming.get(curr_low, []):
            if edge_budget >= max_graph_edges:
                break
            edge_budget += 1
            fid = str(tr["fact_id"])
            if fid not in seen_fact_ids:
                seen_fact_ids.add(fid)
                traversed_triplets.append(tr)
            src = str(tr["subject"])
            src_low = src.lower()
            new_path = [src, *path]
            if str(tr["predicate"]).upper() in DEPENDENCY_PREDICATES:
                dep_paths.append(
                    DependencyPath(
                        direction="UPSTREAM",
                        source=src,
                        predicate=str(tr["predicate"]),
                        target=str(tr["object"]),
                        hop_distance=hop + 1,
                        path_nodes=new_path,
                        provenance=str(tr["provenance"] or ""),
                    )
                )
            if src_low not in visited_nodes or hop + 1 < visited_nodes[src_low]:
                visited_nodes[src_low] = hop + 1
                bfs_q.append((src_low, hop + 1, new_path))
                for matched_r in rows_by_lower_name.get(src_low, []):
                    add_match(
                        str(matched_r["knowledge_id"]),
                        round(0.25 / (hop + 1), 4),
                        f"L4_UPSTREAM_HOP_{hop + 1}:via:{canonical_casing.get(curr_low, curr_low)}",
                    )

    return traversed_triplets, dep_paths


__all__ = [
    "DEPENDENCY_PREDICATES",
    "project_scoped_triplets",
    "traverse_project_graph",
]
