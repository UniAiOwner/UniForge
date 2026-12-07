"""UG-007 & UG-101..108 tests: authoritative state machine, claims, DAG, reconciler, and MCP."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from unittest import mock

import pytest
from unigov.db import compute_task_revision, init_schema, update_task_metadata
from unigov.mcp import dispatch_mcp_request
from unigov.reconciler import (
    cascade_task_completions,
    reconcile_project,
    recover_workspace_state,
)
from unigov.state_machine import (
    ClaimError,
    DependencyCycleError,
    IllegalTransitionError,
    add_task_dependency,
    claim_task,
    evaluate_and_unlock_dependents,
    recover_stale_claims,
    release_claim,
    rollup_parent_states,
    transition_task,
)


def test_ug101_legacy_schema_migration_preserves_data_and_fk_integrity(tmp_path: Path) -> None:
    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    # Create legacy 7-status tasks table without CLAIMED/RUNNING/CANCELLED
    conn.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE tasks (
            task_id TEXT PRIMARY KEY,
            parent_id TEXT REFERENCES tasks(task_id) ON DELETE CASCADE,
            level TEXT NOT NULL CHECK(level IN ('MILESTONE', 'MODULE', 'TASK')),
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            target_files_json TEXT,
            verify_cmd TEXT,
            status TEXT NOT NULL DEFAULT 'PENDING'
                CHECK(status IN ('PENDING', 'READY', 'IN_PROGRESS', 'VERIFYING', 'COMPLETED', 'FAILED', 'BLOCKED')),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            completed_at DATETIME
        );
        INSERT INTO tasks (task_id, level, title, description, status)
        VALUES ('T-OLD', 'TASK', 'Legacy', 'Desc', 'READY');
    """)
    conn.commit()

    # Running init_schema twice must be idempotent and preserve T-OLD
    init_schema(conn)
    init_schema(conn)
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    row = conn.execute("SELECT task_id, status, state_version FROM tasks WHERE task_id = 'T-OLD'").fetchone()
    assert row["status"] == "READY"
    assert row["state_version"] == 1

    # New CLAIMED status now allowed
    res = claim_task(conn, "T-OLD", agent_id="agent-1")
    assert res["status"] == "CLAIMED"
    conn.close()


def test_ug102_illegal_transitions_and_ug105_stale_evidence_rejected(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "sm.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, verify_cmd, status) "
            "VALUES ('T-1', 'TASK', 'Task 1', 'Desc', 'python -c \"pass\"', 'PENDING')"
        )
        conn.commit()

        with pytest.raises(IllegalTransitionError, match="Illegal transition"):
            transition_task(conn, "T-1", "COMPLETED", actor="rogue", require_evidence=False)

        transition_task(conn, "T-1", "READY", actor="dag", require_evidence=False)
        with pytest.raises(IllegalTransitionError, match="Illegal transition"):
            transition_task(conn, "T-1", "COMPLETED", actor="rogue")

        transition_task(conn, "T-1", "VERIFYING", actor="verifier", require_evidence=False)
        task_row = conn.execute("SELECT * FROM tasks WHERE task_id = 'T-1'").fetchone()
        old_rev = compute_task_revision(task_row)

        conn.execute(
            """
            INSERT INTO verification_runs (
                run_id, task_id, task_revision, command_executed, exit_code,
                status, passed, started_at, finished_at
            ) VALUES ('vr-old', 'T-1', ?, 'python -c pass', 0, 'VERIFICATION_PASSED', 1, 't0', 't1')
            """,
            (old_rev,),
        )
        conn.commit()

        # Mutate task metadata -> revision changes -> stale evidence must be rejected
        update_task_metadata(conn, "T-1", description="Updated spec")
        with pytest.raises(IllegalTransitionError, match="Stale verification evidence"):
            transition_task(conn, "T-1", "COMPLETED", actor="verifier", evidence_run_id="vr-old")
    finally:
        conn.close()


