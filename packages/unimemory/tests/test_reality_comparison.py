"""Tests for compare_plan_against_reality against codebase_symbols_vfs and project_sources."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from unimemory.db import init_db
from unimemory.project_intelligence.comparison import compare_plan_against_reality


def test_compare_plan_against_reality_classifies_items_and_stale_vfs(tmp_path: Path) -> None:
    conn = init_db(tmp_path / "mem.db")
    now = datetime.now(UTC)
    fresh_ts = now.isoformat()

    conn.execute(
        """
        INSERT INTO codebase_symbols_vfs (project, symbol_name, symbol_type, file_path, line_number, doc_summary, symbol_hash, indexed_at)
        VALUES
            ('UniForge', 'UniReviewEngine', 'class', 'packages/unireview/src/unireview/engine.py', 90, 'Main review engine', 'hash_ok', ?),
            ('UniForge', 'compute_blast_radius', 'function', 'packages/unireview/src/unireview/diff_blast.py', 120, 'Blast radius', 'hash_actual', ?)
        """,
        (fresh_ts, fresh_ts),
    )
    conn.execute(
        """
        INSERT INTO project_sources (
            source_id, project_scope, source_type, relative_path, content_hash,
            first_seen_at, last_seen_at, last_processed_at, status
        ) VALUES ('src-1', 'UniForge', 'CODE', 'packages/unireview/src/unireview/engine.py', 'c1', ?, ?, ?, 'ACTIVE')
        """,
        (fresh_ts, fresh_ts, fresh_ts),
    )
    conn.commit()

    plan_items = [
        {"name": "UniReviewEngine", "file_path": "packages/unireview/src/unireview/engine.py", "symbol_hash": "hash_ok"},
        {"name": "compute_blast_radius", "file_path": "packages/unireview/src/unireview/diff_blast.py", "symbol_hash": "hash_stale"},
        {"name": "BrandNewFeature", "file_path": "packages/unigov/src/unigov/new_feature.py"},
    ]

    result = compare_plan_against_reality(conn, project_scope="UniForge", plan_items=plan_items)
    assert [i["name"] for i in result["already_implemented"]] == ["UniReviewEngine"]
    assert [i["name"] for i in result["drifted"]] == ["compute_blast_radius"]
    assert result["drifted"][0]["drift_reason"] == "symbol_hash_mismatch"
    assert [i["name"] for i in result["new_items"]] == ["BrandNewFeature"]
    assert result["stale_vfs_warning"] is None

    # Stale VFS timestamp triggers warning
    old_ts = (now - timedelta(hours=48)).isoformat()
    conn.execute("UPDATE codebase_symbols_vfs SET indexed_at = ?", (old_ts,))
    conn.commit()
    stale_res = compare_plan_against_reality(conn, project_scope="UniForge", plan_items=plan_items, stale_after_hours=24.0)
    assert stale_res["stale_vfs_warning"] is not None
    assert "stale" in stale_res["stale_vfs_warning"].lower()
