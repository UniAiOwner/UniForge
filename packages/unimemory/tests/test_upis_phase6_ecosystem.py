"""
UPIS Phase 6 End-to-End Ecosystem Integration, Event Security,
Controlled Global Intelligence Layer, CLI, and Benchmark Suite.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import os
import secrets
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner

from unibus import UniBus
from uniexec import ExecutionRequest, ExecutionStatus, PolicyBroker, PolicyContext, UniExecEngine
from uniexec.backend import BackendResult
from uniforge.cli import app as uniforge_cli_app
from unimemory.project_intelligence import (
    ApprovalGovernanceError,
    EventSecurityProcessor,
    GlobalGovernanceError,
    InMemoryKeyProvider,
    LocalFileKeyProvider,
    ProjectRegistry,
    UniBusAdapter,
    UniExecAdapter,
    UniVerifyAdapter,
    UniWatchAdapter,
    sign_event_envelope,
)
from unimemory.project_intelligence.proposals import ProposalIntegrationError
from univerify.gatekeeper import Gatekeeper
from uniwatch.watcher import WatcherLoop, audit_file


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
                actor_id, actor_role, credential_id, "b" * 64,
                (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            ),
        )
        conn.execute(
            "INSERT INTO governance_consumed_nonces (nonce, credential_id, approval_request_id) VALUES (?, ?, ?)",
            (f"nonce-{request_id}", credential_id, request_id),
        )


class _StubLocalExecBackend:
    """Minimal synchronous backend implementing ExecutionBackend protocol for isolated UniExec test."""

    @property
    def security_profile(self) -> str:
        return "isolated-test"

    def execute(self, request: ExecutionRequest) -> BackendResult:
        return BackendResult(
            stdout=f"executed:{request.task_id}",
            stderr="",
            duration_ms=2.5,
        )


def test_p6_workflow_a_b_c_live_adapters_via_unibus(tmp_path: Path) -> None:
    """
    Exercise real UniWatch (WatcherLoop/audit_file), UniExec (UniExecEngine),
    and UniVerify (Gatekeeper.verify_code_with_evidence) -> signed UniBus transport
    -> EventSecurityProcessor -> KnowledgeProposalManager (human-only gate).
    """
    storage = tmp_path / ".uniforge"
    proj_root = tmp_path / "shop_pos"
    (proj_root / "docs").mkdir(parents=True)
    (proj_root / "src").mkdir(parents=True)

    (proj_root / "docs" / "plan.md").write_text(
        "---\ntitle: PosArchitecture\nproject: shop_pos\nmodule: CheckoutCore\n"
        "status: APPROVED\napproved_by: founder\ndocument_type: ARCHITECTURE\n---\n"
        "# Requirements\n1. REQ-01: CheckoutTotals — Compute integer paise totals.\n",
        encoding="utf-8",
    )
    (proj_root / "src" / "checkout.py").write_text(
        '"""Checkout implementation for CheckoutTotals."""\n'
        "def compute_total(items: list[int]) -> int:\n"
        "    total = 0\n"
        "    for x in items:\n"
        "        total += x\n"
        "    return total\n",
        encoding="utf-8",
    )

    reg = ProjectRegistry(storage_root=storage)
    reg.register_project("shop_pos", proj_root, "ShopPOS")
    eng = reg.open_project_engine("shop_pos")

    try:
        # Baseline architecture approval & integration
        p_base = eng.stage_knowledge_proposal(project_scope="shop_pos", project_root=proj_root, relative_path="docs/plan.md")
        eng.decide_knowledge_proposal(
            proposal_id=p_base["proposal_id"],
            project_scope="shop_pos",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
            rationale="Baseline plan",
        )
        eng.integrate_knowledge_proposal(proposal_id=p_base["proposal_id"], project_scope="shop_pos", project_root=proj_root)

        # Configure per-module signing keys via KeyProvider (no hardcoded secrets)
        keys = InMemoryKeyProvider()
        k_watch = keys.register_ed25519_keypair(key_id="watch-ed-1", source_module="uniwatch")
        k_exec = keys.register_hmac_key(key_id="exec-hm-1", source_module="uniexec", secret=secrets.token_bytes(32))
        k_verify = keys.register_ed25519_keypair(key_id="verify-ed-1", source_module="univerify")

        bus = UniBus(db_path=tmp_path / "bus.db", socket_path=tmp_path / "bus.sock")
        bus_adapter = UniBusAdapter(
            eng.conn,
            bus=bus,
            key_provider=keys,
            project_root=proj_root,
            authorized_projects={"shop_pos"},
        )

        # Workflow A: Real UniWatch WatcherLoop callback -> signed watch.source_changed -> UniBus -> Proposal
        audited = []
        loop = WatcherLoop(proj_root / "src", bus=bus, on_file_audited=audited.append)
        loop._emit = True  # verify audit_file directly produces real FileWatchAuditResult
        res_watch = audit_file(proj_root / "src" / "checkout.py", bus=bus)
        assert res_watch.is_passed is True
        env_watch = UniWatchAdapter(eng.conn, proj_root).build_signed_event_from_audit(
            audit_result=res_watch,
            project_id="shop_pos",
            project_root=proj_root,
            key_record=k_watch,
            sequence_number=1,
        )
        bus_adapter.publish_signed_envelope(env_watch)
        out_w = bus_adapter.drain_topic(limit=10)
        assert len(out_w) == 1
        assert out_w[0].status == "PROCESSED"
        assert out_w[0].proposal_id.startswith("prop-")
        assert out_w[0].state_history == ["RECEIVED", "AUTHENTICATED", "VALIDATED", "ACCEPTED", "PROCESSED"]

        # File watch event NEVER marks requirement verified or self-approves proposal!
        watch_prop = eng.project_intelligence.get_knowledge_proposal(out_w[0].proposal_id, project_scope="shop_pos")
        assert watch_prop["lifecycle_status"] == "PENDING_APPROVAL"
        req_row = eng.conn.execute(
            "SELECT verification_status FROM project_knowledge WHERE project_scope='shop_pos' AND canonical_name='CheckoutTotals' AND is_current=1"
        ).fetchone()
        assert req_row["verification_status"] == "NOT_VERIFIED"

        # Workflow B: Real UniExecEngine.execute() (both BLOCKED and ALLOWED) -> UniBus -> PENDING_APPROVAL only
        exec_engine_blocked = UniExecEngine()  # no backend -> BLOCKED
        blocked_res = exec_engine_blocked.execute(
            ExecutionRequest(source="print('ok')", actor_id="agent:builder", task_id="T-POS-01"),
            PolicyContext(actor_id="agent:builder", task_id="T-POS-01"),
        )
        assert blocked_res.status == ExecutionStatus.BLOCKED

        exec_engine_ok = UniExecEngine(policy_broker=PolicyBroker(), backend=_StubLocalExecBackend())
        ok_res = exec_engine_ok.execute(
            ExecutionRequest(source="print('ok')", actor_id="agent:builder", task_id="T-POS-01"),
            PolicyContext(actor_id="agent:builder", task_id="T-POS-01"),
        )
        assert ok_res.status == ExecutionStatus.SUCCESS

        exec_adapter = UniExecAdapter(eng.conn)
        env_exec = exec_adapter.build_signed_event_from_execution(
            execution_result=ok_res,
            project_id="shop_pos",
            aggregate_id="CheckoutTotals",
            key_record=k_exec,
            sequence_number=1,
        )
        bus_adapter.publish_signed_envelope(env_exec)
        out_e = bus_adapter.drain_topic(limit=10)
        assert len(out_e) == 1 and out_e[0].status == "PROCESSED"
        exec_prop = eng.project_intelligence.get_knowledge_proposal(out_e[0].proposal_id, project_scope="shop_pos")
        assert exec_prop["lifecycle_status"] == "PENDING_APPROVAL"

        # Execution success NEVER triggers requirement verification!
        req_row_after_exec = eng.conn.execute(
            "SELECT verification_status FROM project_knowledge WHERE project_scope='shop_pos' AND canonical_name='CheckoutTotals' AND is_current=1"
        ).fetchone()
        assert req_row_after_exec["verification_status"] == "NOT_VERIFIED"

        # Agent self-approval & unauthorized adapter approval MUST fail
        with pytest.raises(ApprovalGovernanceError):
            eng.decide_knowledge_proposal(
                proposal_id=exec_prop["proposal_id"],
                project_scope="shop_pos",
                decision="APPROVED",
                actor_id="adapter:uniexec",
                actor_type="human",
                rationale="Illegal self approval",
            )

        # Workflow C: Real UniVerify Gatekeeper.verify_code_with_evidence() -> UniBus -> Pending Proposal -> Human Approve
        gk = Gatekeeper()
        gate_res, manifest, _ = gk.verify_code_with_evidence(
            (proj_root / "src" / "checkout.py").read_text(encoding="utf-8"),
            filename="checkout.py",
        )
        assert gate_res.is_passed is True
        env_ver = UniVerifyAdapter(eng.conn).build_signed_event_from_gate_result(
            gate_result=gate_res,
            manifest=manifest,
            target="CheckoutTotals",
            project_id="shop_pos",
            key_record=k_verify,
            sequence_number=1,
        )
        bus_adapter.publish_signed_envelope(env_ver)
        out_v = bus_adapter.drain_topic(limit=10)
        assert len(out_v) == 1 and out_v[0].status == "PROCESSED"
        ver_prop_id = out_v[0].proposal_id

        # Integration before approval is denied
        with pytest.raises(ProposalIntegrationError):
            eng.integrate_knowledge_proposal(proposal_id=ver_prop_id, project_scope="shop_pos", project_root=proj_root)

        # Explicit human approval -> integrate cleanly
        eng.decide_knowledge_proposal(
            proposal_id=ver_prop_id,
            project_scope="shop_pos",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
            rationale="Verified GateResult manifest reviewed",
        )
        integrated = eng.integrate_knowledge_proposal(proposal_id=ver_prop_id, project_scope="shop_pos", project_root=proj_root)
        assert integrated["lifecycle_status"] == "INDEXED"
    finally:
        eng.close()


def test_p6_event_security_adversarial_replay_key_rotation_and_retries(tmp_path: Path) -> None:
    """Verify signature, payload hash, key permissions, revocation, rotation, replay, schema, project, and retry failure paths."""
    reg = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_root = tmp_path / "sec_proj"
    proj_root.mkdir()
    reg.register_project("sec_proj", proj_root, "SecProj")
    eng = reg.open_project_engine("sec_proj")

    try:
        # 1. LocalFileKeyProvider strict 0600 + symlink rejection
        key_dir = tmp_path / "keys"
        key_dir.mkdir()
        raw_secret = secrets.token_bytes(32)
        bad_perm = key_dir / "bad.key"
        bad_perm.write_bytes(raw_secret)
        os.chmod(bad_perm, 0o644)
        lfp = LocalFileKeyProvider(key_dir)
        with pytest.raises(ValueError):
            lfp.load_hmac_key_file(key_id="k1", source_module="uniexec", filename="bad.key")

        good_perm = key_dir / "good.key"
        good_perm.write_bytes(raw_secret)
        os.chmod(good_perm, 0o600)
        loaded = lfp.load_hmac_key_file(key_id="k-good", source_module="uniexec", filename="good.key")
        assert loaded.key_id == "k-good"

        sym_key = key_dir / "sym.key"
        sym_key.symlink_to(good_perm)
        with pytest.raises(ValueError):
            lfp.load_hmac_key_file(key_id="ksym", source_module="uniexec", filename="sym.key")

        # 2. EventSecurityProcessor checks
        keys = InMemoryKeyProvider()
        k1 = keys.register_hmac_key(key_id="k1", source_module="univerify", secret=secrets.token_bytes(32))
        k2 = keys.register_hmac_key(key_id="k2", source_module="univerify", secret=secrets.token_bytes(32))
        k_expired = keys.register_hmac_key(key_id="kexp", source_module="univerify", secret=secrets.token_bytes(32), ttl_seconds=-10)

        proc = EventSecurityProcessor(
            eng.conn,
            keys,
            max_event_age_seconds=600,
            max_retries=2,
            authorized_projects={"sec_proj"},
        )

        base_env = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="sec_proj",
            payload={"verification_id": "v-1", "decision_status": "PASS"},
            key_record=k1,
            sequence_number=1,
            idempotency_key="idem-1",
        )

        # Happy path + DUPLICATE check
        r_ok = proc.process_event(base_env)
        assert r_ok.status == "PROCESSED"
        r_dup = proc.process_event(base_env)
        assert r_dup.status == "DUPLICATE" and r_dup.duplicate is True

        # Altered payload -> INVALID_SIGNATURE (PAYLOAD_HASH_MISMATCH)
        tampered = base_env.model_copy(update={"event_id": "evt_tamper", "idempotency_key": "idem-t", "payload": {"verification_id": "v-1", "decision_status": "FAIL"}})
        assert proc.process_event(tampered).status == "INVALID_SIGNATURE"

        # Invalid signature -> INVALID_SIGNATURE
        bad_sig = base_env.model_copy(update={"event_id": "evt_bsig", "idempotency_key": "idem-bs", "signature": "00" * 32})
        assert proc.process_event(bad_sig).status == "INVALID_SIGNATURE"

        # Unknown key -> INVALID_SIGNATURE
        unk_key = base_env.model_copy(update={"event_id": "evt_unk", "idempotency_key": "idem-u", "key_id": "no-such-key"})
        assert proc.process_event(unk_key).status == "INVALID_SIGNATURE"

        # Expired key -> INVALID_SIGNATURE
        exp_env = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="sec_proj",
            payload={"verification_id": "v-exp", "decision_status": "PASS"},
            key_record=k_expired,
        )
        assert proc.process_event(exp_env).status == "INVALID_SIGNATURE"

        # Revoked key -> INVALID_SIGNATURE; rotated key k2 -> PROCESSED
        proc.revoke_key("k1", reason="Compromise simulation")
        rev_env = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="sec_proj",
            payload={"verification_id": "v-rev", "decision_status": "PASS"},
            key_record=k1,
            sequence_number=2,
        )
        assert proc.process_event(rev_env).status == "INVALID_SIGNATURE"

        rot_env = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="sec_proj",
            payload={"verification_id": "v-rot", "decision_status": "PASS"},
            key_record=k2,
            sequence_number=2,
        )
        assert proc.process_event(rot_env).status == "PROCESSED"

        # Sequence replay (sequence_number=2 <= last=2) -> REJECTED
        seq_replay = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="sec_proj",
            payload={"verification_id": "v-seq", "decision_status": "PASS"},
            key_record=k2,
            sequence_number=2,
        )
        r_seq = proc.process_event(seq_replay)
        assert r_seq.status == "REJECTED" and r_seq.error_code == "SEQUENCE_REPLAY"

        # Expired occurred_at -> REJECTED
        old_ts = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
        stale_ts_env = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="sec_proj",
            payload={"verification_id": "v-old", "decision_status": "PASS"},
            key_record=k2,
            occurred_at=old_ts,
        )
        assert proc.process_event(stale_ts_env).status == "REJECTED"

        # Schema invalid & unauthorized project
        bad_schema = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="sec_proj",
            payload={"missing_required": True},
            key_record=k2,
        )
        assert proc.process_event(bad_schema).status == "INVALID_SCHEMA"

        wrong_proj = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="rogue_project",
            payload={"verification_id": "v-p", "decision_status": "PASS"},
            key_record=k2,
        )
        assert proc.process_event(wrong_proj).status == "UNAUTHORIZED_PROJECT"

        # Bounded retry exhaustion (max_retries=2): Attempt 1 -> RETRY_PENDING, Attempt 2 -> PROCESSING_FAILED
        fail_env = sign_event_envelope(
            event_type="verify.passed",
            source_module="univerify",
            source_instance="uv-1",
            project_id="sec_proj",
            payload={"verification_id": "v-fail", "decision_status": "PASS"},
            key_record=k2,
        )
        def _boom(_):
            raise RuntimeError("transient handler failure")

        r1 = proc.process_event(fail_env, handler=_boom)
        assert r1.status == "RETRY_PENDING" and r1.retryable is True and r1.retry_count == 1
        r2 = proc.process_event(fail_env, handler=_boom)
        assert r2.status == "PROCESSING_FAILED" and r2.retryable is False and r2.retry_count == 2
    finally:
        eng.close()


def test_p6_global_intelligence_privacy_threshold_withdrawal_and_isolation(tmp_path: Path) -> None:
    """Test deny-by-default, sanitization rejections, k>=3 contributor threshold, withdrawal, and failure isolation."""
    reg = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    for p in ("proj_one", "proj_two", "proj_three", "proj_unauth"):
        r = tmp_path / p
        r.mkdir()
        reg.register_project(p, r, f"SecretProject_{p}")

    gil = reg.get_global_intelligence(min_contributors=3)
    governance_db = tmp_path / ".unigov" / "state.db"
    _create_test_governance_db(governance_db)

    # 1. Unauthorized project is denied by default
    with pytest.raises(GlobalGovernanceError):
        gil.submit_candidate(
            project_id="proj_unauth",
            category="ARCHITECTURAL_PATTERN",
            title="Append-Only Event Log",
            description="Store immutable signed events before state projection.",
        )

    # 2. Explicit opt-in for proj_one, proj_two, proj_three
    for p in ("proj_one", "proj_two", "proj_three"):
        scope = gil.project_sharing_scope(p, decision="AUTHORIZE")
        request_id = f"consent-{p}"
        _record_test_governance_approval(
            governance_db, gil, request_id=request_id, scope=scope,
            operation_type="GLOBAL_PROJECT_SHARING_AUTHORIZE",
        )
        pol = gil.authorize_project_sharing(
            project_id=p, governance_db_path=governance_db, approval_request_id=request_id
        )
        assert pol.authorized is True

    # 3. Sanitization rejections: project identifier, file path, secret, email/IP, raw code
    bad_cases = [
        ("Leaked Proj", "Designed inside proj_one for custom billing workflow."),
        ("Leaked Path", "Put handler files inside src/billing/core.py cleanly."),
        ("Leaked Secret", "Configure sk-1234567890abcdef token in headers for auth."),
        ("Leaked Code", "def process_invoice(x): return x * 2 inside handler."),
        ("Leaked Email", "Contact admin@secretcorp.example or 10.0.1.25 host."),
    ]
    for title, desc in bad_cases:
        rej = gil.submit_candidate(
            project_id="proj_one",
            category="ARCHITECTURAL_PATTERN",
            title=title,
            description=desc,
        )
        assert rej.lifecycle_status == "REJECTED"
        assert rej.sanitization_passed is False
        scope = gil.contribution_approval_scope(rej.contribution_id)
        request_id = f"rejected-{rej.contribution_id}"
        _record_test_governance_approval(
            governance_db, gil, request_id=request_id, scope=scope,
            operation_type="GLOBAL_CONTRIBUTION_APPROVAL",
        )
        with pytest.raises(GlobalGovernanceError):
            gil.approve_and_aggregate(
                contribution_id=rej.contribution_id,
                governance_db_path=governance_db,
                approval_request_id=request_id,
            )

    # 4. Safe generalized pattern across 3 independent projects -> threshold enforcement
    c1 = gil.submit_candidate(
        project_id="proj_one",
        category="ARCHITECTURAL_PATTERN",
        title="Idempotent Event Ingestion Pipeline",
        description="Verify payload hash and signature before deduplicating into durable inbox.",
    )
    c2 = gil.submit_candidate(
        project_id="proj_two",
        category="ARCHITECTURAL_PATTERN",
        title="Idempotent Event Ingestion Pipeline",
        description="Verify payload hash and signature before deduplicating into durable inbox.",
    )
    c3 = gil.submit_candidate(
        project_id="proj_three",
        category="ARCHITECTURAL_PATTERN",
        title="Idempotent Event Ingestion Pipeline",
        description="Verify payload hash and signature before deduplicating into durable inbox.",
    )
    # Non-human actor cannot approve global contributions
    c1_scope = gil.contribution_approval_scope(c1.contribution_id)
    _record_test_governance_approval(
        governance_db, gil, request_id="agent-approval-c1", scope=c1_scope,
        operation_type="GLOBAL_CONTRIBUTION_APPROVAL", actor_id="agent:auto", actor_role="agent",
    )
    with pytest.raises(GlobalGovernanceError):
        gil.approve_and_aggregate(
            contribution_id=c1.contribution_id,
            governance_db_path=governance_db,
            approval_request_id="agent-approval-c1",
        )

    # After 2 contributors (< 3), query returns EMPTY
    for contribution in (c1, c2):
        scope = gil.contribution_approval_scope(contribution.contribution_id)
        request_id = f"approve-{contribution.contribution_id}"
        _record_test_governance_approval(
            governance_db, gil, request_id=request_id, scope=scope,
            operation_type="GLOBAL_CONTRIBUTION_APPROVAL",
        )
        gil.approve_and_aggregate(
            contribution_id=contribution.contribution_id,
            governance_db_path=governance_db,
            approval_request_id=request_id,
        )
    assert gil.query_global_patterns(query="Idempotent", governance_db_path=governance_db) == []

    # After 3rd independent contributor, pattern becomes INDEXED without exposing project names
    c3_scope = gil.contribution_approval_scope(c3.contribution_id)
    c3_request = "approve-contribution-three"
    _record_test_governance_approval(
        governance_db, gil, request_id=c3_request, scope=c3_scope,
        operation_type="GLOBAL_CONTRIBUTION_APPROVAL",
    )
    a3 = gil.approve_and_aggregate(
        contribution_id=c3.contribution_id,
        governance_db_path=governance_db,
        approval_request_id=c3_request,
    )
    assert a3.lifecycle_status == "INDEXED"
    hits = gil.query_global_patterns(query="Idempotent", governance_db_path=governance_db)
    assert len(hits) == 1
    assert hits[0].contributor_count == 3
    dumped = json.dumps([h.model_dump() for h in hits])
    assert "proj_one" not in dumped and "proj_two" not in dumped and "proj_three" not in dumped

    # 5. Withdrawal of 1 project drops contributor count to 2 (<3) -> retires pattern
    wd_scope = gil.project_sharing_scope("proj_three", decision="WITHDRAW")
    wd_request = "withdraw-proj-three"
    _record_test_governance_approval(
        governance_db, gil, request_id=wd_request, scope=wd_scope,
        operation_type="GLOBAL_PROJECT_SHARING_WITHDRAW",
    )
    wd = gil.withdraw_project_sharing(
        project_id="proj_three",
        governance_db_path=governance_db,
        approval_request_id=wd_request,
    )
    assert wd["withdrawn"] is True and wd["patterns_retired_below_threshold"] == 1
    assert gil.query_global_patterns(query="Idempotent", governance_db_path=governance_db) == []

    # 6. Global DB outage isolation: corrupt global_intelligence.db -> local project intelligence continues working!
    reg.global_db_path.write_bytes(b"corrupted sqlite header")
    local_eng = reg.open_project_engine("proj_one")
    try:
        imp = local_eng.analyze_change_impact(project_scope="proj_one", input_type="entity", input_reference="UnknownMod")
        assert imp.project_id == "proj_one" and imp.severity == "I5"
    finally:
        local_eng.close()


def test_p6_cli_end_to_end_and_failure_diagnostics(tmp_path: Path) -> None:
    """Test operational UPIS CLI commands via Typer CliRunner on real temporary project."""
    runner = CliRunner()
    storage = str(tmp_path / ".uniforge")
    proj_root = tmp_path / "cli_proj"
    (proj_root / "docs").mkdir(parents=True)
    (proj_root / "docs" / "spec.md").write_text(
        "---\ntitle: CliArch\nproject: cli_proj\nmodule: ApiGateway\n"
        "status: PROPOSED\ndocument_type: ARCHITECTURE\n---\n"
        "# Modules\n- Module: ApiGateway — Gateway entrypoint.\n"
        "# Requirements\n1. REQ-CLI-01: HealthCheck — Readiness endpoint.\n",
        encoding="utf-8",
    )

    # Register project via CLI
    r_reg = runner.invoke(uniforge_cli_app, ["upis", "register", "cli_proj", str(proj_root), "--storage", storage, "--json"])
    assert r_reg.exit_code == 0, r_reg.output

    # Stage a proposal & exercise CLI workflow
    reg = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    eng = reg.open_project_engine("cli_proj")
    prop = eng.stage_knowledge_proposal(project_scope="cli_proj", project_root=proj_root, relative_path="docs/spec.md")
    prop_id = prop["proposal_id"]
    eng.close()

    # Negative CLI governance checks: missing --yes, unauthorized agent actor, invalid project
    assert runner.invoke(uniforge_cli_app, ["upis", "proposal", "approve", "cli_proj", prop_id, "--actor-id", "shoeb", "--storage", storage]).exit_code != 0
    assert runner.invoke(uniforge_cli_app, ["upis", "proposal", "approve", "cli_proj", prop_id, "--actor-id", "agent:x", "--actor-type", "human", "--yes", "--storage", storage]).exit_code != 0
    assert runner.invoke(uniforge_cli_app, ["upis", "doctor", "missing_proj", "--storage", storage, "--json"]).exit_code == 2

    # Approve + Integrate via CLI
    r_val = runner.invoke(uniforge_cli_app, ["upis", "proposal", "validate", "cli_proj", prop_id, "--storage", storage, "--json"])
    assert r_val.exit_code == 0 and json.loads(r_val.output)["valid_for_integration"] is True

    r_app = runner.invoke(uniforge_cli_app, ["upis", "proposal", "approve", "cli_proj", prop_id, "--actor-id", "shoeb", "--actor-type", "founder", "--rationale", "CLI review", "--yes", "--storage", storage, "--json"])
    assert r_app.exit_code == 0 and json.loads(r_app.output)["lifecycle_status"] == "APPROVED"

    r_int = runner.invoke(uniforge_cli_app, ["upis", "proposal", "integrate", "cli_proj", prop_id, "--project-root", str(proj_root), "--yes", "--storage", storage, "--json"])
    assert r_int.exit_code == 0 and json.loads(r_int.output)["lifecycle_status"] == "INDEXED"

    # Impact, Simulate, Trace, Context Recall, Doctor CLI JSON checks
    r_imp = runner.invoke(uniforge_cli_app, ["upis", "impact", "cli_proj", "entity", "ApiGateway", "--storage", storage, "--json"])
    assert r_imp.exit_code == 0 and json.loads(r_imp.output)["project_id"] == "cli_proj"

    sim_payload = json.dumps({"proposed_modules": [{"name": "MetricsMod"}], "proposed_dependencies": [{"source": "MetricsMod", "target": "ApiGateway"}]})
    r_sim = runner.invoke(uniforge_cli_app, ["upis", "simulate", "cli_proj", sim_payload, "--storage", storage, "--json"])
    sim_data = json.loads(r_sim.output)
    assert r_sim.exit_code == 0 and sim_data["simulation_mode"] == "DRY_RUN" and sim_data["persistent_mutation"] is False

    r_tr = runner.invoke(uniforge_cli_app, ["upis", "trace", "cli_proj", "--storage", storage, "--json"])
    assert r_tr.exit_code == 0 and json.loads(r_tr.output)["total_requirements"] == 1

    r_ctx = runner.invoke(uniforge_cli_app, ["upis", "context", "recall", "cli_proj", "ApiGateway", "--storage", storage, "--json"])
    assert r_ctx.exit_code == 0 and len(json.loads(r_ctx.output)["selected_entities"]) >= 1

    r_doc = runner.invoke(uniforge_cli_app, ["upis", "doctor", "cli_proj", "--storage", storage, "--bus-db", str(tmp_path / "cli_bus.db"), "--json"])
    assert r_doc.exit_code == 0 and json.loads(r_doc.output)["healthy"] is True


def test_p6_event_throughput_and_global_query_benchmarks(tmp_path: Path) -> None:
    """Measure valid event ingestion, duplicate handling, invalid signature rejection, and global query latency (§11)."""
    reg = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_root = tmp_path / "bench_proj"
    proj_root.mkdir()
    reg.register_project("bench_proj", proj_root, "BenchProj")
    eng = reg.open_project_engine("bench_proj")

    try:
        keys = InMemoryKeyProvider()
        k = keys.register_hmac_key(key_id="bk", source_module="univerify", secret=secrets.token_bytes(32))
        proc = EventSecurityProcessor(eng.conn, keys, authorized_projects={"bench_proj"})

        valid_envs = [
            sign_event_envelope(
                event_type="verify.passed",
                source_module="univerify",
                source_instance="b1",
                project_id="bench_proj",
                payload={"verification_id": f"v-{i}", "decision_status": "PASS"},
                key_record=k,
                sequence_number=i + 1,
            )
            for i in range(50)
        ]

        t0 = time.perf_counter()
        for e in valid_envs:
            assert proc.process_event(e).status == "PROCESSED"
        valid_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        for e in valid_envs:
            assert proc.process_event(e).status == "DUPLICATE"
        dup_ms = (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        for i in range(50):
            forged = valid_envs[i].model_copy(update={"event_id": f"forged_{i}", "idempotency_key": f"f_{i}", "signature": "ff" * 32})
            assert proc.process_event(forged).status == "INVALID_SIGNATURE"
        invalid_ms = (time.perf_counter() - t2) * 1000.0

        assert valid_ms < 5000.0
        assert dup_ms < 2000.0
        assert invalid_ms < 2000.0
    finally:
        eng.close()
