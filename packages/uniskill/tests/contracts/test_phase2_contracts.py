import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError

from uniskill.contracts import (
    ContractPersistenceStore,
    DuplicateSkillVersionError,
    EvidenceRecord,
    EvidenceType,
    GovernanceApprovalDecision,
    LifecycleConcurrencyError,
    LifecycleTransitionError,
    ProvenanceRecord,
    SkillLifecycleMachine,
    SkillLifecycleState,
    SkillManifest,
    TrustTier,
    compute_artifact_digest,
    compute_manifest_digest,
    evaluate_trust_tier,
    verify_manifest_and_artifact,
)


class _ApproveGovPort:
    def __init__(self, *, approved: bool = True, human_approved: bool = True, expired: bool = False) -> None:
        self._approved = approved
        self._human_approved = human_approved
        self._expired = expired

    def request_skill_approval(self, *, skill_id, version, target_state, evidence_ids):
        exp = (
            datetime.now(timezone.utc) - timedelta(minutes=5)
            if self._expired
            else datetime.now(timezone.utc) + timedelta(hours=1)
        )
        return GovernanceApprovalDecision(
            approved=self._approved,
            decision_id="gov-dec-001",
            approver_id="unigov-policy-engine",
            human_approved=self._human_approved,
            reason="approved" if self._approved else "policy_denied",
            expires_at=exp,
        )


def _sample_manifest(**overrides) -> SkillManifest:
    base = {
        "skill_id": "billing-tx-guard",
        "name": "Billing Transaction Guard",
        "version": "1.2.0",
        "description": "Enforces atomic double-entry transactions for retail billing.",
        "author": "Shoeb Ahmad",
        "publisher": "uniai-core",
        "capabilities": ["kotlin.transactions", "ledger.verify"],
        "dependencies": [{"skill_id": "auto-paise-calculator", "version_constraint": ">=1.0.0"}],
        "runtime_requirements": {"python": ">=3.11"},
        "provenance": ProvenanceRecord(
            source_repo="https://github.com/UniAiOwner/UniForge-2.0",
            source_revision="1083db6",
            publisher_id="uniai-core",
            signature="sig-ed25519-valid",
        ),
    }
    base.update(overrides)
    return SkillManifest(**base)


