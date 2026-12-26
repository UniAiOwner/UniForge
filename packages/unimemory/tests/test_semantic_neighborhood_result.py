from __future__ import annotations

from pathlib import Path

from unimemory.db import init_db
from unimemory.semantic import NeighborhoodQueryResult, SemanticGraphManager


def test_typed_neighborhood_reports_hop_truncation(tmp_path: Path) -> None:
    conn = init_db(tmp_path / "hop-limited.db")
    try:
        manager = SemanticGraphManager(conn)
        manager.add_fact("A", "DEPENDS_ON", "B")
        manager.add_fact("B", "DEPENDS_ON", "C")

        result = manager.get_typed_local_neighborhood_result(
            ["A"], max_hops=1, max_edges=10
        )

        assert isinstance(result, NeighborhoodQueryResult)
        assert result.truncated is True
        assert result.complete is False
        assert result.truncation_reasons == ("max_hops",)
        assert len(result.facts) == 1
        assert result.facts[0].subject == "A"
        assert result.facts[0].predicate == "DEPENDS_ON"
        assert result.database_identity == str((tmp_path / "hop-limited.db").resolve())
    finally:
        conn.close()


def test_typed_neighborhood_reports_edge_limit_truncation(tmp_path: Path) -> None:
    conn = init_db(tmp_path / "edge-limited.db")
    try:
        manager = SemanticGraphManager(conn)
        manager.add_fact("A", "LINKS_TO", "B")
        manager.add_fact("A", "LINKS_TO", "C")

        result = manager.get_typed_local_neighborhood_result(
            ["A"], max_hops=3, max_edges=1
        )

        assert result.truncated is True
        assert result.complete is False
        assert result.truncation_reasons == ("max_edges",)
        assert len(result.facts) == 1
    finally:
        conn.close()


def test_typed_neighborhood_reports_complete_result_and_compatibility_wrapper(
    tmp_path: Path,
) -> None:
    conn = init_db(tmp_path / "complete.db")
    try:
        manager = SemanticGraphManager(conn)
        manager.add_fact("A", "LINKS_TO", "B")

        result = manager.get_typed_local_neighborhood_result(
            ["A"], max_hops=3, max_edges=10
        )
        legacy = manager.get_typed_local_neighborhood(
            ["A"], max_hops=3, max_edges=10
        )

        assert result.complete is True
        assert result.truncated is False
        assert result.truncation_reasons == ()
        assert list(result.facts) == legacy
    finally:
        conn.close()


def test_empty_typed_neighborhood_is_complete(tmp_path: Path) -> None:
    conn = init_db(tmp_path / "empty.db")
    try:
        result = SemanticGraphManager(conn).get_typed_local_neighborhood_result(
            ["missing"], max_hops=2, max_edges=10
        )
        assert result.complete is True
        assert result.truncated is False
        assert result.facts == ()
    finally:
        conn.close()



def test_typed_neighborhood_reports_both_limits_when_both_truncate(tmp_path: Path) -> None:
    conn = init_db(tmp_path / "combined-limits.db")
    try:
        manager = SemanticGraphManager(conn)
        manager.add_fact("A", "LINKS_TO", "B")
        manager.add_fact("B", "LINKS_TO", "C")

        result = manager.get_typed_local_neighborhood_result(
            ["A"], max_hops=1, max_edges=1
        )

        assert result.truncated is True
        assert result.complete is False
        assert result.truncation_reasons == ("max_edges", "max_hops")
    finally:
        conn.close()
