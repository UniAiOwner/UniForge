"""Regression tests for UniGov P7 friction fixes:
1. pick_next_ready_task() atomic claiming, lease, checkpointing, and orphan recovery.
2. Scoped apply_topological_phase_locks() by parent_id and explicit task_dependencies.
3. ingest --no-reconcile default, sync_root propagation, and pruned os.walk + timeout in reconciler.
"""

from __future__ import annotations

import inspect
import json
import subprocess
from pathlib import Path

import pytest

from unigov import db, ecosystem
from unigov.cli import ingest as cli_ingest
from unigov.executor_patching import pick_next_ready_task
from unigov.ingest import ingest_path
from unigov.invariants import apply_topological_phase_locks
from unigov.reconciler import reconcile_orphan_files, reconcile_project
from unigov.reconciler_discovery import find_candidate_files


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(db, "AG_DIR", tmp_path / ".antigravity")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / ".antigravity" / "state.db")
    monkeypatch.setattr(db, "GLOBAL_UNIGOV_DIR", tmp_path / ".global_unigov")
    monkeypatch.setattr(db, "REGISTRY_FILE", tmp_path / ".global_unigov" / "registry.json")
    monkeypatch.setattr(ecosystem, "GLOBAL_AG_DIR", tmp_path / ".global_ag")
    monkeypatch.setattr(ecosystem, "ECOSYSTEM_DB_PATH", tmp_path / ".global_ag" / "ecosystem.db")

    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@unicore.local"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "UniCore Test"], cwd=tmp_path, check=True)

    conn = db.get_db(require_init=False)
    db.init_schema(conn)
    with conn:
        conn.execute(
            "INSERT INTO project_vision (id, project_name, core_objective, hard_constraints_json) VALUES (1, ?, ?, ?)",
            ("UniDesign", "P7 Hardening", json.dumps(["Offline-first"])),
        )
    return tmp_path, conn


def test_pick_next_ready_task_claims_leases_checkpoints_and_recovers_orphans(workspace) -> None:
    ws, conn = workspace
    (ws / "src").mkdir()
    (ws / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")

    with conn:
        # Simulate an orphaned unleased IN_PROGRESS task from prior buggy `unigov next`
        conn.execute(
            """
            INSERT INTO tasks (task_id, parent_id, level, layer, title, description, target_files_json, status)
            VALUES ('T-ORPHAN', NULL, 'TASK', 'LAYER_1_DOMAIN', 'Orphaned Task', 'Desc', '["src/a.py"]', 'IN_PROGRESS')
            """
        )
        conn.execute(
            """
            INSERT INTO tasks (task_id, parent_id, level, layer, title, description, target_files_json, status)
            VALUES ('T-NEXT', NULL, 'TASK', 'LAYER_1_DOMAIN', 'Second Task', 'Desc', '[]', 'READY')
            """
        )

    # First call recovers T-ORPHAN -> READY and claims+checkpoints the first READY task
    pick_next_ready_task()
    row1 = conn.execute("SELECT * FROM tasks WHERE task_id = 'T-ORPHAN'").fetchone()
    assert row1["status"] == "IN_PROGRESS"
    assert row1["claimed_by"] == "executor"
    assert row1["lease_expires_at"] is not None
    assert row1["active_checkpoint_id"] is not None
    assert row1["active_checkpoint_id"].startswith("ag-chk-T-ORPHAN-")

    # Second call still surfaces T-NEXT (which is READY) and claims+checkpoints it too
    pick_next_ready_task()
    row2 = conn.execute("SELECT * FROM tasks WHERE task_id = 'T-NEXT'").fetchone()
    assert row2["status"] == "IN_PROGRESS"
    assert row2["claimed_by"] == "executor"
    assert row2["lease_expires_at"] is not None
    assert row2["active_checkpoint_id"] is not None
    assert row2["active_checkpoint_id"].startswith("ag-chk-T-NEXT-")


def test_topological_phase_locks_scoped_by_parent_and_dependencies(workspace) -> None:
    _, conn = workspace
    with conn:
        # Unrelated milestone P1.0 with incomplete L1 task
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, layer, title, description, status) VALUES ('P1.0', NULL, 'MILESTONE', 'LAYER_1_DOMAIN', 'M1', '', 'IN_PROGRESS')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, layer, title, description, status) VALUES ('P1.0-01', 'P1.0', 'TASK', 'LAYER_1_DOMAIN', 'M1 Domain', '', 'IN_PROGRESS')"
        )

        # P7.0 milestone with L4 security task (0 deps), L1 sibling, L3 UI task (0 deps), and L4 task with explicit dep
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, layer, title, description, status) VALUES ('P7.0', NULL, 'MILESTONE', 'LAYER_1_DOMAIN', 'P7', '', 'READY')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, layer, title, description, status) VALUES ('P7.0-01', 'P7.0', 'TASK', 'LAYER_4_SECURITY', 'Security Audit', '', 'READY')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, layer, title, description, status) VALUES ('P7.0-02', 'P7.0', 'TASK', 'LAYER_1_DOMAIN', 'P7 Domain', '', 'READY')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, layer, title, description, status) VALUES ('P7.0-UI', 'P7.0', 'TASK', 'LAYER_3_SURFACES', 'P7 UI', '', 'READY')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, layer, title, description, status, failure_reason) VALUES ('P7.0-DEP', 'P7.0', 'TASK', 'LAYER_4_SECURITY', 'P7 Dep Sec', '', 'BLOCKED', 'TOPOLOGICAL_PHASE_LOCK')"
        )
        conn.execute(
            "INSERT INTO task_dependencies (task_id, depends_on_task_id) VALUES ('P7.0-DEP', 'P7.0-02')"
        )

    blocked, unlocked = apply_topological_phase_locks(conn)
    assert unlocked == 0
    # P7.0-01 (LAYER_4_SECURITY, 0 deps) MUST remain READY despite P1.0-01 and P7.0-02
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'P7.0-01'").fetchone()["status"] == "READY"
    # P7.0-UI (LAYER_3_SURFACES in P7.0) is blocked by same-parent P7.0-02
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'P7.0-UI'").fetchone()["status"] == "BLOCKED"
    assert blocked == 1

    # Complete P7.0-02 while P1.0-01 remains IN_PROGRESS
    with conn:
        conn.execute("UPDATE tasks SET status = 'COMPLETED' WHERE task_id = 'P7.0-02'")

    blocked2, unlocked2 = apply_topological_phase_locks(conn)
    assert blocked2 == 0
    assert unlocked2 == 2
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'P7.0-UI'").fetchone()["status"] == "READY"
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'P7.0-DEP'").fetchone()["status"] == "READY"


