"""
UPIS Phase 7 Production Readiness, Trust Operations & Reliability Certification Suite.

Covers Stages B, C, D, E, F, H, and operational workflows A-H without mutating
real workspace governance DBs, global brain memory, or enabling production KMS/global sharing.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner

from unibus import UniBus
from unimemory.db import backup_database, restore_database, run_integrity_diagnostics
from unimemory.engine import UniMemoryEngine
from unimemory.project_intelligence.adapters import UniBusAdapter
from unimemory.project_intelligence.cli import upis_app
from unimemory.project_intelligence.event_security import (
    EventSecurityProcessor,
    ExternalKmsKeyProvider,
    InMemoryKeyProvider,
    KeyProviderUnavailableError,
    LocalFileKeyProvider,
    inspect_provider_health,
    inspect_provider_keys,
    sign_event_envelope,
)
from unimemory.project_intelligence.global_intelligence import GlobalGovernanceError
from unimemory.project_intelligence.proposals import KnowledgeProposalManager
from unimemory.project_intelligence.registry import ProjectRegistry
from uniwatch.watcher import audit_file


def _tree_sha256(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _create_test_governance_db(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE governance_human_approvals (
                approval_request_id TEXT PRIMARY KEY, operation_id TEXT NOT NULL,
                operation_type TEXT NOT NULL, scope_hash TEXT NOT NULL, scope_json TEXT NOT NULL,
                human_status TEXT NOT NULL, approver_id TEXT, approver_role TEXT,
                credential_id TEXT, key_id TEXT, authentication_method TEXT,
                credential_sha256 TEXT, expires_at TEXT, revoked_at TEXT
            );
            CREATE TABLE governance_consumed_nonces (
                nonce TEXT PRIMARY KEY, credential_id TEXT UNIQUE, approval_request_id TEXT
            );
            CREATE TABLE governance_revoked_keys (
                key_id TEXT PRIMARY KEY, principal_id TEXT, reason TEXT, revoked_at TEXT
            );
            """
        )


