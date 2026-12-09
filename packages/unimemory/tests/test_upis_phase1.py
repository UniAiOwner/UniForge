"""
UPIS Phase 1 Acceptance Tests (UADP v1.0 §6 Criteria 1-12).
"""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from unimemory.project_intelligence import ProjectRegistry


def test_p1_01_to_03_project_isolation_and_zero_cross_leakage(tmp_path: Path) -> None:
    """Criteria 1, 2, 3: Separate intelligence.db per project; zero leakage across all tiers & FTS."""
    storage_root = tmp_path / ".uniforge"
    proj_a_root = tmp_path / "proj_a"
    proj_b_root = tmp_path / "proj_b"
    proj_a_root.mkdir()
    proj_b_root.mkdir()

    (proj_a_root / "PLAN_A.md").write_text(
        "---\ntitle: Alpha Secret Plan\nstatus: APPROVED\napproved_by: founder\n---\n"
        "# Alpha\n- AlphaQuantumEngine: Secret subsystem for Project A.\n",
        encoding="utf-8",
    )
    (proj_b_root / "PLAN_B.md").write_text(
        "---\ntitle: Beta Plan\nstatus: PROPOSED\n---\n"
        "# Beta\n- BetaRouter: Routing subsystem for Project B.\n",
        encoding="utf-8",
    )

    registry = ProjectRegistry(storage_root=storage_root)
    reg_a = registry.register_project("proj_a", proj_a_root, "Project Alpha")
    reg_b = registry.register_project("proj_b", proj_b_root, "Project Beta")

    assert Path(reg_a["intelligence_db_path"]).exists()
    assert Path(reg_b["intelligence_db_path"]).exists()
    assert reg_a["intelligence_db_path"] != reg_b["intelligence_db_path"]
    assert registry.registry_db_path.exists()
    assert registry.global_db_path.exists()

    eng_a = registry.open_project_engine("proj_a")
    eng_b = registry.open_project_engine("proj_b")
    try:
        eng_a.sync_project_knowledge(proj_a_root, project_scope="proj_a")
        eng_a.store_fact("AlphaQuantumEngine", "depends_on", "AlphaVault")
        eng_a.semantic.register_alias("AQE", "AlphaQuantumEngine")
        eng_a.set_beacon(
            mission_name="Alpha Mission",
            parent_goal="Alpha Goal",
            active_milestone="M1",
            in_scope_paths=[str(proj_a_root)],
            forbidden_domains=[],
        )
        eng_a.working.set("secret_key", {"secret": "alpha_only"}, project_scope="proj_a")

        eng_b.sync_project_knowledge(proj_b_root, project_scope="proj_b")

        # Project B cannot see Project A's knowledge, semantic triplets, aliases, beacons, working, or FTS
        rec_b = eng_b.recall("AlphaQuantumEngine", project_scope="proj_b")
        assert rec_b.project_knowledge == []
        assert rec_b.semantic_facts == []
        assert rec_b.working_context == []
        assert eng_b.get_beacon() is None
        assert eng_b.semantic.resolve_entities(["AQE"]) == []
        assert all(item.canonical_name != "AlphaQuantumEngine" for item in eng_b.get_project_state("proj_b"))

        # Controlled global link stays in global_intelligence.db without copying Project A graph
        link_id = registry.register_cross_project_link("proj_b", "USES", "proj_a", "Contract only")
        assert link_id.startswith("glink-")
        links = registry.list_cross_project_links("proj_b")
        assert len(links) == 1
        assert links[0]["target_project_id"] == "proj_a"
    finally:
        eng_a.close()
        eng_b.close()


