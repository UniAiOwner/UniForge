"""
Phase 3 Memory Intelligence Tests (UM2-20 .. UM2-24 & Cryptographic V-07 / B11)
==============================================================================
"""

import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from unimemory.db import get_db_connection, init_db
from unimemory.engine import UniMemoryEngine
from unimemory.exceptions import (
    DatabaseMigrationError,
    ProceduralAuthorizationError,
    WorkingMemoryCapacityError,
)
from unimemory.procedural import ProceduralMemoryManager, sign_approval_credential


def test_procedural_memory_authority_and_human_approval_gate(tmp_path: Path):
    secret = "super-strong-test-hmac-secret-key"
    with UniMemoryEngine(db_path=tmp_path / "p3_proc.db") as eng:
        proc = ProceduralMemoryManager(
            eng.conn,
            authorized_approvers={"shoeb_ahmad"},
            approval_secret=secret,
        )
        inv = proc.register_invariant(
            category="security",
            title="Never bypass Beacon",
            rule_text="All writes must pass Beacon drift check.",
            project_scope="UniForge",
            impact_level="HIGH",
        )
        assert inv.status == "PENDING_APPROVAL"
        assert proc.list_invariants(project_scope="UniForge", status="ACTIVE") == []

        nonce = "nonce-001"
        token = sign_approval_credential(secret, rule_id=inv.rule_id, approver_id="shoeb_ahmad", nonce=nonce)
        approved = proc.approve_invariant(
            inv.rule_id,
            approved_by="shoeb_ahmad",
            approval_token=token,
            nonce=nonce,
            provenance="cli_founder_signoff",
        )
        assert approved is not None
        assert approved.status == "ACTIVE"
        assert approved.authority == "human"
        assert approved.approved_by == "shoeb_ahmad"
        assert len(proc.list_invariants(project_scope="UniForge", status="ACTIVE")) == 1

        audit = proc.get_approval_audit_log(inv.rule_id)
        assert len(audit) == 1
        assert audit[0]["approver_id"] == "shoeb_ahmad"
        assert audit[0]["auth_source"] == "hmac_sha256_credential"
        assert audit[0]["provenance"] == "cli_founder_signoff"