def _record_test_governance_approval(
    path: Path,
    layer,
    *,
    request_id: str,
    scope: dict[str, str],
    operation_type: str,
    actor_id: str = "shoeb",
    actor_role: str = "founder",
) -> None:
    operation_id = layer.aggregate_approval_operation_id(scope, operation_type=operation_type)
    canonical_scope = json.dumps(scope, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    scope_hash = hashlib.sha256(f"{operation_id}|{canonical_scope}".encode("utf-8")).hexdigest()
    credential_id = f"credential-{request_id}"
    with sqlite3.connect(path) as conn:
        conn.execute(
            """INSERT INTO governance_human_approvals (
                approval_request_id, operation_id, operation_type, scope_hash, scope_json,
                human_status, approver_id, approver_role, credential_id, key_id,
                authentication_method, credential_sha256, expires_at, revoked_at
            ) VALUES (?, ?, ?, ?, ?, 'HUMAN_APPROVED', ?, ?, ?, 'test-key',
                      'ed25519_tty_pkcs8', ?, ?, NULL)""",
            (
                request_id, operation_id, operation_type, scope_hash, canonical_scope,
                actor_id, actor_role, credential_id, "c" * 64,
                (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            ),
        )
        conn.execute(
            "INSERT INTO governance_consumed_nonces (nonce, credential_id, approval_request_id) VALUES (?, ?, ?)",
            (f"nonce-{request_id}", credential_id, request_id),
        )


def test_p7_key_lifecycle_kms_outage_and_rotation(tmp_path: Path) -> None:
    storage = tmp_path / ".uniforge"
    proj_dir = tmp_path / "proj_kms"
    proj_dir.mkdir(parents=True)
    (proj_dir / "SPEC.md").write_text("---\ntitle: Core\nstatus: APPROVED\n---\n# Core\n", encoding="utf-8")

    reg = ProjectRegistry(storage)
    reg.register_project("proj_kms", proj_dir, project_name="Project KMS")
    eng = reg.open_project_engine("proj_kms")
    try:
        km = InMemoryKeyProvider()
        # 1. CREATED key cannot sign or verify live events
        created_rec = km.register_ed25519_keypair(
            key_id="ed-verify-v1",
            source_module="univerify",
            lifecycle_state="CREATED",
        )
        with pytest.raises(ValueError, match="not ACTIVE"):
            sign_event_envelope(
                event_type="verify.passed",
                source_module="univerify",
                source_instance="uv-1",
                project_id="proj_kms",
                payload={"verification_id": "v1", "decision_status": "PASSED"},
                key_record=created_rec,
            )

        # Promote CREATED -> ACTIVE and sign event #1
        km.transition_key_state("ed-verify-v1", "ACTIVE")
        active_v1 = km.get_key("ed-verify-v1")
        assert active_v1 is not None
        env1 = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="proj_kms",
            sequence_number=1,
            payload={"verification_id": "v1", "decision_status": "PASSED"},
            key_record=active_v1,
        )

        # Stage replacement key v2 and begin rotation overlap (v1 -> ROTATION_PENDING, v2 -> ACTIVE)
        km.register_ed25519_keypair(
            key_id="ed-verify-v2",
            source_module="univerify",
            lifecycle_state="CREATED",
        )
        old_meta, new_meta = km.begin_rotation("ed-verify-v1", "ed-verify-v2")
        assert old_meta.lifecycle_state == "ROTATION_PENDING"
        assert old_meta.rotated_to_key_id == "ed-verify-v2"
        assert new_meta.lifecycle_state == "ACTIVE"

        # Old ROTATION_PENDING key can no longer sign new envelopes, but in-flight env1 still verifies
        v1_pending = km.get_key("ed-verify-v1")
        assert v1_pending is not None and v1_pending.signing_material is None
        with pytest.raises(ValueError, match="not ACTIVE"):
            sign_event_envelope(
                event_type="verify.passed",
                source_module="univerify",
                source_instance="uv-1",
                project_id="proj_kms",
                payload={"verification_id": "v1b", "decision_status": "PASSED"},
                key_record=v1_pending,
            )

        proc = EventSecurityProcessor(eng.conn, km, authorized_projects={"proj_kms"}, max_retries=2)
        res1 = proc.process_event(env1)
        assert res1.status == "PROCESSED"

        # New ACTIVE key v2 signs env2 cleanly
        active_v2 = km.get_key("ed-verify-v2")
        assert active_v2 is not None
        env2 = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="proj_kms",
            sequence_number=2,
            payload={"verification_id": "v2", "decision_status": "PASSED"},
            key_record=active_v2,
        )
        assert proc.process_event(env2).status == "PROCESSED"

        # Complete rotation: v1 -> ROTATED; new event signed earlier with v1 now fails closed as KEY_ROTATED
        env1_late = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="proj_kms",
            sequence_number=3,
            payload={"verification_id": "v3", "decision_status": "PASSED"},
            key_record=active_v1,
        )
        rot_meta = km.complete_rotation("ed-verify-v1")
        assert rot_meta.lifecycle_state == "ROTATED"
        res_rot = proc.process_event(env1_late)
        assert res_rot.status == "INVALID_SIGNATURE"
        assert res_rot.error_code == "KEY_ROTATED"

        # Zero secret exposure in provider metadata/health
        health = inspect_provider_health(km)
        assert health.status == "HEALTHY"
        assert health.active_keys == 1 and health.rotated_keys == 1
        meta_dump = json.dumps([asdict(m) for m in inspect_provider_keys(km)])
        assert "PRIVATE KEY" not in meta_dump
        assert "verify_material" not in meta_dump

        # LocalFileKeyProvider strict file permissions & Ed25519 split files
        keys_dir = tmp_path / "keys"
        keys_dir.mkdir(mode=0o700)
        bad_file = keys_dir / "world.key"
        bad_file.write_bytes(b"supersecret_hmac_key_material_0123456789")
        os.chmod(bad_file, 0o644)
        lfp = LocalFileKeyProvider(keys_dir)
        if sys.platform != "win32":
            with pytest.raises(ValueError, match="0600"):
                lfp.load_hmac_key_file(key_id="bad-hmac", source_module="uniexec", filename="world.key")
            link_path = keys_dir / "link.key"
            link_path.symlink_to(bad_file)
            with pytest.raises(ValueError, match="symlink"):
                lfp.load_hmac_key_file(key_id="link-hmac", source_module="uniexec", filename="link.key")

        good_priv = keys_dir / "ed_priv.pem"
        good_pub = keys_dir / "ed_pub.pem"
        assert active_v2.signing_material is not None
        good_priv.write_bytes(active_v2.signing_material)
        good_pub.write_bytes(active_v2.verify_material)
        os.chmod(good_priv, stat.S_IRUSR | stat.S_IWUSR)
        os.chmod(good_pub, 0o644)
        loaded_ed = lfp.load_ed25519_key_files(
            key_id="file-ed-v2",
            source_module="univerify",
            public_filename="ed_pub.pem",
            private_filename="ed_priv.pem",
        )
        assert loaded_ed.algorithm == "Ed25519"
        assert lfp.provider_health().active_keys == 1

        # ExternalKmsKeyProvider unprovisioned & transient outage MUST fail closed (never accept unsigned)
        unprov_kms = ExternalKmsKeyProvider()
        assert unprov_kms.provider_health().status == "UNPROVISIONED"
        assert unprov_kms.provider_health().available is False

        kms_online = {"up": False}

        def _kms_resolve(kid: str):
            if not kms_online["up"]:
                raise KeyProviderUnavailableError("HSM socket timeout")
            return km.get_key(kid)

        flaky_kms = ExternalKmsKeyProvider(backend_name="mock-hsm", resolver=_kms_resolve)
        kms_proc = EventSecurityProcessor(eng.conn, flaky_kms, authorized_projects={"proj_kms"}, max_retries=2)
        outage_env = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="proj_kms",
            sequence_number=10,
            payload={"verification_id": "v10", "decision_status": "PASSED"},
            key_record=active_v2,
        )
        r_out1 = kms_proc.process_event(outage_env)
        assert r_out1.status == "RETRY_PENDING"
        assert r_out1.authenticated is False
        assert r_out1.error_code == "KEY_PROVIDER_UNAVAILABLE"

        r_out2 = kms_proc.process_event(outage_env)
        assert r_out2.status == "PROCESSING_FAILED"
        assert r_out2.authenticated is False

        # Once external KMS returns healthy, safe_replay_event recovers it cleanly through full crypto gate
        kms_online["up"] = True
        recovered = kms_proc.safe_replay_event(outage_env.event_id, handler=lambda e: "prop-recovered")
        assert recovered.status == "PROCESSED"
        assert recovered.authenticated is True
        assert recovered.proposal_id == "prop-recovered"
    finally:
        eng.close()