def test_p1_04_and_05_idempotent_sync_and_immutable_document_versions(tmp_path: Path) -> None:
    """Criteria 4, 5: Unchanged docs are idempotent; changed docs preserve immutable version chain."""
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_root = tmp_path / "app"
    proj_root.mkdir()
    doc = proj_root / "SPEC.md"
    doc.write_text("---\ntitle: Core Spec\nversion: '1.0'\nstatus: PROPOSED\n---\n# Core\n- CacheEngine: v1 cache.\n", encoding="utf-8")

    registry.register_project("app", proj_root)
    eng = registry.open_project_engine("app")
    try:
        r1 = eng.sync_project_knowledge(proj_root, project_scope="app")
        assert r1["changed"] == 1
        assert r1["skipped_unchanged"] == 0

        # Re-ingesting unchanged document is idempotent
        r2 = eng.sync_project_knowledge(proj_root, project_scope="app")
        assert r2["changed"] == 0
        assert r2["skipped_unchanged"] == 1
        versions_v1 = eng.get_document_versions("app", "SPEC.md")
        assert len(versions_v1) == 1

        # Modify document -> new immutable version linked to v1
        doc.write_text("---\ntitle: Core Spec\nversion: '2.0'\nstatus: APPROVED\napproved_by: founder\n---\n# Core\n- CacheEngine: v2 cache.\n", encoding="utf-8")
        r3 = eng.sync_project_knowledge(proj_root, project_scope="app")
        assert r3["changed"] == 1
        versions_v2 = eng.get_document_versions("app", "SPEC.md")
        assert len(versions_v2) == 2
        assert versions_v2[0]["content_hash"] != versions_v2[1]["content_hash"]
        assert versions_v2[1]["supersedes_version_id"] == versions_v2[0]["version_id"]
    finally:
        eng.close()


def test_p1_06_and_07_append_only_bitemporal_and_point_in_time_queries(tmp_path: Path) -> None:
    """Criteria 6, 7: Append-only bitemporal revisions + tx_from/tx_to exposure + query_state_at."""
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_root = tmp_path / "temporal_app"
    (proj_root / "src").mkdir(parents=True)
    (proj_root / "PLAN.md").write_text(
        "---\ntitle: Temporal Plan\nstatus: APPROVED\napproved_by: founder\n---\n"
        "# Features\n- TemporalFeature: Planned capability.\n",
        encoding="utf-8",
    )

    registry.register_project("temporal_app", proj_root)
    eng = registry.open_project_engine("temporal_app")
    try:
        eng.sync_project_knowledge(proj_root, project_scope="temporal_app")
        t1 = datetime.now(UTC).isoformat()
        state_t1 = eng.get_project_state("temporal_app")
        tf_v1 = next(i for i in state_t1 if i.canonical_name == "TemporalFeature")
        assert tf_v1.revision == 1
        assert tf_v1.implementation_status == "NOT_STARTED"
        assert tf_v1.tx_from != ""
        assert tf_v1.tx_to is None

        time.sleep(0.02)
        # Add implementation file referencing TemporalFeature -> must append revision 2, closing revision 1
        (proj_root / "src" / "temporal_feature.py").write_text("class TemporalFeature:\n    pass\n", encoding="utf-8")
        eng.sync_project_knowledge(proj_root, project_scope="temporal_app")
        t2 = datetime.now(UTC).isoformat()

        hist = eng.get_project_history("temporal_app", "TemporalFeature")
        assert len(hist) == 2
        assert hist[0].revision == 1
        assert hist[0].is_current is False
        assert hist[0].tx_to is not None
        assert hist[0].implementation_status == "NOT_STARTED"

        assert hist[1].revision == 2
        assert hist[1].is_current is True
        assert hist[1].tx_to is None
        assert hist[1].implementation_status == "IMPLEMENTED"

        # Point-in-time reconstruction
        reconstructed_t1 = eng.query_project_state_at("temporal_app", tx_at=t1)
        tf_at_t1 = next(i for i in reconstructed_t1 if i.canonical_name == "TemporalFeature")
        assert tf_at_t1.revision == 1
        assert tf_at_t1.implementation_status == "NOT_STARTED"

        reconstructed_t2 = eng.query_project_state_at("temporal_app", tx_at=t2)
        tf_at_t2 = next(i for i in reconstructed_t2 if i.canonical_name == "TemporalFeature")
        assert tf_at_t2.revision == 2
        assert tf_at_t2.implementation_status == "IMPLEMENTED"
    finally:
        eng.close()


