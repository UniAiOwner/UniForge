"""
Phase 2 Cognitive Retrieval, Bitemporal History & 10k-Edge Benchmark Tests (UM2-19)
===================================================================================
"""

import time
from pathlib import Path

from unimemory.db import init_db
from unimemory.retriever import UnifiedRetriever
from unimemory.semantic import SemanticGraphManager


def test_entity_resolution_alias_and_unknown_returns_empty(tmp_path: Path):
    conn = init_db(tmp_path / "p2_alias.db")
    try:
        sem = SemanticGraphManager(conn)
        sem.add_fact("UniForge", "contains", "UniMemory")
        sem.add_fact("UniMemory", "uses", "SQLite_WAL")
        sem.register_alias("UF", "UniForge")

        # Exact alias resolution works
        ppr = sem.compute_hipporag_pagerank(["UF"], top_k=5)
        assert any(node == "UniMemory" for node, _ in ppr)

        # Substring false positive ("Uni") must NOT match "UniForge"
        assert sem.resolve_entities(["Uni"]) == []
        # Unknown entity must return [] (no graph-wide uniform fallback)
        assert sem.compute_hipporag_pagerank(["CompletelyUnknownEntity"], top_k=5) == []
    finally:
        conn.close()


def test_bitemporal_history_fts_retirement_and_jsonl_roundtrip(tmp_path: Path):
    db1 = tmp_path / "p2_bt1.db"
    conn1 = init_db(db1)
    try:
        sem1 = SemanticGraphManager(conn1)
        f1 = sem1.add_fact(
            "UniMemory",
            "version",
            "1.0",
            valid_from="2026-01-01T00:00:00+00:00",
            tx_from="2026-01-01T00:00:00+00:00",
            provenance="audit",
            authority="founder",
        )
        f2 = sem1.add_fact(
            "UniMemory",
            "version",
            "2.0",
            valid_from="2026-06-01T00:00:00+00:00",
            tx_from="2026-06-01T00:00:00+00:00",
            provenance="upgrade",
            authority="founder",
        )
        assert f1.fact_id != f2.fact_id

        # Retired fact 1.0 must NOT be in active memory_fts
        fts_ids = {
            r["doc_id"]
            for r in conn1.execute(
                "SELECT doc_id FROM memory_fts WHERE tier_name = 'semantic' AND memory_fts MATCH 'UniMemory'"
            ).fetchall()
        }
        assert f2.fact_id in fts_ids
        assert f1.fact_id not in fts_ids

        # Historical query at 2026-02-01 returns 1.0
        hist = sem1.query_facts_at("UniMemory", valid_at="2026-02-01T00:00:00+00:00")
        assert len(hist) == 1
        assert hist[0].object == "1.0"

        # Export JSONL and re-import into fresh DB preserving timestamps
        jsonl_file = tmp_path / "sync.jsonl"
        exported = sem1.export_sync_jsonl(jsonl_file)
        assert exported == 2
    finally:
        conn1.close()

    db2 = tmp_path / "p2_bt2.db"
    conn2 = init_db(db2)
    try:
        sem2 = SemanticGraphManager(conn2)
        res = sem2.import_sync_jsonl(jsonl_file)
        assert res["imported"] == 2
        res_dup = sem2.import_sync_jsonl(jsonl_file)
        assert res_dup["imported"] == 0
        assert res_dup["skipped_duplicates"] == 2

        hist2 = sem2.query_facts_at("UniMemory", valid_at="2026-02-01T00:00:00+00:00")
        assert len(hist2) == 1
        assert hist2[0].object == "1.0"
        assert hist2[0].provenance == "audit"
    finally:
        conn2.close()