def test_p7_global_intelligence_privacy_reidentification_and_resilience(tmp_path: Path) -> None:
    storage = tmp_path / ".uniforge"
    reg = ProjectRegistry(storage)
    for pid, pname in [
        ("alpha_pay_service", "Alpha Pay Service"),
        ("beta_core", "Beta Core"),
        ("gamma_core", "Gamma Core"),
    ]:
        d = tmp_path / pid
        d.mkdir(parents=True)
        (d / "PLAN.md").write_text("---\ntitle: Svc\nstatus: APPROVED\n---\n# Service\n", encoding="utf-8")
        reg.register_project(pid, d, project_name=pname)

    gl = reg.get_global_intelligence(min_contributors=3)
    governance_db = tmp_path / ".unigov" / "state.db"
    _create_test_governance_db(governance_db)
    # Deny-by-default blocks unregistered/unauthorized submissions
    with pytest.raises(GlobalGovernanceError, match="deny-by-default"):
        gl.submit_candidate(
            project_id="alpha_pay_service",
            category="ARCHITECTURAL_PATTERN",
            title="Circuit Breaker State Pattern",
            description="Isolate retry storms cleanly across worker tasks with bounded state transitions.",
        )

    for pid in ("alpha_pay_service", "beta_core", "gamma_core"):
        scope = gl.project_sharing_scope(pid, decision="AUTHORIZE")
        request_id = f"p7-consent-{pid}"
        _record_test_governance_approval(
            governance_db, gl, request_id=request_id, scope=scope,
            operation_type="GLOBAL_PROJECT_SHARING_AUTHORIZE",
        )
        gl.authorize_project_sharing(
            project_id=pid, governance_db_path=governance_db, approval_request_id=request_id
        )

    # Cross-separator re-identification & internal artifact ID / hash leakage MUST be rejected
    sep_leak = gl.submit_candidate(
        project_id="alpha_pay_service",
        category="ARCHITECTURAL_PATTERN",
        title="Alpha Pay Service pattern",
        description="Improves circuit recovery across distributed worker queues.",
    )
    assert sep_leak.lifecycle_status == "REJECTED"
    assert "DISCLOSURE_RISK_PROJECT_IDENTIFIER" in sep_leak.rejection_reasons

    hash_leak = gl.submit_candidate(
        project_id="alpha_pay_service",
        category="FAILURE_PATTERN",
        title="Digest Mismatch Pattern",
        description="Detected mismatch on evt_0123456789ab or artifact hash deadbeef0123456789abcdef01234567.",
    )
    assert hash_leak.lifecycle_status == "REJECTED"
    assert "DISCLOSURE_RISK_INTERNAL_ID_OR_HASH" in hash_leak.rejection_reasons

    # Non-human actor cannot approve global candidates
    good_a = gl.submit_candidate(
        project_id="alpha_pay_service",
        category="ARCHITECTURAL_PATTERN",
        title="Idempotent Envelope Deduplication",
        description="Persist bounded retry state alongside deterministic event digest keys before dispatch.",
        pattern_key="pat-idempotent-envelope",
    )
    good_a_scope = gl.contribution_approval_scope(good_a.contribution_id)
    _record_test_governance_approval(
        governance_db, gl, request_id="p7-agent-approval", scope=good_a_scope,
        operation_type="GLOBAL_CONTRIBUTION_APPROVAL", actor_id="agent:auto", actor_role="agent",
    )
    with pytest.raises(GlobalGovernanceError):
        gl.approve_and_aggregate(
            contribution_id=good_a.contribution_id,
            governance_db_path=governance_db,
            approval_request_id="p7-agent-approval",
        )

    _record_test_governance_approval(
        governance_db, gl, request_id="p7-approve-a", scope=good_a_scope,
        operation_type="GLOBAL_CONTRIBUTION_APPROVAL",
    )
    gl.approve_and_aggregate(
        contribution_id=good_a.contribution_id,
        governance_db_path=governance_db,
        approval_request_id="p7-approve-a",
    )
    good_b = gl.submit_candidate(
        project_id="beta_core",
        category="ARCHITECTURAL_PATTERN",
        title="Idempotent Envelope Deduplication",
        description="Persist bounded retry state alongside deterministic event digest keys before dispatch.",
        pattern_key="pat-idempotent-envelope",
    )
    good_b_scope = gl.contribution_approval_scope(good_b.contribution_id)
    _record_test_governance_approval(
        governance_db, gl, request_id="p7-approve-b", scope=good_b_scope,
        operation_type="GLOBAL_CONTRIBUTION_APPROVAL",
    )
    gl.approve_and_aggregate(
        contribution_id=good_b.contribution_id,
        governance_db_path=governance_db,
        approval_request_id="p7-approve-b",
    )
    # Only 2 contributors -> hidden (k=3 minimum)
    assert gl.query_global_patterns(query="Idempotent", governance_db_path=governance_db) == []

    good_c = gl.submit_candidate(
        project_id="gamma_core",
        category="ARCHITECTURAL_PATTERN",
        title="Idempotent Envelope Deduplication",
        description="Persist bounded retry state alongside deterministic event digest keys before dispatch.",
        pattern_key="pat-idempotent-envelope",
    )
    good_c_scope = gl.contribution_approval_scope(good_c.contribution_id)
    _record_test_governance_approval(
        governance_db, gl, request_id="p7-approve-c", scope=good_c_scope,
        operation_type="GLOBAL_CONTRIBUTION_APPROVAL",
    )
    res_c = gl.approve_and_aggregate(
        contribution_id=good_c.contribution_id,
        governance_db_path=governance_db,
        approval_request_id="p7-approve-c",
    )
    assert res_c.lifecycle_status == "INDEXED"
    visible = gl.query_global_patterns(query="Idempotent", governance_db_path=governance_db)
    assert len(visible) == 1 and visible[0].contributor_count == 3

    # Withdrawal drops below 3 -> immediately retires pattern globally
    wd_scope = gl.project_sharing_scope("alpha_pay_service", decision="WITHDRAW")
    _record_test_governance_approval(
        governance_db, gl, request_id="p7-withdraw-alpha", scope=wd_scope,
        operation_type="GLOBAL_PROJECT_SHARING_WITHDRAW",
    )
    wd = gl.withdraw_project_sharing(
        project_id="alpha_pay_service",
        governance_db_path=governance_db,
        approval_request_id="p7-withdraw-alpha",
    )
    assert wd["patterns_retired_below_threshold"] == 1
    assert gl.query_global_patterns(query="Idempotent", governance_db_path=governance_db) == []

    # Global outage/corruption never degrades local per-project intelligence
    reg.global_db_path.write_bytes(b"CORRUPTED_GLOBAL_DB_BYTES")
    assert gl.diagnostics()["available"] is False
    eng = reg.open_project_engine("alpha_pay_service")
    try:
        eng.project_intelligence.sync_project_knowledge(tmp_path / "alpha_pay_service", project_scope="alpha_pay_service")
        impact = eng.analyze_change_impact(
            project_scope="alpha_pay_service",
            input_type="entity",
            input_reference="Svc",
        )
        assert impact.severity in ("I0", "I1", "I2", "I3", "I4")
    finally:
        eng.close()