def test_ingest_defaults_no_reconcile_and_pruned_walk(workspace, monkeypatch: pytest.MonkeyPatch) -> None:
    ws, conn = workspace

    # 1. Verify default reconcile=False on both ingest_path and CLI ingest
    assert inspect.signature(ingest_path).parameters["auto_reconcile"].default is False
    assert inspect.signature(cli_ingest).parameters["reconcile"].default.default is False

    # 2. Verify ingest_path(offline=True) does not invoke reconcile_project by default
    called = {"reconcile": 0}
    monkeypatch.setattr(
        "unigov.reconciler.reconcile_project",
        lambda *args, **kwargs: called.__setitem__("reconcile", called["reconcile"] + 1),
    )
    doc = ws / "PLAN.md"
    doc.write_text("# Plan\n\n## P7.0-01 Security\n- Dependencies: None\n", encoding="utf-8")
    ingest_path(doc, auto_approve=True, offline=True)
    assert called["reconcile"] == 0

    # 3. Verify pruned os.walk skips node_modules and binds real src files
    (ws / "node_modules" / "pkg").mkdir(parents=True)
    (ws / "node_modules" / "pkg" / "index.js").write_text("module.exports = 1;\n", encoding="utf-8")
    (ws / "src").mkdir()
    (ws / "src" / "app.py").write_text("def main():\n    return 1\n", encoding="utf-8")

    bound = reconcile_orphan_files(conn, root_dir=ws, timeout_seconds=10.0)
    assert "src/app.py" in bound
    assert not any("node_modules" in p for p in bound)

    # 4. Verify find_candidate_files prunes IGNORED_DIRS and handles timeout cleanly
    cands = find_candidate_files(ws, [], "app", "main entry", timeout_seconds=5.0)
    assert all("node_modules" not in c.as_posix() for c in cands)

    # 5. Verify reconcile_project completes cleanly with bounded timeout
    summary = reconcile_project(conn, root_dir=ws, auto_apply=True, reconcile_orphans=False, timeout_seconds=5.0)
    assert summary.total_tasks >= 0