def test_ug103_concurrent_claims_and_stale_lease_recovery(tmp_path: Path) -> None:
    db_path = tmp_path / "concurrent.db"
    c1 = sqlite3.connect(db_path, timeout=5.0)
    c2 = sqlite3.connect(db_path, timeout=5.0)
    c1.row_factory = sqlite3.Row
    c2.row_factory = sqlite3.Row
    init_schema(c1)
    try:
        c1.execute(
            "INSERT INTO tasks (task_id, level, title, description, status) "
            "VALUES ('T-CLAIM', 'TASK', 'Claimable', 'Desc', 'READY')"
        )
        c1.commit()

        res1 = claim_task(c1, "T-CLAIM", agent_id="worker-1", lease_seconds=60)
        assert res1["claimed_by"] == "worker-1"

        with pytest.raises(ClaimError, match="cannot be claimed|already claimed"):
            claim_task(c2, "T-CLAIM", agent_id="worker-2", lease_seconds=60)

        # Unauthorized release by worker-2 rejected
        with pytest.raises(ClaimError, match="Unauthorized claim release"):
            release_claim(c2, "T-CLAIM", actor="worker-2")

        # Simulate expired lease -> recover_stale_claims restores READY
        c1.execute(
            "UPDATE tasks SET lease_expires_at = datetime('now', '-60 seconds') WHERE task_id = 'T-CLAIM'"
        )
        c1.commit()
        recovered = recover_stale_claims(c2, actor="recovery")
        assert len(recovered) == 1
        assert recovered[0]["to_status"] == "READY"
    finally:
        c1.close()
        c2.close()