def test_p1_08_and_09_fts_rebuild_and_working_memory_prune_cleanup(tmp_path: Path) -> None:
    """Criteria 8, 9: Deterministic FTS5 rebuild from canonical tables + working_context FTS cleanup."""
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_root = tmp_path / "fts_app"
    proj_root.mkdir()
    (proj_root / "DOC.md").write_text("---\nstatus: PROPOSED\n---\n# FTS\n- RebuildTarget: Searchable item.\n", encoding="utf-8")

    registry.register_project("fts_app", proj_root)
    eng = registry.open_project_engine("fts_app")
    try:
        eng.sync_project_knowledge(proj_root, project_scope="fts_app")
        eng.store_fact("RebuildTarget", "uses", "SQLiteFTS5")
        eng.working.set("active_task", {"step": "rebuild"}, project_scope="fts_app")

        # Expired working memory item
        past_iso = (datetime.now(UTC) - timedelta(seconds=10)).isoformat()
        eng.conn.execute(
            """
            INSERT INTO working_context (key, project_scope, value_json, priority, expires_at)
            VALUES ('expired_item', 'fts_app', '{"stale": true}', 1, ?)
            """,
            (past_iso,),
        )
        eng.conn.execute(
            """
            INSERT INTO memory_fts (doc_id, tier_name, entity_key, content_text, project)
            VALUES ('fts_app:expired_item', 'working', 'expired_item', 'stale', 'fts_app')
            """
        )
        eng.conn.commit()

        pruned = eng.working.prune_expired()
        assert pruned == 1
        leftover = eng.conn.execute(
            "SELECT count(*) FROM memory_fts WHERE doc_id = 'fts_app:expired_item' AND tier_name = 'working'"
        ).fetchone()[0]
        assert leftover == 0

        # Wipe memory_fts and rebuild deterministically
        eng.conn.execute("DELETE FROM memory_fts;")
        eng.conn.commit()
        assert eng.recall("RebuildTarget", project_scope="fts_app").project_knowledge == []

        counts = eng.rebuild_fts_index()
        assert counts["project_knowledge"] >= 1
        assert counts["semantic"] >= 1
        assert counts["working"] == 1

        recalled = eng.recall("RebuildTarget", project_scope="fts_app")
        assert len(recalled.project_knowledge) >= 1
        assert len(recalled.semantic_facts) >= 1
    finally:
        eng.close()


def test_p1_10_failed_ingestion_preserves_last_valid_state(tmp_path: Path) -> None:
    """Criterion 10: Failed/interrupted ingestion rolls back without corrupting valid state."""
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_root = tmp_path / "fail_app"
    proj_root.mkdir()
    doc = proj_root / "PLAN.md"
    doc.write_text("---\nstatus: APPROVED\napproved_by: founder\n---\n# Safe\n- SafeBaseline: Initial valid node.\n", encoding="utf-8")

    registry.register_project("fail_app", proj_root)
    eng = registry.open_project_engine("fail_app")
    try:
        eng.sync_project_knowledge(proj_root, project_scope="fail_app")
        assert len(eng.get_document_versions("fail_app", "PLAN.md")) == 1

        # Modify doc and inject crash mid-transaction
        doc.write_text("---\nstatus: APPROVED\napproved_by: founder\n---\n# Safe\n- BrokenNode: Should rollback.\n", encoding="utf-8")
        with pytest.raises(RuntimeError, match="Injected failure"):
            eng.project_intelligence.sync_project_knowledge(
                proj_root,
                project_scope="fail_app",
                fail_at_stage="after_source_registration",
            )

        # Last valid state preserved
        state = eng.get_project_state("fail_app")
        names = {item.canonical_name for item in state}
        assert "SafeBaseline" in names
        assert "BrokenNode" not in names
        assert len(eng.get_document_versions("fail_app", "PLAN.md")) == 1
    finally:
        eng.close()
