"""Unit tests for 15-dimension PROJECT_VISION_AND_PLAN sync and upgraded ingest.py."""

import sqlite3
from pathlib import Path

from unigov.db import init_schema
from unigov.ingest import _collect_markdown_files, _parse_markdown_offline
from unigov.vision_plan_sync import VISION_PLAN_DIR_NAME, sync_vision_and_plan


def test_sync_vision_and_plan_creates_15_dimensions(tmp_path: Path) -> None:
    db_file = tmp_path / "governance.db"
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    init_schema(conn)

    with conn:
        conn.execute(
            "INSERT INTO project_vision (id, project_name, core_objective, hard_constraints_json) "
            "VALUES (1, 'TestApp', 'Build reliable offline POS', '[\"Zero float in money\"]')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, layer, title, description, status) "
            "VALUES ('M1', NULL, 'MILESTONE', 'LAYER_1_DOMAIN', 'Core Billing', 'Billing milestone', 'PENDING')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, layer, title, description, status) "
            "VALUES ('T1', 'M1', 'TASK', 'LAYER_4_SECURITY', 'Error Telemetry', 'Add error capture', 'COMPLETED')"
        )

    out_dir = sync_vision_and_plan(conn, tmp_path)
    assert out_dir == tmp_path / VISION_PLAN_DIR_NAME
    assert (out_dir / "00_MASTER_ROADMAP.md").exists()
    assert (out_dir / "01_VISION_AND_CONSTRAINTS" / "INDEX.md").exists()
    assert (out_dir / "11_OBSERVABILITY_AND_ROLLOUT" / "INDEX.md").exists()
    assert (out_dir / "15_SELF_HEALING_AND_RESILIENCE" / "INDEX.md").exists()

    roadmap = (out_dir / "00_MASTER_ROADMAP.md").read_text(encoding="utf-8")
    assert "Build reliable offline POS" in roadmap
    assert "Zero float in money" in roadmap
    assert "[x] **T1**" in roadmap

    obs_index = (out_dir / "11_OBSERVABILITY_AND_ROLLOUT" / "INDEX.md").read_text(encoding="utf-8")
    assert "INV-OBS-001" in obs_index
    assert "[x] **T1**" in obs_index
    conn.close()


def test_collect_markdown_files_ignores_generated_vision_plan(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "spec.md").write_text("# Spec\n", encoding="utf-8")
    (tmp_path / VISION_PLAN_DIR_NAME).mkdir()
    (tmp_path / VISION_PLAN_DIR_NAME / "00_MASTER_ROADMAP.md").write_text("# Generated\n", encoding="utf-8")

    collected = _collect_markdown_files(tmp_path)
    names = [p.name for p in collected]
    assert "spec.md" in names
    assert "00_MASTER_ROADMAP.md" not in names


def test_offline_markdown_parser_extracts_milestones_tasks_and_constraints(tmp_path: Path) -> None:
    plan_md = tmp_path / "PLAN.md"
    plan_md.write_text(
        "# Build UniApp\n\n"
        "## Hard Constraints\n"
        "- Zero shortcuts allowed\n\n"
        "## Milestone 1: Core\n"
        "### Auth Module\n"
        "- [ ] **AUTH-01**: Implement login\n"
        "- [ ] **AUTH-02**: Add session refresh\n",
        encoding="utf-8",
    )

    analysis = _parse_markdown_offline([plan_md])
    assert "Build UniApp" in analysis.merged_objective
    assert "Zero shortcuts allowed" in analysis.hard_constraints
    task_ids = {t.task_id for t in analysis.tasks}
    assert {"M1", "MOD-1", "AUTH-01", "AUTH-02"}.issubset(task_ids)