def test_unified_retriever_ranking_explainability_and_10k_edge_benchmark(tmp_path: Path):
    conn = init_db(tmp_path / "p2_10k.db")
    try:
        sem = SemanticGraphManager(conn)
        # Insert 10,000 synthetic edges in one transaction
        rows = [
            (
                f"f_{i}",
                f"Node_{i % 500}",
                "links_to",
                f"Node_{(i + 1) % 500}",
                1.0,
                "2026-01-01T00:00:00+00:00",
                None,
                1,
                "2026-01-01T00:00:00+00:00",
                None,
                "bench",
                "system",
            )
            for i in range(10000)
        ]
        conn.executemany(
            """
            INSERT INTO semantic_triplets (
                fact_id, subject, predicate, object, confidence,
                valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()

        t0 = time.perf_counter()
        ppr = sem.compute_hipporag_pagerank(["Node_10"], max_hops=2, max_edges=400, top_k=5)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert len(ppr) > 0
        assert elapsed_ms < 500.0  # Bounded local neighborhood stays fast even on 10k edges

        # Deterministic repeat
        ppr2 = sem.compute_hipporag_pagerank(["Node_10"], max_hops=2, max_edges=400, top_k=5)
        assert ppr == ppr2

        ret = UnifiedRetriever(conn)
        res = ret.recall("Node_10", top_k=5)
        assert len(res.ranked_candidates) > 0
        assert all(0.0 <= c.normalized_score <= 1.0 for c in res.ranked_candidates)
    finally:
        conn.close()



def test_semantic_predicates_default_to_multi_valued_without_data_loss(tmp_path: Path):
    conn = init_db(tmp_path / "predicate_multi.db")
    try:
        sem = SemanticGraphManager(conn)
        first = sem.add_fact("UniForge", "CONTAINS", "UniMemory")
        second = sem.add_fact("UniForge", "CONTAINS", "UniVerify")

        active = sem.query_facts("UniForge", is_current_only=True, limit=10)
        active_ids = {fact.fact_id for fact in active}
        assert first.fact_id in active_ids
        assert second.fact_id in active_ids
        assert sem.get_predicate_policy("contains") == "MULTI"

        fts_ids = {
            row["doc_id"]
            for row in conn.execute(
                "SELECT doc_id FROM memory_fts WHERE tier_name = 'semantic' AND memory_fts MATCH 'UniForge'"
            ).fetchall()
        }
        assert first.fact_id in fts_ids
        assert second.fact_id in fts_ids
    finally:
        conn.close()


def test_functional_predicate_policy_retires_previous_value_and_persists(tmp_path: Path):
    conn = init_db(tmp_path / "predicate_functional.db")
    try:
        sem = SemanticGraphManager(conn)
        sem.set_predicate_policy(
            "CURRENT_RELEASE",
            "FUNCTIONAL",
            "A project has one current release identifier.",
        )
        first = sem.add_fact(
            "UniMemory",
            "CURRENT_RELEASE",
            "2.0.0",
            valid_from="2026-01-01T00:00:00+00:00",
            tx_from="2026-01-01T00:00:00+00:00",
        )
        second = sem.add_fact(
            "UniMemory",
            "CURRENT_RELEASE",
            "2.1.0",
            valid_from="2026-02-01T00:00:00+00:00",
            tx_from="2026-02-01T00:00:00+00:00",
        )

        active = sem.query_facts("UniMemory", is_current_only=True, limit=20)
        release_facts = [fact for fact in active if fact.predicate == "CURRENT_RELEASE"]
        assert [fact.object for fact in release_facts] == ["2.1.0"]

        historical = sem.query_facts("UniMemory", is_current_only=False, limit=20)
        release_history = [fact for fact in historical if fact.predicate == "CURRENT_RELEASE"]
        assert {fact.fact_id for fact in release_history} == {first.fact_id, second.fact_id}
        assert next(fact for fact in release_history if fact.fact_id == first.fact_id).is_current is False

        # Predicate policy survives manager recreation because it is schema-backed.
        new_manager = SemanticGraphManager(conn)
        assert new_manager.get_predicate_policy("current_release") == "FUNCTIONAL"
    finally:
        conn.close()


def test_semantic_predicate_policy_rejects_unknown_cardinality(tmp_path: Path):
    conn = init_db(tmp_path / "predicate_invalid.db")
    try:
        sem = SemanticGraphManager(conn)
        try:
            sem.set_predicate_policy("CONTAINS", "SINGLETON")
        except ValueError as exc:
            assert "FUNCTIONAL or MULTI" in str(exc)
        else:
            raise AssertionError("Invalid predicate cardinality must be rejected")
    finally:
        conn.close()


def test_typed_graph_neighborhood_preserves_direction_and_provenance(tmp_path: Path):
    conn = init_db(tmp_path / "typed_neighborhood.db")
    try:
        sem = SemanticGraphManager(conn)
        outgoing = sem.add_fact(
            "UniForge",
            "DEPENDS_ON",
            "UniMemory",
            confidence=0.91,
            provenance="architecture_adr",
            authority="founder",
        )
        incoming = sem.add_fact(
            "UniVerify",
            "VALIDATES",
            "UniForge",
            confidence=0.87,
            provenance="verification_plan",
            authority="governor",
        )

        edges = sem.get_typed_local_neighborhood(["UniForge"], max_hops=1, max_edges=10)
        by_id = {edge.fact_id: edge for edge in edges}

        assert set(by_id) == {outgoing.fact_id, incoming.fact_id}
        assert by_id[outgoing.fact_id].subject == "UniForge"
        assert by_id[outgoing.fact_id].predicate == "DEPENDS_ON"
        assert by_id[outgoing.fact_id].object == "UniMemory"
        assert by_id[outgoing.fact_id].provenance == "architecture_adr"
        assert by_id[outgoing.fact_id].authority == "founder"
        assert by_id[incoming.fact_id].subject == "UniVerify"
        assert by_id[incoming.fact_id].object == "UniForge"
        assert by_id[incoming.fact_id].predicate == "VALIDATES"
    finally:
        conn.close()


def test_typed_graph_neighborhood_respects_valid_time_window(tmp_path: Path):
    conn = init_db(tmp_path / "typed_neighborhood_temporal.db")
    try:
        sem = SemanticGraphManager(conn)
        january_edge = sem.add_fact(
            "UniForge",
            "CONTAINS",
            "UniMemory",
            valid_from="2026-01-01T00:00:00+00:00",
            tx_from="2026-01-01T00:00:00+00:00",
        )
        march_edge = sem.add_fact(
            "UniMemory",
            "USES",
            "SQLite",
            valid_from="2026-03-01T00:00:00+00:00",
            tx_from="2026-03-01T00:00:00+00:00",
        )

        february = sem.get_typed_local_neighborhood(
            ["UniForge"],
            max_hops=2,
            max_edges=10,
            valid_at="2026-02-01T00:00:00+00:00",
        )
        april = sem.get_typed_local_neighborhood(
            ["UniForge"],
            max_hops=2,
            max_edges=10,
            valid_at="2026-04-01T00:00:00+00:00",
        )

        assert {edge.fact_id for edge in february} == {january_edge.fact_id}
        assert {edge.fact_id for edge in april} == {january_edge.fact_id, march_edge.fact_id}
    finally:
        conn.close()


def test_temporal_entity_resolution_can_find_retired_historical_nodes(tmp_path: Path):
    conn = init_db(tmp_path / "temporal_entity_resolution.db")
    try:
        sem = SemanticGraphManager(conn)
        sem.add_fact(
            "UniMemory",
            "version",
            "legacy-node",
            valid_from="2026-01-01T00:00:00+00:00",
            tx_from="2026-01-01T00:00:00+00:00",
        )
        sem.add_fact(
            "UniMemory",
            "version",
            "current-node",
            valid_from="2026-02-01T00:00:00+00:00",
            tx_from="2026-02-01T00:00:00+00:00",
        )

        assert sem.resolve_entities(["legacy-node"]) == []
        historical = sem.resolve_entities(
            ["legacy-node"],
            valid_at="2026-01-15T00:00:00+00:00",
            tx_at="2026-01-15T00:00:00+00:00",
        )
        assert historical == ["legacy-node"]

        historical_edges = sem.get_typed_local_neighborhood(
            ["legacy-node"],
            max_hops=1,
            max_edges=5,
            valid_at="2026-01-15T00:00:00+00:00",
            tx_at="2026-01-15T00:00:00+00:00",
        )
        assert len(historical_edges) == 1
        assert historical_edges[0].object == "legacy-node"
    finally:
        conn.close()