def test_p7_event_crash_recovery_wal_concurrency_and_dead_letter_replay(tmp_path: Path) -> None:
    storage = tmp_path / ".uniforge"
    proj_dir = tmp_path / "proj_dlq"
    proj_dir.mkdir(parents=True)
    reg = ProjectRegistry(storage)
    reg.register_project("proj_dlq", proj_dir)
    eng = reg.open_project_engine("proj_dlq")
    try:
        km = InMemoryKeyProvider()
        hmac_rec = km.register_hmac_key(key_id="hmac-watch-1", source_module="uniwatch", secret=b"w" * 32)
        proc = EventSecurityProcessor(eng.conn, km, authorized_projects={"proj_dlq"}, max_retries=2)

        # Transient handler failures push valid event into RETRY_PENDING -> PROCESSING_FAILED
        fail_env = sign_event_envelope(
            event_type="watch.source_changed",
            source_module="uniwatch",
            source_instance="uw-1",
            project_id="proj_dlq",
            payload={"file_path": "src/a.py", "content_hash": "abc"},
            key_record=hmac_rec,
        )

        def _boom(_e):
            raise RuntimeError("transient disk hiccup")

        assert proc.process_event(fail_env, handler=_boom).status == "RETRY_PENDING"
        assert proc.process_event(fail_env, handler=_boom).status == "PROCESSING_FAILED"

        # Tampered/unauthorized events remain strictly non-replayable
        forged = fail_env.model_copy(update={"event_id": "evt_forged_1", "idempotency_key": "evt_forged_1", "signature": "00" * 32})
        assert proc.process_event(forged).status == "INVALID_SIGNATURE"
        with pytest.raises(PermissionError, match="Safe replay refused"):
            proc.safe_replay_event("evt_forged_1")

        failed_rows = proc.inspect_failed_events(project_id="proj_dlq")
        assert len(failed_rows) == 2
        stats = proc.dead_letter_stats(project_id="proj_dlq")
        assert stats["processing_failed"] == 1
        assert stats["dead_letter_total"] == 2

        # Replay of valid PROCESSING_FAILED succeeds ONLY when key is valid; after revoking it MUST fail closed
        km.revoke_in_memory("hmac-watch-1")
        revoked_replay = proc.safe_replay_event(fail_env.event_id, handler=lambda _e: "prop-should-fail")
        assert revoked_replay.status == "INVALID_SIGNATURE"
        assert revoked_replay.error_code == "KEY_REVOKED"

        # Now test concurrent multi-threaded SQLite WAL event processing (zero database locked failures)
        km2 = InMemoryKeyProvider()
        active2 = km2.register_hmac_key(key_id="hmac-exec-conc", source_module="uniexec", secret=b"z" * 32)
        db_path = Path(reg.get_project("proj_dlq")["intelligence_db_path"])
        envelopes = [
            sign_event_envelope(
                event_type="exec.completed",
                source_module="uniexec",
                source_instance="worker",
                project_id="proj_dlq",
                payload={"task_id": f"t-{i}", "status": "SUCCESS"},
                key_record=active2,
            )
            for i in range(24)
        ]

        def _worker(env):
            e_local = UniMemoryEngine(db_path=db_path)
            try:
                p_local = EventSecurityProcessor(e_local.conn, km2, authorized_projects={"proj_dlq"})
                return p_local.process_event(env, handler=lambda x: f"prop-{x.payload['task_id']}").status
            finally:
                e_local.close()

        with ThreadPoolExecutor(max_workers=4) as pool:
            statuses = list(pool.map(_worker, envelopes))
        assert all(s == "PROCESSED" for s in statuses)
    finally:
        eng.close()


