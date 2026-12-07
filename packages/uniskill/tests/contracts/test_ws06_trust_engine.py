import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from typer.testing import CliRunner

from uniskill.cli import app
from uniskill.contracts import (
    ContractPersistenceStore,
    EvidenceRecord,
    EvidenceType,
    ProvenanceRecord,
    SkillLifecycleState,
    SkillManifest,
    TrustTier,
    compute_artifact_digest,
)
from uniskill.trust import (
    IntegrityState,
    PublisherRecord,
    PublisherStatus,
    SigningKeyRecord,
    SourceVerificationStatus,
    TrustInvalidationEvent,
    TrustPolicy,
    assess_skill_trust,
    handle_trust_invalidation,
    normalize_repo_url,
)


def _make_manifest(**overrides) -> SkillManifest:
    data = {
        "skill_id": "kotlin-tx-skill",
        "name": "Kotlin Transaction Skill",
        "version": "1.0.0",
        "description": "Safe SQLite and Room transaction patterns.",
        "author": "Shoeb Ahmad",
        "publisher": "uniai-core",
        "capabilities": ["kotlin.db", "transactions"],
        "required_permissions": ["workspace.read"],
        "provenance": ProvenanceRecord(
            source_repo="https://github.com/UniAiOwner/UniForge-2.0",
            source_revision="1bd2756",
            publisher_id="uniai-core",
            signature="valid-sig",
        ),
    }
    data.update(overrides)
    return SkillManifest(**data)