def test_procedural_fail_closed_forged_invalid_revoked_and_replay_attacks(tmp_path: Path):
    secret = "test-secret-for-adversarial-suite"
    with UniMemoryEngine(db_path=tmp_path / "p3_adv.db") as eng:
        # 1. Fail closed when no approval secret / policy is configured
        unconfigured = eng.procedural
        inv0 = unconfigured.register_invariant(
            category="sec",
            title="Fail Closed",
            rule_text="No default approvers allowed.",
            impact_level="HIGH",
        )
        with pytest.raises(ProceduralAuthorizationError):
            unconfigured.approve_invariant(inv0.rule_id, approved_by="shoeb_ahmad", approval_token="any", nonce="n0")
        assert unconfigured.get_invariant(inv0.rule_id).status == "PENDING_APPROVAL"

        proc = ProceduralMemoryManager(
            eng.conn,
            authorized_approvers={"shoeb_ahmad"},
            approval_secret=secret,
        )

        # 2. register_invariant(approved_by=...) bypass is blocked
        with pytest.raises(ProceduralAuthorizationError):
            proc.register_invariant(
                category="sec",
                title="Bypass",
                rule_text="Attempt bypass",
                impact_level="HIGH",
                approved_by="shoeb_ahmad",
            )

        inv = proc.register_invariant(
            category="sec",
            title="Real Guard",
            rule_text="Requires signed credential.",
            impact_level="HIGH",
        )

        # 3. Missing token / missing nonce
        with pytest.raises(ProceduralAuthorizationError):
            proc.approve_invariant(inv.rule_id, approved_by="shoeb_ahmad")
        with pytest.raises(ProceduralAuthorizationError):
            proc.approve_invariant(inv.rule_id, approved_by="shoeb_ahmad", approval_token="abc")

        # 4. Invalid signature / forged username
        bad_tok = sign_approval_credential("wrong-secret", rule_id=inv.rule_id, approver_id="shoeb_ahmad", nonce="n1")
        with pytest.raises(ProceduralAuthorizationError):
            proc.approve_invariant(inv.rule_id, approved_by="shoeb_ahmad", approval_token=bad_tok, nonce="n1")

        # 5. Valid signature for unauthorized identity
        unauth_tok = sign_approval_credential(secret, rule_id=inv.rule_id, approver_id="rogue_agent", nonce="n2")
        with pytest.raises(ProceduralAuthorizationError):
            proc.approve_invariant(inv.rule_id, approved_by="rogue_agent", approval_token=unauth_tok, nonce="n2")

        # Verify invariant & FTS5 remained untouched after all failed attempts
        assert proc.get_invariant(inv.rule_id).status == "PENDING_APPROVAL"
        fts_cnt = eng.conn.execute("SELECT count(*) FROM memory_fts WHERE doc_id = ?", (inv.rule_id,)).fetchone()[0]
        assert fts_cnt == 0

        # 6. Revoked approver is denied even with valid cryptographic token
        proc.revoke_approver("shoeb_ahmad", reason="key_rotation")
        revoked_tok = sign_approval_credential(secret, rule_id=inv.rule_id, approver_id="shoeb_ahmad", nonce="n3")
        with pytest.raises(ProceduralAuthorizationError):
            proc.approve_invariant(inv.rule_id, approved_by="shoeb_ahmad", approval_token=revoked_tok, nonce="n3")

        # 7. Fresh authorized approver succeeds once, then replay is blocked
        proc2 = ProceduralMemoryManager(
            eng.conn,
            authorized_approvers={"founder_ops"},
            approval_secret=secret,
        )
        ok_tok = sign_approval_credential(secret, rule_id=inv.rule_id, approver_id="founder_ops", nonce="n4")
        proc2.approve_invariant(inv.rule_id, approved_by="founder_ops", approval_token=ok_tok, nonce="n4")
        assert proc2.get_invariant(inv.rule_id).status == "ACTIVE"

        # Replay on another invariant with same nonce 'n4' must fail
        inv2 = proc2.register_invariant(category="sec", title="Second", rule_text="Rule 2", impact_level="HIGH")
        with pytest.raises(ProceduralAuthorizationError):
            proc2.approve_invariant(inv2.rule_id, approved_by="founder_ops", approval_token=ok_tok, nonce="n4")


def test_procedural_audit_immutability_and_concurrent_approval_atomicity(tmp_path: Path):
    secret = "concurrent-secret-key"
    db_file = tmp_path / "p3_conc_audit.db"
    with UniMemoryEngine(db_path=db_file) as eng:
        proc = ProceduralMemoryManager(eng.conn, authorized_approvers={"founder"}, approval_secret=secret)
        inv = proc.register_invariant(category="sec", title="Atomic Rule", rule_text="Only one approval.", impact_level="HIGH")
        rule_id = inv.rule_id

    # Concurrent approval race across 4 threads with distinct nonces -> strictly 1 succeeds
    def _race_approve(idx: int) -> str:
        c = get_db_connection(db_file)
        try:
            p = ProceduralMemoryManager(c, authorized_approvers={"founder"}, approval_secret=secret)
            nonce = f"race_nonce_{idx}"
            tok = sign_approval_credential(secret, rule_id=rule_id, approver_id="founder", nonce=nonce)
            p.approve_invariant(rule_id, approved_by="founder", approval_token=tok, nonce=nonce)
            return "OK"
        except (ProceduralAuthorizationError, sqlite3.Error) as exc:
            return f"ERR:{type(exc).__name__}"
        finally:
            c.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(_race_approve, range(4)))

    assert outcomes.count("OK") == 1
    assert len([o for o in outcomes if o.startswith("ERR:")]) == 3

    # Verify audit immutability triggers block UPDATE and DELETE
    ro_rw = init_db(db_file)
    try:
        audit_rows = ro_rw.execute("SELECT * FROM procedural_approval_audit WHERE rule_id = ?", (rule_id,)).fetchall()
        assert len(audit_rows) == 1
        with pytest.raises(sqlite3.DatabaseError, match="immutable"):
            ro_rw.execute("UPDATE procedural_approval_audit SET approver_id = 'attacker' WHERE rule_id = ?", (rule_id,))
        with pytest.raises(sqlite3.DatabaseError, match="immutable"):
            ro_rw.execute("DELETE FROM procedural_approval_audit WHERE rule_id = ?", (rule_id,))
    finally:
        ro_rw.close()