def test_p7_backup_restore_disposable_recovery_drills(tmp_path: Path) -> None:
    storage = tmp_path / ".uniforge"
    proj_dir = tmp_path / "proj_bkp"
    proj_dir.mkdir(parents=True)
    (proj_dir / "ARCH.md").write_text("---\ntitle: Arch\nstatus: APPROVED\n---\n# Architecture\nKeep data safe.\n", encoding="utf-8")

    reg = ProjectRegistry(storage)
    info = reg.register_project("proj_bkp", proj_dir)
    proj_db = Path(info["intelligence_db_path"])
    eng = reg.open_project_engine("proj_bkp")
    try:
        pm = KnowledgeProposalManager(eng.conn)
        staged = pm.stage_document_proposal(project_scope="proj_bkp", project_root=proj_dir, relative_path="ARCH.md", actor_id="antigravity")
        pm.decide_proposal(proposal_id=staged["proposal_id"], project_scope="proj_bkp", decision="APPROVED", actor_id="shoeb", actor_type="founder")
        pm.integrate_proposal(proposal_id=staged["proposal_id"], project_scope="proj_bkp", project_root=proj_dir)
        pre_count = eng.conn.execute("SELECT count(*) FROM project_knowledge WHERE project_scope = 'proj_bkp'").fetchone()[0]
        assert pre_count >= 1
    finally:
        eng.close()

    bkp_dir = tmp_path / "backups"
    b1 = backup_database(proj_db, bkp_dir / "intelligence.db.bak")
    b2 = backup_database(reg.registry_db_path, bkp_dir / "project_registry.db.bak")
    b3 = backup_database(reg.global_db_path, bkp_dir / "global_intelligence.db.bak")
    assert b1["integrity_ok"] and b2["integrity_ok"] and b3["integrity_ok"]

    # Corrupt a disposable restore target and prove restore_database recovers cleanly
    disposable_target = tmp_path / "disposable_restore" / "intelligence.db"
    disposable_target.parent.mkdir(parents=True)
    disposable_target.write_bytes(b"NOT_A_VALID_SQLITE_DB_HEADER")
    res = restore_database(Path(b1["backup_path"]), disposable_target)
    assert res["status"] == "RESTORED" and res["integrity_ok"] is True

    restored_eng = UniMemoryEngine(db_path=disposable_target, read_only=True)
    try:
        diag = run_integrity_diagnostics(restored_eng.conn)
        post_count = restored_eng.conn.execute("SELECT count(*) FROM project_knowledge WHERE project_scope = 'proj_bkp'").fetchone()[0]
        assert diag["integrity_ok"] is True
        assert post_count == pre_count
    finally:
        restored_eng.close()