def test_ug104_dependency_cycle_rejected_and_failed_dep_blocks_unlock(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "dag.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        for tid in ("T1", "T2", "T3"):
            conn.execute(
                "INSERT INTO tasks (task_id, level, title, description, status) VALUES (?, 'TASK', ?, 'D', ?)",
                (tid, tid, "READY" if tid == "T1" else "PENDING"),
            )
        conn.commit()

        add_task_dependency(conn, "T2", "T1")
        add_task_dependency(conn, "T3", "T2")
        with pytest.raises(DependencyCycleError, match="cycle"):
            add_task_dependency(conn, "T1", "T3")

        # Failed T1 must NOT unlock T2
        transition_task(conn, "T1", "IN_PROGRESS", actor="exec", require_evidence=False)
        transition_task(conn, "T1", "FAILED", actor="exec", failure_reason="boom", require_evidence=False)
        unlocked = evaluate_and_unlock_dependents(conn, "T1")
        assert unlocked == []
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T2'").fetchone()["status"] == "PENDING"
    finally:
        conn.close()


def test_ug107_ug108_reconciler_never_manufactures_completion_and_parent_rollup(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "mod.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")

    conn = sqlite3.connect(tmp_path / "rec.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, status) VALUES ('M1', 'MILESTONE', 'M1', 'M1', 'PENDING')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, title, description, target_files_json, verify_cmd, status) "
            "VALUES ('T1', 'M1', 'TASK', 'Hello', 'Implement hello', '[\"mod.py\"]', 'python -c pass', 'READY')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, title, description, status) "
            "VALUES ('T2', 'M1', 'TASK', 'Interrupted', 'Was verifying', 'VERIFYING')"
        )
        conn.commit()

        # Reconciler even with auto_apply=True must NOT mark T1 COMPLETED without verification evidence
        with mock.patch("unigov.reconciler.purge_ghost_files", return_value=[]):
            reconcile_project(conn, root_dir=ws, auto_apply=True, reconcile_orphans=False)
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T1'").fetchone()["status"] == "READY"
        obs = conn.execute(
            "SELECT * FROM audit_logs WHERE task_id = 'T1' AND check_type = 'RECONCILE_OBSERVATION'"
        ).fetchall()
        assert len(obs) >= 1

        # recover_workspace_state recovers interrupted VERIFYING T2 -> FAILED
        rec = recover_workspace_state(conn, actor="reconciler")
        assert "T2" in rec["recovered_verifying"]
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T2'").fetchone()["status"] == "FAILED"

        # Complete T1 with real verification evidence -> M1 must STILL stay incomplete because T2 is FAILED
        transition_task(conn, "T1", "VERIFYING", actor="verifier", require_evidence=False)
        t1_rev = compute_task_revision(conn.execute("SELECT * FROM tasks WHERE task_id = 'T1'").fetchone())
        conn.execute(
            "INSERT INTO verification_runs (run_id, task_id, task_revision, exit_code, status, passed, started_at, finished_at) "
            "VALUES ('vr-1', 'T1', ?, 0, 'VERIFICATION_PASSED', 1, 't0', 't1')",
            (t1_rev,),
        )
        conn.commit()
        transition_task(conn, "T1", "COMPLETED", actor="verifier", evidence_run_id="vr-1")
        rollup_parent_states(conn, "T1")
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'M1'").fetchone()["status"] == "PENDING"

        # Complete T2 with verification evidence -> M1 rolls up to COMPLETED; repeated rollup is idempotent
        transition_task(conn, "T2", "READY", actor="recovery", require_evidence=False)
        transition_task(conn, "T2", "VERIFYING", actor="verifier", require_evidence=False)
        t2_rev = compute_task_revision(conn.execute("SELECT * FROM tasks WHERE task_id = 'T2'").fetchone())
        conn.execute(
            "INSERT INTO verification_runs (run_id, task_id, task_revision, exit_code, status, passed, started_at, finished_at) "
            "VALUES ('vr-2', 'T2', ?, 0, 'VERIFICATION_PASSED', 1, 't0', 't1')",
            (t2_rev,),
        )
        conn.commit()
        transition_task(conn, "T2", "COMPLETED", actor="verifier", evidence_run_id="vr-2")
        cascade_task_completions(conn)
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'M1'").fetchone()["status"] == "COMPLETED"
        assert rollup_parent_states(conn, "T2") == []
    finally:
        conn.close()


def test_ug007_ug108_mcp_lifecycle_enforces_state_machine_and_audit_rollback(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    (proj / ".unigov").mkdir(parents=True)
    conn = sqlite3.connect(proj / ".unigov" / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    conn.execute(
        "INSERT INTO project_vision (id, project_name, core_objective, hard_constraints_json) "
        "VALUES (1, 'UniForge', 'Gov', '[]')"
    )
    conn.execute(
        "INSERT INTO tasks (task_id, level, title, description, status) "
        "VALUES ('T-MCP', 'TASK', 'MCP Task', 'Desc', 'READY')"
    )
    conn.commit()

    # 1. Audit persistence failure must roll back state transition (UG-007)
    conn.execute("""
        CREATE TRIGGER block_audit_insert
        BEFORE INSERT ON audit_logs
        BEGIN
            SELECT RAISE(ABORT, 'audit write failed');
        END;
    """)
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError, match="audit write failed"):
        transition_task(conn, "T-MCP", "IN_PROGRESS", actor="exec", require_evidence=False)
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-MCP'").fetchone()["status"] == "READY"
    conn.execute("DROP TRIGGER block_audit_insert")
    conn.commit()
    conn.close()

    # 2. MCP claim + bypass attempt (COMPLETED without verification evidence rejected)
    claim_resp = dispatch_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "unigov_claim_task",
                "arguments": {"project_path": str(proj), "task_id": "T-MCP", "agent_id": "mcp-agent"},
            },
        }
    )
    claim_payload = json.loads(claim_resp["result"]["content"][0]["text"])
    assert claim_payload["status"] == "CLAIMED"

    bypass_resp = dispatch_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "unigov_transition_task",
                "arguments": {
                    "project_path": str(proj),
                    "task_id": "T-MCP",
                    "to_status": "COMPLETED",
                    "actor": "mcp-agent",
                },
            },
        }
    )
    assert bypass_resp.get("isError") is True
    assert "Illegal transition" in bypass_resp["result"]["content"][0]["text"]