def test_concurrent_approval_vs_revocation_consistency(tmp_path: Path):
    secret = "conc-rev-secret"
    db_file = tmp_path / "p3_conc_rev.db"
    with UniMemoryEngine(db_path=db_file) as eng:
        proc = ProceduralMemoryManager(eng.conn, authorized_approvers={"founder"}, approval_secret=secret)
        inv = proc.register_invariant(category="sec", title="Revoke Race", rule_text="Must respect revocation.", impact_level="HIGH")
        inv_after = proc.register_invariant(category="sec", title="After Revoke", rule_text="Must fail post-revoke.", impact_level="HIGH")
        rule_id = inv.rule_id
        rule_after_id = inv_after.rule_id

    barrier = threading.Barrier(2)

    def _approve() -> str:
        c = get_db_connection(db_file)
        try:
            p = ProceduralMemoryManager(c, authorized_approvers={"founder"}, approval_secret=secret)
            tok = sign_approval_credential(secret, rule_id=rule_id, approver_id="founder", nonce="rev_race_n1")
            barrier.wait(timeout=5.0)
            p.approve_invariant(rule_id, approved_by="founder", approval_token=tok, nonce="rev_race_n1")
            return "APPROVED"
        except (ProceduralAuthorizationError, sqlite3.Error) as exc:
            return f"DENIED:{type(exc).__name__}"
        finally:
            c.close()

    def _revoke() -> str:
        c = get_db_connection(db_file)
        try:
            p = ProceduralMemoryManager(c, authorized_approvers={"founder"}, approval_secret=secret)
            barrier.wait(timeout=5.0)
            p.revoke_approver("founder", reason="concurrent_compromise")
            return "REVOKED"
        finally:
            c.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_app = pool.submit(_approve)
        fut_rev = pool.submit(_revoke)
        app_res = fut_app.result(timeout=10.0)
        rev_res = fut_rev.result(timeout=10.0)

    assert rev_res == "REVOKED"

    # Check strict state consistency + post-revocation denial
    check_conn = init_db(db_file)
    try:
        inv_row = check_conn.execute("SELECT status FROM procedural_invariants WHERE rule_id = ?", (rule_id,)).fetchone()
        audit_cnt = check_conn.execute("SELECT count(*) FROM procedural_approval_audit WHERE rule_id = ?", (rule_id,)).fetchone()[0]
        fts_cnt = check_conn.execute("SELECT count(*) FROM memory_fts WHERE doc_id = ?", (rule_id,)).fetchone()[0]

        if app_res == "APPROVED":
            assert inv_row["status"] == "ACTIVE"
            assert audit_cnt == 1
            assert fts_cnt == 1
        else:
            assert app_res.startswith("DENIED:")
            assert inv_row["status"] == "PENDING_APPROVAL"
            assert audit_cnt == 0
            assert fts_cnt == 0

        # Once revocation has taken effect, ANY subsequent approval MUST fail with zero side effects
        p_after = ProceduralMemoryManager(check_conn, authorized_approvers={"founder"}, approval_secret=secret)
        tok_after = sign_approval_credential(secret, rule_id=rule_after_id, approver_id="founder", nonce="rev_race_n2")
        with pytest.raises(ProceduralAuthorizationError):
            p_after.approve_invariant(rule_after_id, approved_by="founder", approval_token=tok_after, nonce="rev_race_n2")
        assert check_conn.execute("SELECT status FROM procedural_invariants WHERE rule_id = ?", (rule_after_id,)).fetchone()["status"] == "PENDING_APPROVAL"
        assert check_conn.execute("SELECT count(*) FROM procedural_approval_audit WHERE rule_id = ?", (rule_after_id,)).fetchone()[0] == 0
        assert check_conn.execute("SELECT count(*) FROM memory_fts WHERE doc_id = ?", (rule_after_id,)).fetchone()[0] == 0
    finally:
        check_conn.close()