def test_p7_read_only_upis_doctor_and_cli_workflows(tmp_path: Path) -> None:
    runner = CliRunner()
    missing_storage = tmp_path / "nonexistent_storage"
    r_missing = runner.invoke(upis_app, ["doctor", "missing_proj", "--storage", str(missing_storage), "--json"])
    assert r_missing.exit_code != 0
    assert not missing_storage.exists(), "Read-only upis doctor MUST NOT create storage directory on missing path"

    storage = tmp_path / ".uniforge"
    proj_dir = tmp_path / "proj_doc"
    proj_dir.mkdir(parents=True)
    (proj_dir / "README.md").write_text("---\ntitle: Doc\nstatus: APPROVED\n---\n# Doc\n", encoding="utf-8")
    reg = ProjectRegistry(storage)
    reg.register_project("proj_doc", proj_dir)

    before_hashes = _tree_sha256(storage)
    r_doc = runner.invoke(upis_app, ["doctor", "proj_doc", "--storage", str(storage), "--verbose", "--json"])
    after_hashes = _tree_sha256(storage)

    assert r_doc.exit_code == 0, r_doc.output
    payload = json.loads(r_doc.output)
    assert payload["read_only"] is True
    assert payload["healthy"] is True
    assert payload["checks"]["key_security"]["external_kms_status"] == "UNPROVISIONED"
    assert payload["checks"]["global_intelligence"]["project_sharing_authorized"] is False
    assert "adapters" in payload["checks"]
    assert before_hashes == after_hashes, "upis doctor MUST NOT mutate any storage/DB bytes"

    # Workflow B & C live UniBus -> UniBusAdapter -> UniWatch/UniVerify drain end-to-end check
    code_file = proj_dir / "service.py"
    code_file.write_text("def charge(amount_paise: int) -> int:\n    return amount_paise\n", encoding="utf-8")
    audit_res = audit_file(code_file)
    assert audit_res.is_passed is True
    km = InMemoryKeyProvider()
    w_key = km.register_hmac_key(key_id="hmac-wf-watch", source_module="uniwatch", secret=b"x" * 32)
    bus = UniBus(db_path=tmp_path / "wf_bus.db")
    eng = reg.open_project_engine("proj_doc")
    try:
        adapter = UniBusAdapter(
            eng.conn,
            bus=bus,
            key_provider=km,
            project_root=proj_dir,
            authorized_projects={"proj_doc"},
        )
        w_env = adapter.watch_adapter.build_signed_event_from_audit(
            audit_result=audit_res,
            project_id="proj_doc",
            project_root=proj_dir,
            key_record=w_key,
        )
        adapter.publish_signed_envelope(w_env)
        drained = adapter.drain_topic(limit=10)
        assert len(drained) == 1 and drained[0].status == "PROCESSED"
    finally:
        eng.close()

    # Degraded foreign-scope isolation check on doctor (exits non-zero cleanly)
    eng_w = reg.open_project_engine("proj_doc")
    try:
        with eng_w.conn:
            eng_w.conn.execute(
                """
                INSERT INTO project_sources (
                    source_id, project_scope, source_type, relative_path, content_hash,
                    authority_level, first_seen_at, last_seen_at, last_processed_at
                ) VALUES ('src-foreign', 'other_proj', 'SPEC', 'x.md', 'h', 'SPEC', '2026-01-01', '2026-01-01', '2026-01-01')
                """
            )
            eng_w.conn.execute(
                """
                INSERT INTO project_knowledge (
                    knowledge_id, project_scope, entity_type, canonical_name, description,
                    source_id, confidence, plan_status, implementation_status, verification_status,
                    valid_from, is_current, tx_from
                ) VALUES ('kn-foreign', 'other_proj', 'COMPONENT', 'ForeignComp', 'leak', 'src-foreign', 1.0, 'PROPOSED', 'NOT_STARTED', 'NOT_VERIFIED', '2026-01-01', 1, '2026-01-01')
                """
            )
    finally:
        eng_w.close()

    r_deg = runner.invoke(upis_app, ["doctor", "proj_doc", "--storage", str(storage), "--json"])
    assert r_deg.exit_code == 1
    deg_payload = json.loads(r_deg.output)
    assert deg_payload["healthy"] is False
    assert deg_payload["checks"]["um_pie_isolation"]["isolated"] is False