class TestWS06TrustEngine(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)
        self.skill_dir = self.base / "kotlin-tx-skill"
        (self.skill_dir / "scripts").mkdir(parents=True)
        (self.skill_dir / "SKILL.md").write_text("---\nname: kotlin-tx-skill\ndescription: >-\n  Tx.\n---\n")
        (self.skill_dir / "scripts" / "verify.py").write_text("print('ok')\n")
        self.art = compute_artifact_digest(self.skill_dir)
        now = datetime.now(timezone.utc)
        self.policy = TrustPolicy(
            trusted_publishers=frozenset({"uniai-core"}),
            trusted_repos=frozenset({"https://github.com/UniAiOwner/UniForge-2.0"}),
            allowed_permissions=frozenset({"workspace.read"}),
            required_trust_tier=TrustTier.T4_GOVERNANCE_VERIFIED,
            publisher_registry={
                "uniai-core": PublisherRecord(
                    publisher_id="uniai-core",
                    status=PublisherStatus.ACTIVE,
                    allowed_repos=frozenset({"https://github.com/UniAiOwner/UniForge-2.0"}),
                )
            },
            signing_keys={
                "key-1": SigningKeyRecord(
                    key_id="key-1",
                    publisher_id="uniai-core",
                    valid_from=now - timedelta(days=1),
                    expires_at=now + timedelta(days=30),
                ),
                "key-revoked": SigningKeyRecord(
                    key_id="key-revoked",
                    publisher_id="uniai-core",
                    valid_from=now - timedelta(days=1),
                    revoked=True,
                ),
            },
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def _full_evidence(self, manifest: SkillManifest) -> list[EvidenceRecord]:
        return [
            EvidenceRecord(
                evidence_id=f"ev-{et.value}",
                skill_id=manifest.skill_id,
                skill_version=manifest.version,
                evidence_type=et,
                issuer_id="uniskill",
                verifier_id="univerify",
                purpose=et.value,
                artifact_digest=self.art.root_digest,
            )
            for et in (
                EvidenceType.PARSE_VALIDATION,
                EvidenceType.INTEGRITY_DIGEST,
                EvidenceType.PROVENANCE_SIGNATURE,
                EvidenceType.DEPENDENCY_RESOLUTION,
                EvidenceType.COMPATIBILITY_TEST,
                EvidenceType.GOVERNANCE_APPROVAL,
                EvidenceType.INDEPENDENT_VERIFICATION,
            )
        ]

    def test_trusted_t4_skill_passes_with_deterministic_replay_and_persistence(self):
        m = _make_manifest()
        ev = self._full_evidence(m)
        r1 = assess_skill_trust(
            manifest=m,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=ev,
            lifecycle_state=SkillLifecycleState.AVAILABLE,
            policy=self.policy,
            declared_files={"SKILL.md", "scripts/verify.py"},
            signing_key_id="key-1",
        )
        r2 = assess_skill_trust(
            manifest=m,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=ev,
            lifecycle_state=SkillLifecycleState.AVAILABLE,
            policy=self.policy,
            declared_files={"SKILL.md", "scripts/verify.py"},
            signing_key_id="key-1",
        )
        self.assertTrue(r1.trusted)
        self.assertTrue(r1.admission_eligible)
        self.assertEqual(r1.integrity_state, IntegrityState.VERIFIED)
        self.assertEqual(r1.trust_tier, TrustTier.T4_GOVERNANCE_VERIFIED)
        self.assertEqual(r1.input_snapshot_hash, r2.input_snapshot_hash)
        self.assertEqual(r1.assessment_id, r2.assessment_id)

        # Persist and verify CLI trust commands
        db = self.base / "contracts.db"
        store = ContractPersistenceStore(db)
        store.register_manifest(m, self.art.root_digest)
        store.save_trust_assessment(r1)

        runner = CliRunner()
        res_verify = runner.invoke(app, ["trust", "verify", m.skill_id, "--version", m.version, "--db", str(db)])
        self.assertEqual(res_verify.exit_code, 0)
        res_explain = runner.invoke(app, ["trust", "explain", m.skill_id, "--version", m.version, "--db", str(db)])
        self.assertEqual(res_explain.exit_code, 0)
        self.assertIn("ELIGIBLE", res_explain.output)
        res_inspect = runner.invoke(app, ["trust", "inspect", m.skill_id, "--version", m.version, "--db", str(db)])
        self.assertEqual(res_inspect.exit_code, 0)
        self.assertIn("AVAILABLE", res_inspect.output)
        res_history = runner.invoke(app, ["trust", "history", m.skill_id, "--db", str(db)])
        self.assertEqual(res_history.exit_code, 0)
        self.assertIn('"count": 1', res_history.output)

    def test_revoked_signing_key_and_symlink_escape_blocked(self):
        m = _make_manifest()
        outside = self.base / "secret.txt"
        outside.write_text("secret", encoding="utf-8")
        (self.skill_dir / "scripts" / "escape.txt").symlink_to(outside)

        report = assess_skill_trust(
            manifest=m,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=self._full_evidence(m),
            lifecycle_state=SkillLifecycleState.GOVERNANCE_APPROVED,
            policy=self.policy,
            signing_key_id="key-revoked",
        )
        self.assertFalse(report.trusted)
        self.assertFalse(report.admission_eligible)
        self.assertEqual(report.integrity_state, IntegrityState.UNSUPPORTED)
        self.assertIn("TR_BLK_SIGNING_KEY_REVOKED_OR_EXPIRED", report.blocker_codes)
        self.assertIn("TR_BLK_FILESYSTEM_ESCAPE", report.blocker_codes)

    def test_transitive_revoked_dependency_blocks_parent_skill(self):
        dep_report = assess_skill_trust(
            manifest=_make_manifest(skill_id="dep-skill"),
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=[],
            lifecycle_state=SkillLifecycleState.REVOKED,
            policy=self.policy,
            signing_key_id="key-1",
        )
        parent = _make_manifest(
            dependencies=[{"skill_id": "dep-skill", "version_constraint": ">=1.0.0"}]
        )
        parent_report = assess_skill_trust(
            manifest=parent,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=self._full_evidence(parent),
            lifecycle_state=SkillLifecycleState.GOVERNANCE_APPROVED,
            policy=self.policy,
            available_dependency_versions={"dep-skill": "1.0.0"},
            dependency_trust_reports={"dep-skill": dep_report},
            signing_key_id="key-1",
        )
        self.assertFalse(parent_report.trusted)
        self.assertFalse(parent_report.dependencies_valid)
        self.assertIn("TR_BLK_DEPENDENCY_UNTRUSTED", parent_report.blocker_codes)

    def test_missing_evidence_blocks_trust_even_with_high_confidence(self):
        m = _make_manifest()
        partial_ev = self._full_evidence(m)[:3]
        report = assess_skill_trust(
            manifest=m,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=partial_ev,
            lifecycle_state=SkillLifecycleState.TRUST_VERIFIED,
            policy=self.policy,
            signing_key_id="key-1",
        )
        self.assertFalse(report.trusted)
        self.assertEqual(report.trust_tier, TrustTier.T2_INTEGRITY_VERIFIED)
        self.assertIn("TR_BLK_EVIDENCE_INCOMPLETE", report.blocker_codes)

    def test_source_indeterminate_url_normalization_and_resource_limits(self):
        self.assertEqual(
            normalize_repo_url("HTTPS://GitHub.com/UniAiOwner/UniForge-2.0.git/"),
            "https://github.com/uniaiai/uniforge-2.0".replace("uniaiai", "uniaiowner"),
        )

        class _IndeterminateSrc:
            def verify_source(self, *, source_repo, source_revision, expected_digest):
                return SourceVerificationStatus.INDETERMINATE

        m = _make_manifest(
            resource_requirements={"max_memory_mb": 4096, "max_cpu_seconds": 30, "network_required": False}
        )
        rep = assess_skill_trust(
            manifest=m,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=self._full_evidence(m),
            lifecycle_state=SkillLifecycleState.GOVERNANCE_APPROVED,
            policy=self.policy,
            signing_key_id="key-1",
            source_verifier=_IndeterminateSrc(),
        )
        self.assertFalse(rep.trusted)
        self.assertIn("TR_BLK_SOURCE_INDETERMINATE", rep.blocker_codes)
        self.assertIn("TR_BLK_RESOURCE_LIMIT_EXCEEDED", rep.blocker_codes)

    def test_trust_invalidation_and_reassessment_blocks_admission(self):
        m = _make_manifest()
        db = self.base / "inv.db"
        store = ContractPersistenceStore(db)
        store.register_manifest(m, self.art.root_digest)
        ev = self._full_evidence(m)
        store.transition_with_evidence(
            skill_id=m.skill_id,
            version=m.version,
            target_state=SkillLifecycleState.PARSED,
            new_evidence=ev,
        )
        store.revoke_evidence(ev[-1].evidence_id, "compromised_verification")
        out = handle_trust_invalidation(
            event=TrustInvalidationEvent(
                event_id="inv-001",
                skill_id=m.skill_id,
                version=m.version,
                trigger="EVIDENCE_REVOKED",
                reason="Independent verification revoked",
            ),
            store=store,
            manifest=m,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            lifecycle_state=SkillLifecycleState.AVAILABLE,
            policy=self.policy,
            signing_key_id="key-1",
        )
        self.assertTrue(out["admission_blocked"])
        self.assertTrue(out["requires_governance_review"])
        self.assertEqual(len(store.list_trust_assessments(m.skill_id, m.version)), 1)