def test_migration_v5_failure_rollback(tmp_path: Path):
    from unimemory.db import MIGRATIONS, get_schema_version, run_migrations

    db_file = tmp_path / "mig_v5_rb.db"
    conn = get_db_connection(db_file)
    # Apply only v1..v4 manually by temporarily monkeypatching or testing failed migration rollback
    try:
        # Run all migrations first, then simulate failed v99 migration rollback
        expected_ver = MIGRATIONS[-1][0]
        run_migrations(conn)
        assert get_schema_version(conn) == expected_ver

        def _broken_mig(c: sqlite3.Connection) -> None:
            c.execute("CREATE TABLE temp_partial (x INT);")
            raise RuntimeError("simulated migration crash")

        MIGRATIONS.append((99, "broken_test_mig", _broken_mig))
        try:
            with pytest.raises(DatabaseMigrationError):
                run_migrations(conn)
            assert get_schema_version(conn) == expected_ver
            partial = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='temp_partial'").fetchone()
            assert partial is None
        finally:
            MIGRATIONS.pop()
    finally:
        conn.close()


def test_episodic_status_validation_recurrence_and_idempotent_consolidation(tmp_path: Path):
    with UniMemoryEngine(db_path=tmp_path / "p3_ep.db") as eng:
        with pytest.raises(ValueError):
            eng.record_episode("proj", "bad", [], [], "lesson", status="UNKNOWN_STATUS")

        eng.record_episode("proj", "Build APK", ["gradle"], ["OOM error"], "Increase heap to 4g", status="FAILED")
        eng.record_episode("proj", "Build APK", ["gradle"], ["OOM error"], "Increase heap to 4g", status="FAILED")

        clusters = eng.episodic.get_recurrence_clusters(project="proj", min_count=2)
        assert len(clusters) == 1
        assert clusters[0]["occurrence_count"] == 2

        c1 = eng.consolidate_recurring_episodes(project="proj", min_recurrence=2, impact_level="HIGH")
        assert c1["promoted"] == 1
        c2 = eng.consolidate_recurring_episodes(project="proj", min_recurrence=2, impact_level="HIGH")
        assert c2["promoted"] == 0
        assert c2["skipped_idempotent"] == 1


def test_working_memory_composite_scope_eviction_and_pinned_rollback_integrity(tmp_path: Path):
    with UniMemoryEngine(db_path=tmp_path / "p3_wm.db") as eng:
        eng.working.set("current_task", "task_a", project_scope="proj_a")
        eng.working.set("current_task", "task_b", project_scope="proj_b")
        assert eng.working.get("current_task", project_scope="proj_a").value_json == "task_a"
        assert eng.working.get("current_task", project_scope="proj_b").value_json == "task_b"

        eng.working.set("pinned_key", "keep_me", project_scope="evict_scope", memory_class="PINNED", priority=1, max_items_per_scope=2)
        eng.working.set("low_key", "drop_me", project_scope="evict_scope", priority=1, max_items_per_scope=2)
        eng.working.set("high_key", "keep_high", project_scope="evict_scope", priority=3, max_items_per_scope=2)
        assert eng.working.get("pinned_key", project_scope="evict_scope") is not None
        assert eng.working.get("low_key", project_scope="evict_scope") is None

        # B11: PINNED overflow rolls back working_context AND memory_fts cleanly
        eng.working.set("p1", "v1", project_scope="pin_cap", memory_class="PINNED", max_items_per_scope=2)
        eng.working.set("p2", "v2", project_scope="pin_cap", memory_class="PINNED", max_items_per_scope=2)
        with pytest.raises(WorkingMemoryCapacityError):
            eng.working.set("p3", "v3", project_scope="pin_cap", memory_class="PINNED", max_items_per_scope=2)

        rows = eng.conn.execute(
            "SELECT key, value_json FROM working_context WHERE project_scope='pin_cap' ORDER BY key"
        ).fetchall()
        assert [(r["key"], r["value_json"]) for r in rows] == [("p1", "v1"), ("p2", "v2")]
        fts_p3 = eng.conn.execute(
            "SELECT count(*) FROM memory_fts WHERE doc_id = 'pin_cap:p3'"
        ).fetchone()[0]
        assert fts_p3 == 0

        # Expiry + low-confidence fact decay
        eng.working.set("expired_key", "old", project_scope="decay_scope", ttl_hours=-1)
        eng.store_fact("Temp", "has", "Noise", confidence=0.05)
        dec = eng.apply_retention_and_decay()
        assert dec["expired_working_purged"] >= 1
        assert dec["low_confidence_facts_retired"] >= 1
