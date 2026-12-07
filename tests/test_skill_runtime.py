import tempfile
import unittest
from pathlib import Path

from uniforge.skill_runtime import build_live_skill_lifecycle_ports
from unigov.db import get_db, init_workspace_folders
from uniskill.contracts import (
    EvidenceRecord,
    EvidenceType,
    ProvenanceRecord,
    SkillLifecycleState,
    SkillManifest,
    TrustTier,
    compute_artifact_digest,
)
from uniskill.discovery import RegisteredSkillCandidate, TaskSpecification
from uniskill.ecosystem import VerificationStatus, execute_governed_skill_lifecycle
from uniskill.runner import create_bwrap_uniexec_adapter
from uniskill.trust import TrustPolicy


class TestLiveSkillRuntimeAdapters(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        init_workspace_folders(self.root)
        get_db(self.root, require_init=False).close()
        self.skill_dir = self.root / "billing-skill"
        (self.skill_dir / "scripts").mkdir(parents=True)
        (self.skill_dir / "SKILL.md").write_text("---\nname: billing-skill\ndescription: >-\n  Billing.\n---\n")
        (self.skill_dir / "scripts" / "run.py").write_text("print('bwrap-ok')\n")
        self.art = compute_artifact_digest(self.skill_dir)
        self.manifest = SkillManifest(
            skill_id="billing-skill",
            name="Billing Skill",
            version="1.0.0",
            description="Billing transaction check.",
            author="Shoeb Ahmad",
            publisher="uniai-core",
            capabilities=["ledger.verify"],
            required_permissions=["workspace.read"],
            provenance=ProvenanceRecord(
                source_repo="https://github.com/UniAiOwner/UniForge-2.0",
                source_revision="9846069",
                publisher_id="uniai-core",
            ),
        )
        self.evidence = [
            EvidenceRecord(
                evidence_id=f"ev-{et.value}",
                skill_id="billing-skill",
                skill_version="1.0.0",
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

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_live_bwrap_fails_closed_and_full_ecosystem_ports_pass_with_backend(self):
        from uniexec.backend import BackendResult

        adapter = create_bwrap_uniexec_adapter()
        self.assertIsNotNone(adapter)

        cand = RegisteredSkillCandidate(
            manifest=self.manifest,
            lifecycle_state=SkillLifecycleState.AVAILABLE,
            trust_tier=TrustTier.T4_GOVERNANCE_VERIFIED,
        )
        policy = TrustPolicy(
            trusted_publishers=frozenset({"uniai-core"}),
            trusted_repos=frozenset({"https://github.com/UniAiOwner/UniForge-2.0"}),
            allowed_permissions=frozenset({"workspace.read"}),
        )
        spec = TaskSpecification(
            task_id="T-LIVE-1",
            objective="Verify billing ledger",
            required_capabilities=["ledger.verify"],
        )

        # 1. Default LinuxBubblewrapBackend without experimental opt-in must fail closed
        default_ports = build_live_skill_lifecycle_ports(
            self.root,
            memory_db_path=self.root / "mem_default.db",
        )
        fail_closed_trace = execute_governed_skill_lifecycle(
            correlation_id="live-corr-fail-closed",
            task_spec=spec,
            candidates=[cand],
            skill_dirs={"billing-skill": self.skill_dir},
            expected_digests={"billing-skill": self.art.root_digest},
            evidence_by_skill={"billing-skill": self.evidence},
            trust_policy=policy,
            script_by_skill={"billing-skill": str(self.skill_dir / "scripts" / "run.py")},
            **default_ports,
        )
        self.assertFalse(fail_closed_trace.verified_success)
        self.assertEqual(fail_closed_trace.execution_status, "FAILED")

        # 2. With verified UniExec ExecutionBackend, full 4-pillar lifecycle succeeds
        class _VerifiedTestBackend:
            @property
            def security_profile(self) -> str:
                return "verified-test-sandbox"

            def execute(self, request):
                return BackendResult(stdout="bwrap-ok\n")

        ports = build_live_skill_lifecycle_ports(
            self.root,
            memory_db_path=self.root / "mem.db",
            exec_backend=_VerifiedTestBackend(),
        )
        trace = execute_governed_skill_lifecycle(
            correlation_id="live-corr-1",
            task_spec=spec,
            candidates=[cand],
            skill_dirs={"billing-skill": self.skill_dir},
            expected_digests={"billing-skill": self.art.root_digest},
            evidence_by_skill={"billing-skill": self.evidence},
            trust_policy=policy,
            script_by_skill={"billing-skill": str(self.skill_dir / "scripts" / "run.py")},
            **ports,
        )
        self.assertTrue(trace.verified_success, trace.error)
        self.assertEqual(trace.execution_status, "SUCCESS")
        self.assertEqual(trace.verification_status, VerificationStatus.VERIFIED_PASS)
