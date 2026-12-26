from __future__ import annotations

from pathlib import Path

import pytest

from unimemory.engine import UniMemoryEngine
from unimemory.graph_intelligence.contracts import ScopeKind, SnapshotStatus, TemporalSelector
from unimemory.graph_intelligence.projection.builder import GraphProjectionBuilder
from unimemory.project_intelligence.registry import ProjectRegistry


def test_project_projection_uses_registry_selected_read_only_database(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    writer = ProjectRegistry(storage)
    writer.register_project("alpha", tmp_path / "alpha-root")
    writer.register_project("beta", tmp_path / "beta-root")

    with writer.open_project_engine("alpha") as engine:
        engine.store_fact("AlphaOnly", "DEPENDS_ON", "AlphaModule")
    with writer.open_project_engine("beta") as engine:
        engine.store_fact("BetaOnly", "DEPENDS_ON", "BetaModule")

    reader = ProjectRegistry(storage, read_only=True)
    projection = GraphProjectionBuilder.build_project(reader, "alpha")
    names = {node.display_name for node in projection.nodes}

    assert projection.manifest.scope.kind == ScopeKind.PROJECT
    assert projection.manifest.scope.project_id == "alpha"
    assert "AlphaOnly" in names
    assert "AlphaModule" in names
    assert "BetaOnly" not in names
    assert projection.manifest.status == SnapshotStatus.COMPLETE


def test_global_projection_is_read_only_and_reproducible(tmp_path: Path) -> None:
    db_path = tmp_path / "global.db"
    with UniMemoryEngine(db_path=db_path) as engine:
        engine.store_fact("UniMemory", "USES", "SQLite")
        engine.store_fact("UniMemory", "USES", "FTS5")

    before = UniMemoryEngine(db_path=db_path, read_only=True)
    before_count = before.conn.execute("SELECT count(*) FROM semantic_triplets").fetchone()[0]
    before.close()

    first = GraphProjectionBuilder.build_global(db_path)
    second = GraphProjectionBuilder.build_global(db_path)

    after = UniMemoryEngine(db_path=db_path, read_only=True)
    after_count = after.conn.execute("SELECT count(*) FROM semantic_triplets").fetchone()[0]
    after.close()

    assert before_count == after_count == 2
    assert first.manifest.snapshot_id == second.manifest.snapshot_id
    assert first.manifest.content_digest == second.manifest.content_digest
    assert first.manifest.scope.kind == ScopeKind.GLOBAL
    assert len(first.edges) == 2


def test_projection_respects_bitemporal_point_in_time_filters(tmp_path: Path) -> None:
    db_path = tmp_path / "temporal.db"
    with UniMemoryEngine(db_path=db_path) as engine:
        old = engine.semantic.add_fact(
            "Architecture",
            "USES_ENGINE",
            "LegacyEngine",
            fact_id="fact-old",
            valid_from="2025-01-01T00:00:00Z",
            tx_from="2025-01-02T00:00:00Z",
        )
        engine.conn.execute(
            """
            UPDATE semantic_triplets
            SET valid_to = ?, tx_to = ?, is_current = 0
            WHERE fact_id = ?
            """,
            ("2025-06-01T00:00:00Z", "2025-07-01T00:00:00Z", old.fact_id),
        )
        engine.conn.commit()
        engine.semantic.add_fact(
            "Architecture",
            "USES_ENGINE",
            "CurrentEngine",
            fact_id="fact-current",
            valid_from="2025-06-01T00:00:00Z",
            tx_from="2025-07-01T00:00:00Z",
        )

    historical = GraphProjectionBuilder.build_global(
        db_path,
        temporal=TemporalSelector(valid_at="2025-03-01T00:00:00Z", tx_at="2025-04-01T00:00:00Z"),
    )
    current = GraphProjectionBuilder.build_global(db_path)
    historical_objects = {node.display_name for node in historical.nodes}
    current_objects = {node.display_name for node in current.nodes}

    assert "LegacyEngine" in historical_objects
    assert "CurrentEngine" not in historical_objects
    assert "CurrentEngine" in current_objects
    assert "LegacyEngine" not in current_objects


def test_projection_limits_return_explicit_incomplete_snapshot(tmp_path: Path) -> None:
    db_path = tmp_path / "bounded.db"
    with UniMemoryEngine(db_path=db_path) as engine:
        engine.store_fact("A", "LINKS_TO", "B")
        engine.store_fact("C", "LINKS_TO", "D")

    projection = GraphProjectionBuilder.build_global(db_path, max_edges=1)
    assert projection.manifest.status == SnapshotStatus.INCOMPLETE
    assert "MAX_EDGES_REACHED:1" in projection.manifest.warnings
    assert len(projection.edges) == 1


def test_raw_approved_aggregate_graph_union_is_not_supported() -> None:
    with pytest.raises(ValueError, match="read-only GlobalIntelligenceLayer"):
        GraphProjectionBuilder.build_approved_aggregate(
            None,
            None,
            aggregate_id="untrusted",
            approval_reference="unverified",
            governance_db_path="unused-governance.db",
        )