def test_p7_scale_1k_10k_benchmarks(tmp_path: Path) -> None:
    storage = tmp_path / ".uniforge"
    proj_dir = tmp_path / "proj_scale"
    proj_dir.mkdir(parents=True)
    reg = ProjectRegistry(storage)
    reg.register_project("proj_scale", proj_dir)
    eng = reg.open_project_engine("proj_scale")
    try:
        now = datetime.now(UTC).isoformat()
        # 1,000 knowledge nodes + 999 dependency triplets (fast batched insert representing scaled workspace)
        t0 = time.perf_counter()
        with eng.conn:
            eng.conn.execute(
                """
                INSERT INTO project_sources (
                    source_id, project_scope, source_type, relative_path, content_hash,
                    authority_level, first_seen_at, last_seen_at, last_processed_at
                ) VALUES ('src-scale-0001', 'proj_scale', 'SPEC', 'src/scale.py', 'scalehash', 'APPROVED', ?, ?, ?)
                """,
                (now, now, now),
            )
            for i in range(1000):
                kid = f"kn-scale-{i:04d}"
                cname = f"Module_{i:04d}"
                desc = f"Scaled component {i}"
                eng.conn.execute(
                    """
                    INSERT INTO project_knowledge (
                        knowledge_id, project_scope, entity_type, canonical_name, description,
                        source_id, confidence, plan_status, implementation_status, verification_status,
                        valid_from, is_current, tx_from
                    ) VALUES (?, 'proj_scale', 'COMPONENT', ?, ?, 'src-scale-0001', 1.0, 'APPROVED', 'IMPLEMENTED', 'VERIFIED', ?, 1, ?)
                    """,
                    (kid, cname, desc, now, now),
                )
                eng.conn.execute(
                    "INSERT INTO memory_fts (doc_id, tier_name, entity_key, content_text, project) VALUES (?, 'project_knowledge', ?, ?, 'proj_scale')",
                    (kid, cname, f"COMPONENT {cname} {desc}"),
                )
            for i in range(999):
                eng.conn.execute(
                    """
                    INSERT INTO semantic_triplets (
                        subject, predicate, object, confidence, provenance, authority, is_current, valid_from, tx_from
                    ) VALUES (?, 'DEPENDS_ON', ?, 1.0, 'um_pie:proj_scale:src-scale-0001', 'SPEC', 1, ?, ?)
                    """,
                    (f"Module_{i:04d}", f"Module_{i + 1:04d}", now, now),
                )
        t_seed_1k = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        ctx = eng.recall_project_context(query="Module_0500", project_scope="proj_scale", top_k=10)
        t_ctx_ms = (time.perf_counter() - t1) * 1000.0
        assert len(ctx.selected_entities) >= 1

        t2 = time.perf_counter()
        imp = eng.analyze_change_impact(project_scope="proj_scale", input_type="entity", input_reference="Module_0100", max_depth=4)
        t_imp_ms = (time.perf_counter() - t2) * 1000.0
        assert len(imp.direct_impacts) + len(imp.indirect_impacts) >= 1

        # 1,000 signed + verified distinct HMAC events + 10,000 duplicate/idempotency verifications
        km = InMemoryKeyProvider()
        hmac_key = km.register_hmac_key(key_id="hmac-bench-10k", source_module="uniexec", secret=b"k" * 32)
        ed_key = km.register_ed25519_keypair(key_id="ed-bench-100", source_module="univerify")
        proc = EventSecurityProcessor(eng.conn, km, authorized_projects={"proj_scale"})

        envs_1k = [
            sign_event_envelope(
                event_type="exec.completed",
                source_module="uniexec",
                source_instance="bench",
                project_id="proj_scale",
                payload={"task_id": f"bench-{i}", "status": "SUCCESS"},
                key_record=hmac_key,
            )
            for i in range(1000)
        ]
        t3 = time.perf_counter()
        for env in envs_1k:
            assert proc.process_event(env).status == "PROCESSED"
        t_1k_hmac_ms = (time.perf_counter() - t3) * 1000.0

        envs_ed = [
            sign_event_envelope(
                event_type="verify.passed",
                source_module="univerify",
                source_instance="bench",
                project_id="proj_scale",
                payload={"verification_id": f"ed-{i}", "decision_status": "PASSED"},
                key_record=ed_key,
            )
            for i in range(100)
        ]
        t_ed0 = time.perf_counter()
        for env in envs_ed:
            assert proc.process_event(env).status == "PROCESSED"
        t_100_ed25519_ms = (time.perf_counter() - t_ed0) * 1000.0

        t4 = time.perf_counter()
        for i in range(10000):
            assert proc.process_event(envs_1k[i % 1000]).duplicate is True
        t_10k_dedupe_ms = (time.perf_counter() - t4) * 1000.0

        # Benchmark backup & restore on the populated 1k-node/1.1k-event DB
        proj_db = Path(reg.get_project("proj_scale")["intelligence_db_path"])
        t5 = time.perf_counter()
        b_res = backup_database(proj_db, tmp_path / "scale_backup.db")
        t_bkp_ms = (time.perf_counter() - t5) * 1000.0
        t6 = time.perf_counter()
        restore_database(Path(b_res["backup_path"]), tmp_path / "scale_restored.db")
        t_rst_ms = (time.perf_counter() - t6) * 1000.0

        print(
            json.dumps(
                {
                    "seed_1k_ms": round(t_seed_1k, 2),
                    "context_1k_ms": round(t_ctx_ms, 2),
                    "impact_1k_ms": round(t_imp_ms, 2),
                    "process_1k_hmac_events_ms": round(t_1k_hmac_ms, 2),
                    "process_100_ed25519_events_ms": round(t_100_ed25519_ms, 2),
                    "dedupe_10k_events_ms": round(t_10k_dedupe_ms, 2),
                    "backup_ms": round(t_bkp_ms, 2),
                    "restore_ms": round(t_rst_ms, 2),
                    "backup_size_bytes": b_res["size_bytes"],
                }
            )
        )
        assert t_ctx_ms < 2000.0
        assert t_imp_ms < 2000.0
        assert t_1k_hmac_ms < 15000.0
        assert t_10k_dedupe_ms < 10000.0
    finally:
        eng.close()
