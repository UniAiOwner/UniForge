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