class TestPhase2Contracts(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)
        self.skill_dir = self.base / "billing-tx-guard"
        (self.skill_dir / "scripts").mkdir(parents=True)
        (self.skill_dir / "SKILL.md").write_text("---\nname: billing-tx-guard\ndescription: >-\n  Billing.\n---\n")
        (self.skill_dir / "scripts" / "check.py").write_text("print('ok')\n")
        self.store = ContractPersistenceStore(self.base / "contracts.db")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_ws03_manifest_validation_and_canonical_digest(self):
        with self.assertRaises(ValidationError):
            _sample_manifest(skill_id="INVALID ID!")
        with self.assertRaises(ValidationError):
            _sample_manifest(version="not-a-semver")
        with self.assertRaises(ValidationError):
            _sample_manifest(capabilities=[])
        with self.assertRaises(ValidationError):
            _sample_manifest(dependencies=[{"skill_id": "BAD ID", "version_constraint": "^1.0.0"}])

        m1 = _sample_manifest()
        m2 = _sample_manifest()
        self.assertEqual(compute_manifest_digest(m1), compute_manifest_digest(m2))

    def test_ws03_artifact_digest_detects_modified_script_and_sig_failure(self):
        m = _sample_manifest()
        art = compute_artifact_digest(self.skill_dir)
        ok_res = verify_manifest_and_artifact(m, self.skill_dir, art.root_digest)
        self.assertTrue(ok_res.valid)

        # Modify an executable script inside scripts/ -> artifact digest must mismatch
        (self.skill_dir / "scripts" / "check.py").write_text("print('tampered')\n")
        bad_res = verify_manifest_and_artifact(m, self.skill_dir, art.root_digest)
        self.assertFalse(bad_res.valid)
        self.assertTrue(any("Artifact digest mismatch" in e for e in bad_res.errors))

        # Signature verification failure
        art2 = compute_artifact_digest(self.skill_dir)
        sig_fail = verify_manifest_and_artifact(
            m, self.skill_dir, art2.root_digest, signature_verifier=lambda _m, _d: False
        )
        self.assertFalse(sig_fail.valid)
        self.assertIn("Provenance signature verification failed.", sig_fail.errors)

    def test_ws03_duplicate_immutable_version_rejected(self):
        m = _sample_manifest()
        art = compute_artifact_digest(self.skill_dir)
        self.store.register_manifest(m, art.root_digest)
        with self.assertRaises(DuplicateSkillVersionError):
            self.store.register_manifest(m, art.root_digest)

    def test_ws04_illegal_transitions_and_fail_closed_governance(self):
        machine = SkillLifecycleMachine("billing-tx-guard", "1.2.0")
        with self.assertRaises(LifecycleTransitionError):
            machine.transition(SkillLifecycleState.AVAILABLE, evidence_ids=["e1"], governance_port=_ApproveGovPort())
        with self.assertRaises(LifecycleTransitionError):
            machine.transition(SkillLifecycleState.PARSED, evidence_ids=[])

        # Concurrency check
        with self.assertRaises(LifecycleConcurrencyError):
            machine.transition(SkillLifecycleState.PARSED, evidence_ids=["e1"], expected_version=99)

        # Revocation blocks normal transitions; reactivation requires human_approved=True
        machine.transition(SkillLifecycleState.REVOKED, reason="security_incident")
        with self.assertRaises(LifecycleTransitionError):
            machine.transition(SkillLifecycleState.AVAILABLE, evidence_ids=["e1"], governance_port=_ApproveGovPort())
        with self.assertRaises(LifecycleTransitionError):
            machine.reactivate_from_revoked(
                governance_port=_ApproveGovPort(human_approved=False),
                evidence_ids=["e-recheck"],
                actor_id="admin",
                reason="retry",
            )
        ev = machine.reactivate_from_revoked(
            governance_port=_ApproveGovPort(human_approved=True),
            evidence_ids=["e-recheck"],
            actor_id="admin",
            reason="remediated",
        )
        self.assertEqual(ev.to_state, SkillLifecycleState.DISCOVERED)

    def test_ws05_full_t4_lifecycle_persistence_and_append_only_audit(self):
        m = _sample_manifest()
        art = compute_artifact_digest(self.skill_dir)
        self.store.register_manifest(m, art.root_digest)
        gov = _ApproveGovPort()

        def _ev(eid: str, etype: EvidenceType) -> EvidenceRecord:
            return EvidenceRecord(
                evidence_id=eid,
                skill_id=m.skill_id,
                skill_version=m.version,
                evidence_type=etype,
                issuer_id="uniskill-ci",
                verifier_id="univerify-1",
                purpose=f"Verify {etype.value}",
                artifact_digest=art.root_digest,
            )

        steps = [
            (SkillLifecycleState.PARSED, [_ev("ev-1", EvidenceType.PARSE_VALIDATION)], None),
            (
                SkillLifecycleState.INTEGRITY_VERIFIED,
                [_ev("ev-3", EvidenceType.INTEGRITY_DIGEST), _ev("ev-4", EvidenceType.PROVENANCE_SIGNATURE)],
                None,
            ),
        ]
        self.store.transition_with_evidence(
            skill_id=m.skill_id,
            version=m.version,
            target_state=SkillLifecycleState.PARSED,
            new_evidence=[_ev("ev-1", EvidenceType.PARSE_VALIDATION)],
        )
        self.store.transition_with_evidence(
            skill_id=m.skill_id,
            version=m.version,
            target_state=SkillLifecycleState.IDENTIFIED,
            referenced_evidence_ids=["ev-1"],
        )
        self.store.transition_with_evidence(
            skill_id=m.skill_id,
            version=m.version,
            target_state=SkillLifecycleState.INTEGRITY_VERIFIED,
            new_evidence=[
                _ev("ev-2", EvidenceType.INTEGRITY_DIGEST),
                _ev("ev-3", EvidenceType.PROVENANCE_SIGNATURE),
            ],
        )
        self.store.transition_with_evidence(
            skill_id=m.skill_id,
            version=m.version,
            target_state=SkillLifecycleState.TRUST_VERIFIED,
            referenced_evidence_ids=["ev-2", "ev-3"],
        )
        self.store.transition_with_evidence(
            skill_id=m.skill_id,
            version=m.version,
            target_state=SkillLifecycleState.DEPENDENCIES_RESOLVED,
            new_evidence=[_ev("ev-4", EvidenceType.DEPENDENCY_RESOLUTION)],
        )
        self.store.transition_with_evidence(
            skill_id=m.skill_id,
            version=m.version,
            target_state=SkillLifecycleState.COMPATIBILITY_TESTED,
            new_evidence=[_ev("ev-5", EvidenceType.COMPATIBILITY_TEST)],
        )
        # Missing governance approval fails closed
        with self.assertRaises(LifecycleTransitionError):
            self.store.transition_with_evidence(
                skill_id=m.skill_id,
                version=m.version,
                target_state=SkillLifecycleState.GOVERNANCE_APPROVED,
                new_evidence=[_ev("ev-6", EvidenceType.GOVERNANCE_APPROVAL)],
                governance_port=None,
            )
        self.store.transition_with_evidence(
            skill_id=m.skill_id,
            version=m.version,
            target_state=SkillLifecycleState.GOVERNANCE_APPROVED,
            new_evidence=[_ev("ev-6", EvidenceType.GOVERNANCE_APPROVAL)],
            governance_port=gov,
        )
        self.store.transition_with_evidence(
            skill_id=m.skill_id,
            version=m.version,
            target_state=SkillLifecycleState.AVAILABLE,
            new_evidence=[_ev("ev-7", EvidenceType.INDEPENDENT_VERIFICATION)],
            governance_port=gov,
        )

        state = self.store.get_state(m.skill_id, m.version)
        self.assertEqual(state["current_state"], SkillLifecycleState.AVAILABLE)
        self.assertEqual(state["trust_tier"], TrustTier.T4_GOVERNANCE_VERIFIED)
        self.assertEqual(len(self.store.get_audit_history(m.skill_id, m.version)), 8)

        # Append-only trigger check
        with sqlite3.connect(self.store.db_path) as conn:
            with self.assertRaises(sqlite3.DatabaseError):
                conn.execute("DELETE FROM skill_audit_history")

        # Backup and restore round-trip
        backup_db = self.base / "backup.db"
        self.store.backup_to(backup_db)
        self.store.restore_from(backup_db)
        self.assertEqual(self.store.get_state(m.skill_id, m.version)["trust_tier"], TrustTier.T4_GOVERNANCE_VERIFIED)

        # Revoking evidence drops trust tier below T4
        self.store.revoke_evidence("ev-7", "stale_verification")
        tier_after = evaluate_trust_tier(
            self.store.list_evidence(m.skill_id, m.version),
            expected_artifact_digest=art.root_digest,
        )
        self.assertEqual(tier_after, TrustTier.T3_COMPATIBILITY_TESTED)
