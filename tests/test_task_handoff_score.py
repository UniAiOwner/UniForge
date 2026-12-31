"""Tests for TaskItem do_not_edit_json migration and fail-closed prepare_antigravity_handoff."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from uniforge.task_engine import TaskEngine


def _seed_legacy_db_without_do_not_edit(repo_root: Path) -> None:
    db_path = repo_root / ".unigov" / "state.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.executescript(
        """
        CREATE TABLE tasks (
            task_id TEXT PRIMARY KEY,
            parent_id TEXT,
            level TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            target_files_json TEXT,
            verify_cmd TEXT,
            status TEXT NOT NULL DEFAULT 'PENDING',
            layer TEXT NOT NULL DEFAULT 'GENERAL',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            completed_at DATETIME
        );
        CREATE TABLE task_dependencies (
            task_id TEXT NOT NULL,
            depends_on_task_id TEXT NOT NULL,
            PRIMARY KEY (task_id, depends_on_task_id)
        );
        """
    )
    conn.execute(
        "INSERT INTO tasks (task_id, parent_id, level, title, description, target_files_json, verify_cmd, status, layer) "
        "VALUES (?, NULL, 'TASK', ?, ?, ?, ?, 'READY', 'DOMAIN')",
        (
            "T-GOOD",
            "Integer Paise Ledger",
            "Implement integer paise ledger with fail-closed validation and pytest verification.",
            json.dumps(["src/ledger.py"]),
            "pytest -q",
        ),
    )
    conn.execute(
        "INSERT INTO tasks (task_id, parent_id, level, title, description, target_files_json, verify_cmd, status, layer) "
        "VALUES (?, NULL, 'TASK', ?, ?, ?, ?, 'READY', 'DOMAIN')",
        (
            "T-BAD",
            "Unsafe Float Ledger",
            "val amount: Double = 10.5\n@Suppress('ALL')\n",
            json.dumps(["src/bad.py"]),
            "pytest -q",
        ),
    )
    conn.commit()
    conn.close()


def test_task_engine_migrates_do_not_edit_and_enforces_handoff_plan_gate(tmp_path: Path) -> None:
    _seed_legacy_db_without_do_not_edit(tmp_path)
    engine = TaskEngine(tmp_path)

    # Migration adds do_not_edit_json column without losing existing tasks
    board = engine.get_board()
    assert board.total_tasks == 2
    assert board.ready == 2
    assert all(item.do_not_edit == [] for item in board.next_ready_tasks)

    # Good task passes >= 9.5 plan gate and populates real overall_consensus_score
    good_pkt = engine.prepare_antigravity_handoff("T-GOOD")
    assert good_pkt["ok"] is True
    assert good_pkt["blocked_reason"] is None
    assert good_pkt["deliberation"]["score"] is not None
    assert good_pkt["deliberation"]["plan_gate_passed"] is True
    assert good_pkt["plan_gate"]["final_score_10"] >= 9.5

    # Bad task fails closed with PLAN_GATE_BELOW_9_5
    bad_pkt = engine.prepare_antigravity_handoff("T-BAD")
    assert bad_pkt["ok"] is False
    assert bad_pkt["blocked_reason"] == "PLAN_GATE_BELOW_9_5"
    assert bad_pkt["plan_gate"]["passed"] is False
    assert bad_pkt["plan_gate"]["final_score_10"] < 9.5

    # Explicit skip_deliberation preserves backward compatibility
    skipped_pkt = engine.prepare_antigravity_handoff("T-BAD", skip_deliberation=True)
    assert skipped_pkt["ok"] is True
    assert skipped_pkt["deliberation"]["skipped"] is True
