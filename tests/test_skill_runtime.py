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

        # 1. Default ports without human approval must fail closed (PENDING_APPROVAL)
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
        self.assertIn("PENDING_APPROVAL", fail_closed_trace.error or "")

        # 1b. Machine-authorized policy (require_human_approval=False) with default bwrap still fails closed
        machine_ports = build_live_skill_lifecycle_ports(
            self.root,
            memory_db_path=self.root / "mem_machine.db",
            require_human_approval=False,
        )
        bwrap_fail_trace = execute_governed_skill_lifecycle(
            correlation_id="live-corr-bwrap-fail",
            task_spec=spec,
            candidates=[cand],
            skill_dirs={"billing-skill": self.skill_dir},
            expected_digests={"billing-skill": self.art.root_digest},
            evidence_by_skill={"billing-skill": self.evidence},
            trust_policy=policy,
            script_by_skill={"billing-skill": str(self.skill_dir / "scripts" / "run.py")},
            **machine_ports,
        )
        self.assertFalse(bwrap_fail_trace.verified_success)
        self.assertEqual(bwrap_fail_trace.execution_status, "FAILED")

        # 2. Record genuine cryptographic human approval in .unigov/state.db, then full 4-pillar lifecycle succeeds
        from unigov.auth_provider import (
            TrustedKeyRegistry,
            authenticate_human_principal,
            create_key_record,
            generate_ed25519_keypair,
        )
        from unigov.credential_issuer import TrustedCredentialIssuer
        from unigov.governance_approvals import (
            create_approval_challenge,
            create_approval_request,
            record_human_decision,
        )
        from uniforge.skill_runtime import LiveUniGovPort

        ev_ids = [ev.evidence_id for ev in self.evidence]
        op_id = LiveUniGovPort.build_operation_id("billing-skill", "1.0.0", SkillLifecycleState.AVAILABLE)
        scope = LiveUniGovPort.build_scope("billing-skill", "1.0.0", SkillLifecycleState.AVAILABLE, ev_ids)
        state_db = self.root / ".unigov" / "state.db"
        req = create_approval_request(
            state_db,
            operation_id=op_id,
            operation_type="skill.lifecycle.transition",
            scope=scope,
            evidence_refs=ev_ids,
        )
        auth_dir = self.root / "ephemeral_auth"
        reg_path = auth_dir / "trusted_principals.json"
        pw = "runtime-test-pass-2026"
        p_priv, p_pub = generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id="rt-p1", passphrase=pw)
        i_priv, i_pub = generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id="rt-i1", passphrase=pw)
        TrustedKeyRegistry(reg_path).save_records([
            create_key_record(key_id="rt-p1", principal_id="shoeb-ahmad", principal_role="founder", issuer_id="unigov-rt-issuer", key_type="principal", public_key_bytes=p_pub),
            create_key_record(key_id="rt-i1", principal_id="unigov-rt-issuer", principal_role="founder", issuer_id="unigov-rt-issuer", key_type="issuer", public_key_bytes=i_pub),
        ])
        ch = create_approval_challenge(state_db, approval_request_id=req["approval_request_id"])
        assertion = authenticate_human_principal(
            challenge=ch,
            principal_id="shoeb-ahmad",
            principal_role="founder",
            key_id="rt-p1",
            private_key_path=p_priv,
            passphrase_reader=lambda _p: pw,
            enforce_tty=False,
        )
        cred = TrustedCredentialIssuer(
            issuer_id="unigov-rt-issuer",
            issuer_key_id="rt-i1",
            issuer_private_key_path=i_priv,
            registry_path=reg_path,
        ).issue_credential(challenge=ch, assertion=assertion, issuer_passphrase=pw, enforce_tty=False)
        record_human_decision(
            state_db,
            approval_request_id=req["approval_request_id"],
            operation_id=op_id,
            approver_id="shoeb-ahmad",
            approver_role="founder",
            approved=True,
            reason="Verified billing skill for live test",
            expected_scope=scope,
            credential=cred,
            registry_path=reg_path,
        )

        class _VerifiedTestBackend:
            @property
            def security_profile(self) -> str:
                return "verified-test-sandbox"

            def execute(self, request):
                return BackendResult(stdout="bwrap-ok\n")

        from univerify.artifact_verifier import (
            ArtifactExpectation,
            ArtifactOperation,
            TestExemptionPolicy,
            TrustedTaskExpectationSpec,
        )

        # 2a. Without trusted artifact spec, LiveUniVerifyPort must fail closed as INCONCLUSIVE (never VERIFIED_PASS)
        no_spec_ports = build_live_skill_lifecycle_ports(
            self.root,
            memory_db_path=self.root / "mem_no_spec.db",
            exec_backend=_VerifiedTestBackend(),
        )
        no_spec_trace = execute_governed_skill_lifecycle(
            correlation_id="live-corr-no-spec",
            task_spec=spec,
            candidates=[cand],
            skill_dirs={"billing-skill": self.skill_dir},
            expected_digests={"billing-skill": self.art.root_digest},
            evidence_by_skill={"billing-skill": self.evidence},
            trust_policy=policy,
            script_by_skill={"billing-skill": str(self.skill_dir / "scripts" / "run.py")},
            **no_spec_ports,
        )
        self.assertFalse(no_spec_trace.verified_success)
        self.assertEqual(no_spec_trace.verification_status, VerificationStatus.INCONCLUSIVE)

        # 2b. With trusted artifact spec + authorized exemption, full 4-pillar lifecycle succeeds
        trusted_spec = TrustedTaskExpectationSpec(
            task_id="T-LIVE-1",
            authorized_by="shoeb-ahmad",
            trust_source="uniforge-workflow",
            expected_artifacts=[
                ArtifactExpectation(
                    relative_path="scripts/run.py",
                    expected_operation=ArtifactOperation.UNCHANGED,
                )
            ],
        )
        exemption = TestExemptionPolicy(
            exempt=True,
            reason="Runtime smoke skill validated via sandboxed execution.",
            governance_decision_id=req["approval_request_id"],
            policy_authorized=True,
            scope="T-LIVE-1",
        )
        ports = build_live_skill_lifecycle_ports(
            self.root,
            memory_db_path=self.root / "mem.db",
            exec_backend=_VerifiedTestBackend(),
            verify_task_spec=trusted_spec,
            verify_test_exemption=exemption,
            trusted_workspace_root=self.skill_dir,
            trusted_workspace_id="ws-billing-skill",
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
