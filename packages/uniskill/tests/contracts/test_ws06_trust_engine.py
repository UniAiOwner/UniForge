import tempfile
import unittest
from pathlib import Path

from uniskill.contracts import (
    EvidenceRecord,
    EvidenceType,
    ProvenanceRecord,
    SkillLifecycleState,
    SkillManifest,
    TrustTier,
    compute_artifact_digest,
)
from uniskill.trust import TrustPolicy, assess_skill_trust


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
        self.skill_dir = Path(self.temp_dir.name) / "kotlin-tx-skill"
        (self.skill_dir / "scripts").mkdir(parents=True)
        (self.skill_dir / "SKILL.md").write_text("---\nname: kotlin-tx-skill\ndescription: >-\n  Tx.\n---\n")
        (self.skill_dir / "scripts" / "verify.py").write_text("print('ok')\n")
        self.art = compute_artifact_digest(self.skill_dir)
        self.policy = TrustPolicy(
            trusted_publishers=frozenset({"uniai-core"}),
            trusted_repos=frozenset({"https://github.com/UniAiOwner/UniForge-2.0"}),
            allowed_permissions=frozenset({"workspace.read"}),
            required_trust_tier=TrustTier.T4_GOVERNANCE_VERIFIED,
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

    def test_trusted_t4_skill_passes_with_explainable_report(self):
        m = _make_manifest()
        report = assess_skill_trust(
            manifest=m,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=self._full_evidence(m),
            lifecycle_state=SkillLifecycleState.AVAILABLE,
            policy=self.policy,
            declared_files={"SKILL.md", "scripts/verify.py"},
        )
        self.assertTrue(report.trusted)
        self.assertEqual(report.trust_tier, TrustTier.T4_GOVERNANCE_VERIFIED)
        self.assertEqual(report.confidence_score, 100.0)
        self.assertEqual(report.failed_checks, [])

    def test_untrusted_origin_undeclared_file_and_revoked_skill_rejected(self):
        m = _make_manifest(
            provenance=ProvenanceRecord(
                source_repo="https://evil.example/repo",
                source_revision="deadbeef",
                publisher_id="unknown-actor",
            )
        )
        (self.skill_dir / "scripts" / "undeclared.py").write_text("print('sneaky')\n")
        report = assess_skill_trust(
            manifest=m,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=self._full_evidence(m),
            lifecycle_state=SkillLifecycleState.REVOKED,
            policy=self.policy,
            declared_files={"SKILL.md", "scripts/verify.py"},
        )
        self.assertFalse(report.trusted)
        self.assertFalse(report.provenance_valid)
        self.assertFalse(report.integrity_valid)
        self.assertIn("lifecycle.not_revoked", report.failed_checks)

    def test_missing_evidence_blocks_trust_even_with_high_confidence(self):
        m = _make_manifest()
        partial_ev = self._full_evidence(m)[:3]  # T2 only, missing T3/T4 evidence
        report = assess_skill_trust(
            manifest=m,
            skill_dir=self.skill_dir,
            expected_artifact_digest=self.art.root_digest,
            evidence_records=partial_ev,
            lifecycle_state=SkillLifecycleState.TRUST_VERIFIED,
            policy=self.policy,
        )
        self.assertFalse(report.trusted)
        self.assertEqual(report.trust_tier, TrustTier.T2_INTEGRITY_VERIFIED)
        self.assertGreater(report.confidence_score, 70.0)
        self.assertIn("evidence.trust_tier_gate", report.failed_checks)
