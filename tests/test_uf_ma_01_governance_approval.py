"""UF-MA-01: Positive, Negative, and Integration Tests for Governance Approval Integrity."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from uniforge.skill_runtime import LiveUniGovPort
from unigov.auth_provider import (
    TrustedKeyRegistry,
    authenticate_human_principal,
    create_key_record,
    generate_ed25519_keypair,
)
from unigov.credential_issuer import DEFAULT_CREDENTIAL_TTL_SECONDS, TrustedCredentialIssuer
from unigov.db import get_db, init_workspace_folders
from unigov.governance_approvals import (
    GovernanceApprovalError,
    create_approval_challenge,
    create_approval_request,
    evaluate_governance_approval,
    record_human_decision,
    revoke_approval,
)
from uniskill.contracts.lifecycle import (
    GovernanceApprovalDecision,
    HumanApprovalStatus,
    PolicyAuthorizationStatus,
    SkillLifecycleMachine,
    SkillLifecycleState,
)


class TestUFMA01GovernanceApprovalIntegrity(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        init_workspace_folders(self.root)
        get_db(self.root, require_init=False).close()
        self.db_path = self.root / ".unigov" / "state.db"
        self.port = LiveUniGovPort(self.root, require_human_approval=True)
        self.auth_dir = self.root / "ephemeral_auth"
        self.registry_path = self.auth_dir / "trusted_principals.json"
        self.passphrase = "test-founder-pass-2026"
        self.p_priv, p_pub = generate_ed25519_keypair(
            key_dir=self.auth_dir / "keys",
            key_id="test-principal-1",
            passphrase=self.passphrase,
        )
        self.i_priv, i_pub = generate_ed25519_keypair(
            key_dir=self.auth_dir / "keys",
            key_id="test-issuer-1",
            passphrase=self.passphrase,
        )
        TrustedKeyRegistry(self.registry_path).save_records(
            [
                create_key_record(
                    key_id="test-principal-1",
                    principal_id="shoeb-ahmad",
                    principal_role="founder",
                    issuer_id="unigov-test-issuer",
                    key_type="principal",
                    public_key_bytes=p_pub,
                ),
                create_key_record(
                    key_id="test-issuer-1",
                    principal_id="unigov-test-issuer",
                    principal_role="founder",
                    issuer_id="unigov-test-issuer",
                    key_type="issuer",
                    public_key_bytes=i_pub,
                ),
            ]
        )
        self.issuer = TrustedCredentialIssuer(
            issuer_id="unigov-test-issuer",
            issuer_key_id="test-issuer-1",
            issuer_private_key_path=self.i_priv,
            registry_path=self.registry_path,
        )

    def _issue_cred(self, approval_request_id: str, ttl_seconds: int = DEFAULT_CREDENTIAL_TTL_SECONDS):
        ch = create_approval_challenge(self.db_path, approval_request_id=approval_request_id)
        assertion = authenticate_human_principal(
            challenge=ch,
            principal_id="shoeb-ahmad",
            principal_role="founder",
            key_id="test-principal-1",
            private_key_path=self.p_priv,
            passphrase_reader=lambda _p: self.passphrase,
            enforce_tty=False,
        )
        return self.issuer.issue_credential(
            challenge=ch,
            assertion=assertion,
            issuer_passphrase=self.passphrase,
            enforce_tty=False,
            ttl_seconds=ttl_seconds,
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_missing_human_approval_fails_closed_as_pending(self) -> None:
        dec = self.port.request_skill_approval(
            skill_id="invoice-check",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1"],
        )
        self.assertFalse(dec.approved)
        self.assertFalse(dec.human_approved)
        self.assertFalse(dec.is_valid())
        self.assertFalse(dec.is_human_approval_authentic())
        self.assertEqual(dec.policy_status, PolicyAuthorizationStatus.POLICY_REQUIRES_HUMAN_APPROVAL)
        self.assertEqual(dec.human_approval_status, HumanApprovalStatus.PENDING_APPROVAL)
        self.assertNotEqual(dec.approver_id, "unigov-policy-engine")
        self.assertIsNotNone(dec.approval_request_id)

    def test_genuine_human_approval_succeeds_and_records_audit_evidence(self) -> None:
        pending = self.port.request_skill_approval(
            skill_id="invoice-check",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1", "ev-2"],
        )
        op_id = LiveUniGovPort.build_operation_id("invoice-check", "1.0.0", SkillLifecycleState.AVAILABLE)
        scope = LiveUniGovPort.build_scope("invoice-check", "1.0.0", SkillLifecycleState.AVAILABLE, ["ev-1", "ev-2"])

        cred = self._issue_cred(pending.approval_request_id)
        record_human_decision(
            self.db_path,
            approval_request_id=pending.approval_request_id,
            operation_id=op_id,
            approver_id="shoeb-ahmad",
            approver_role="founder",
            approved=True,
            reason="Reviewed skill manifest and tests",
            expected_scope=scope,
            credential=cred,
            registry_path=self.registry_path,
        )

        approved = self.port.request_skill_approval(
            skill_id="invoice-check",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1", "ev-2"],
        )
        self.assertTrue(approved.approved)
        self.assertTrue(approved.human_approved)
        self.assertTrue(approved.is_valid())
        self.assertTrue(approved.is_human_approval_authentic())
        self.assertEqual(approved.approver_id, "shoeb-ahmad")
        self.assertEqual(approved.approver_role, "founder")
        self.assertEqual(approved.human_approval_status, HumanApprovalStatus.HUMAN_APPROVED)
        self.assertEqual(approved.operation_id, op_id)
        self.assertIsNotNone(approved.decision_timestamp)
        self.assertEqual(approved.evidence_refs, ["ev-1", "ev-2"])

        conn = sqlite3.connect(self.db_path)
        audits = conn.execute(
            "SELECT check_type, passed FROM audit_logs WHERE task_id = ? ORDER BY rowid",
            (op_id,),
        ).fetchall()
        conn.close()
        self.assertTrue(any(row[0] == "GOV_HUMAN_APPROVED_CRYPTO" and row[1] == 1 for row in audits))

    def test_machine_policy_authorization_never_sets_human_approved(self) -> None:
        machine_port = LiveUniGovPort(self.root, require_human_approval=False)
        dec = machine_port.request_skill_approval(
            skill_id="read-only-helper",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1"],
        )
        self.assertTrue(dec.approved)
        self.assertTrue(dec.is_valid())
        self.assertFalse(dec.human_approved)
        self.assertFalse(dec.is_human_approval_authentic())
        self.assertEqual(dec.policy_status, PolicyAuthorizationStatus.POLICY_ALLOWED)
        self.assertEqual(dec.human_approval_status, HumanApprovalStatus.NOT_REQUIRED)
        self.assertEqual(dec.approver_id, "unigov-policy-engine")

    def test_machine_actor_cannot_issue_human_approval(self) -> None:
        pending = self.port.request_skill_approval(
            skill_id="s1",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1"],
        )
        op_id = LiveUniGovPort.build_operation_id("s1", "1.0.0", SkillLifecycleState.AVAILABLE)

        for bad_actor in ("unigov-policy-engine", "system", "auto", ""):
            with self.assertRaises(GovernanceApprovalError):
                record_human_decision(
                    self.db_path,
                    approval_request_id=pending.approval_request_id,
                    operation_id=op_id,
                    approver_id=bad_actor,
                    approver_role="founder",
                    approved=True,
                )

    def test_unauthorized_role_rejected(self) -> None:
        pending = self.port.request_skill_approval(
            skill_id="s1",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1"],
        )
        op_id = LiveUniGovPort.build_operation_id("s1", "1.0.0", SkillLifecycleState.AVAILABLE)
        with self.assertRaises(GovernanceApprovalError):
            record_human_decision(
                self.db_path,
                approval_request_id=pending.approval_request_id,
                operation_id=op_id,
                approver_id="random-user",
                approver_role="guest",
                approved=True,
            )

    def test_approval_for_other_operation_or_scope_rejected(self) -> None:
        pending = self.port.request_skill_approval(
            skill_id="s1",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1"],
        )
        op_id = LiveUniGovPort.build_operation_id("s1", "1.0.0", SkillLifecycleState.AVAILABLE)
        other_op = LiveUniGovPort.build_operation_id("s2", "1.0.0", SkillLifecycleState.AVAILABLE)

        with self.assertRaises(GovernanceApprovalError):
            record_human_decision(
                self.db_path,
                approval_request_id=pending.approval_request_id,
                operation_id=other_op,
                approver_id="shoeb-ahmad",
                approver_role="founder",
                approved=True,
            )

        with self.assertRaises(GovernanceApprovalError):
            record_human_decision(
                self.db_path,
                approval_request_id=pending.approval_request_id,
                operation_id=op_id,
                approver_id="shoeb-ahmad",
                approver_role="founder",
                approved=True,
                expected_scope={"skill_id": "tampered"},
            )

    def test_human_rejection_blocks_lifecycle_promotion(self) -> None:
        pending = self.port.request_skill_approval(
            skill_id="s1",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1"],
        )
        op_id = LiveUniGovPort.build_operation_id("s1", "1.0.0", SkillLifecycleState.AVAILABLE)
        cred = self._issue_cred(pending.approval_request_id)
        record_human_decision(
            self.db_path,
            approval_request_id=pending.approval_request_id,
            operation_id=op_id,
            approver_id="shoeb-ahmad",
            approver_role="founder",
            approved=False,
            reason="Unsafe shell pattern",
            credential=cred,
            registry_path=self.registry_path,
        )
        rejected = self.port.request_skill_approval(
            skill_id="s1",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1"],
        )
        self.assertFalse(rejected.approved)
        self.assertFalse(rejected.is_valid())
        self.assertEqual(rejected.human_approval_status, HumanApprovalStatus.HUMAN_REJECTED)

        machine = SkillLifecycleMachine("s1", "1.0.0", initial_state=SkillLifecycleState.COMPATIBILITY_TESTED)
        with self.assertRaises(ValueError):
            machine.transition(
                SkillLifecycleState.GOVERNANCE_APPROVED,
                evidence_ids=["ev-1"],
                governance_port=self.port,
            )

    def test_expired_and_revoked_approvals_are_rejected(self) -> None:
        op_id = LiveUniGovPort.build_operation_id("s1", "1.0.0", SkillLifecycleState.AVAILABLE)
        scope = LiveUniGovPort.build_scope("s1", "1.0.0", SkillLifecycleState.AVAILABLE, ["ev-1"])
        req = create_approval_request(
            self.db_path,
            operation_id=op_id,
            operation_type="skill.lifecycle.transition",
            scope=scope,
            evidence_refs=["ev-1"],
        )
        future = datetime.now(timezone.utc) + timedelta(seconds=30)
        cred = self._issue_cred(req["approval_request_id"], ttl_seconds=30)
        record_human_decision(
            self.db_path,
            approval_request_id=req["approval_request_id"],
            operation_id=op_id,
            approver_id="shoeb-ahmad",
            approver_role="founder",
            approved=True,
            expires_at=future,
            credential=cred,
            registry_path=self.registry_path,
        )
        # Evaluate past expiry
        expired = evaluate_governance_approval(
            self.db_path,
            operation_id=op_id,
            operation_type="skill.lifecycle.transition",
            scope=scope,
            evidence_ids=["ev-1"],
            require_human_approval=True,
            now=future + timedelta(seconds=5),
        )
        self.assertFalse(expired["approved"])
        self.assertEqual(expired["human_approval_status"], "APPROVAL_EXPIRED")

        # Revoke and verify fail-closed
        revoke_approval(
            self.db_path,
            approval_request_id=req["approval_request_id"],
            revoked_by="shoeb-ahmad",
            reason="Superseded",
        )
        revoked = self.port.request_skill_approval(
            skill_id="s1",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1"],
        )
        self.assertFalse(revoked.approved)
        self.assertEqual(revoked.human_approval_status, HumanApprovalStatus.APPROVAL_REVOKED)

    def test_synthetic_policy_decision_cannot_pass_human_required_invariant(self) -> None:
        synthetic = GovernanceApprovalDecision(
            approved=True,
            decision_id="fake-1",
            approver_id="unigov-policy-engine",
            human_approved=False,
            policy_status=PolicyAuthorizationStatus.POLICY_REQUIRES_HUMAN_APPROVAL,
            human_approval_status=HumanApprovalStatus.PENDING_APPROVAL,
        )
        self.assertFalse(synthetic.is_valid())
        self.assertFalse(synthetic.is_human_approval_authentic())

    def test_backend_unavailable_fails_closed(self) -> None:
        missing_root = self.root / "nonexistent"
        missing_port = LiveUniGovPort(missing_root, require_human_approval=True)
        dec = missing_port.request_skill_approval(
            skill_id="s1",
            version="1.0.0",
            target_state=SkillLifecycleState.AVAILABLE,
            evidence_ids=["ev-1"],
        )
        self.assertFalse(dec.approved)
        self.assertFalse(dec.human_approved)
        self.assertFalse(dec.is_valid())
