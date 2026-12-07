import tempfile
import unittest
from pathlib import Path

from uniskill.contracts import (
    EvidenceRecord,
    EvidenceType,
    GovernanceApprovalDecision,
    ProvenanceRecord,
    SkillLifecycleState,
    SkillManifest,
    TrustTier,
    compute_artifact_digest,
)
from uniskill.discovery import RegisteredSkillCandidate, TaskSpecification, analyze_task_specification, discover_and_route_skills
from uniskill.ecosystem import (
    ExecutionResponseContract,
    VerificationResultContract,
    VerificationStatus,
    execute_governed_skill_lifecycle,
)
from uniskill.evolution import (
    BenchmarkComparison,
    SkillEvolutionEngine,
    generate_verified_improvement_proposals,
)
from uniskill.orchestration import (
    AgentCapabilityProfile,
    SkillBenchmarkMetrics,
    adaptive_route_with_benchmarks,
    assign_skills_to_agents,
)
from uniskill.trust import TrustPolicy


class _GovPort:
    def __init__(self, approved: bool = True) -> None:
        self._approved = approved

    def request_skill_approval(self, *, skill_id, version, target_state, evidence_ids):
        return GovernanceApprovalDecision(
            approved=self._approved,
            decision_id="gov-1",
            approver_id="unigov",
            human_approved=True,
            reason="ok" if self._approved else "denied",
        )


class _ExecPort:
    def execute_isolated(self, request):
        return ExecutionResponseContract(executed=True, exit_code=0, stdout="done")


class _VerifyPort:
    def __init__(self, status=VerificationStatus.VERIFIED_PASS, independent=True) -> None:
        self._status = status
        self._independent = independent

    def verify_outcome(self, *, correlation_id, skill_id, skill_version, execution_response):
        return VerificationResultContract(
            status=self._status,
            verifier_id="univerify",
            evidence_id="ev-ver-1",
            summary="verified",
            independent=self._independent,
        )


class _MemPort:
    def __init__(self) -> None:
        self.recorded = []

    def record_experience(self, *, correlation_id, trace):
        self.recorded.append((correlation_id, trace))


class TestPhase6To8Lifecycle(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.skill_dir = Path(self.temp_dir.name) / "billing-skill"
        (self.skill_dir / "scripts").mkdir(parents=True)
        (self.skill_dir / "SKILL.md").write_text("---\nname: billing-skill\ndescription: >-\n  Billing.\n---\n")
        (self.skill_dir / "scripts" / "run.py").write_text("print('ok')\n")
        self.art = compute_artifact_digest(self.skill_dir)
        self.manifest = SkillManifest(
            skill_id="billing-skill",
            name="Billing Skill",
            version="1.0.0",
            description="Billing transaction verification.",
            author="Shoeb Ahmad",
            publisher="uniai-core",
            capabilities=["ledger.verify"],
            required_permissions=["workspace.read"],
            provenance=ProvenanceRecord(
                source_repo="https://github.com/UniAiOwner/UniForge-2.0",
                source_revision="7ea5834",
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
        self.policy = TrustPolicy(
            trusted_publishers=frozenset({"uniai-core"}),
            trusted_repos=frozenset({"https://github.com/UniAiOwner/UniForge-2.0"}),
            allowed_permissions=frozenset({"workspace.read"}),
        )
        self.cand = RegisteredSkillCandidate(
            manifest=self.manifest,
            lifecycle_state=SkillLifecycleState.AVAILABLE,
            trust_tier=TrustTier.T4_GOVERNANCE_VERIFIED,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_phase6_e2e_governed_lifecycle_and_fail_closed_boundaries(self):
        spec = TaskSpecification(
            task_id="T-300",
            objective="Verify billing ledger",
            required_capabilities=["ledger.verify"],
        )
        mem = _MemPort()
        trace = execute_governed_skill_lifecycle(
            correlation_id="corr-1",
            task_spec=spec,
            candidates=[self.cand],
            skill_dirs={"billing-skill": self.skill_dir},
            expected_digests={"billing-skill": self.art.root_digest},
            evidence_by_skill={"billing-skill": self.evidence},
            trust_policy=self.policy,
            governance_port=_GovPort(approved=True),
            uniexec_port=_ExecPort(),
            univerify_port=_VerifyPort(VerificationStatus.VERIFIED_PASS, independent=True),
            unimemory_port=mem,
        )
        self.assertTrue(trace.verified_success)
        self.assertEqual(trace.governance_decision_id, "gov-1")
        self.assertEqual(len(mem.recorded), 1)

        # Self-attestation (independent=False) must NOT yield verified_success
        self_att = execute_governed_skill_lifecycle(
            correlation_id="corr-2",
            task_spec=spec,
            candidates=[self.cand],
            skill_dirs={"billing-skill": self.skill_dir},
            expected_digests={"billing-skill": self.art.root_digest},
            evidence_by_skill={"billing-skill": self.evidence},
            trust_policy=self.policy,
            governance_port=_GovPort(approved=True),
            uniexec_port=_ExecPort(),
            univerify_port=_VerifyPort(VerificationStatus.VERIFIED_PASS, independent=False),
        )
        self.assertFalse(self_att.verified_success)
        self.assertEqual(self_att.verification_status, VerificationStatus.INCONCLUSIVE)

    def test_phase7_verified_learning_and_governed_evolution(self):
        spec = TaskSpecification(task_id="T-301", objective="Verify ledger", required_capabilities=["ledger.verify"])
        failed_trace = execute_governed_skill_lifecycle(
            correlation_id="corr-fail",
            task_spec=spec,
            candidates=[self.cand],
            skill_dirs={"billing-skill": self.skill_dir},
            expected_digests={"billing-skill": self.art.root_digest},
            evidence_by_skill={"billing-skill": self.evidence},
            trust_policy=self.policy,
            governance_port=_GovPort(approved=True),
            uniexec_port=_ExecPort(),
            univerify_port=_VerifyPort(VerificationStatus.VERIFIED_FAIL, independent=True),
        )
        proposals = generate_verified_improvement_proposals(
            skill_id="billing-skill",
            skill_version="1.0.0",
            traces=[failed_trace],
        )
        self.assertEqual(len(proposals), 1)
        self.assertTrue(proposals[0].requires_governance_approval)

        evo = SkillEvolutionEngine()
        evo.register_baseline("billing-skill", "1.0.0")
        reg_res = evo.evaluate_and_promote(
            skill_id="billing-skill",
            comparison=BenchmarkComparison(
                baseline_version="1.0.0",
                candidate_version="1.1.0",
                baseline_pass_rate=0.9,
                candidate_pass_rate=0.8,
                security_passed=True,
                compatibility_passed=True,
                regression_detected=True,
            ),
            governance_port=_GovPort(True),
            evidence_ids=["ev-1"],
        )
        self.assertFalse(reg_res.promoted)

        promo_res = evo.evaluate_and_promote(
            skill_id="billing-skill",
            comparison=BenchmarkComparison(
                baseline_version="1.0.0",
                candidate_version="1.1.0",
                baseline_pass_rate=0.9,
                candidate_pass_rate=0.98,
                security_passed=True,
                compatibility_passed=True,
                regression_detected=False,
            ),
            governance_port=_GovPort(True),
            evidence_ids=["ev-1"],
        )
        self.assertTrue(promo_res.promoted)
        self.assertEqual(promo_res.active_version, "1.1.0")

        rb = evo.rollback("billing-skill", "1.0.0")
        self.assertEqual(rb.active_version, "1.0.0")

    def test_phase8_multi_agent_orchestration_and_adaptive_routing(self):
        profile = analyze_task_specification(
            TaskSpecification(task_id="T-302", objective="Verify billing", required_capabilities=["ledger.verify"])
        )
        routing = adaptive_route_with_benchmarks(
            profile=profile,
            candidates=[self.cand],
            benchmarks={
                "billing-skill@1.0.0": SkillBenchmarkMetrics(
                    skill_id="billing-skill",
                    version="1.0.0",
                    accuracy=0.96,
                    reliability=0.98,
                    avg_latency_ms=42.0,
                    failure_rate=0.02,
                    sample_count=20,
                )
            },
            allowed_permissions={"workspace.read"},
        )
        self.assertTrue(routing.sufficient_expertise)
        plan = assign_skills_to_agents(
            task_id="T-302",
            routing=routing,
            agents=[
                AgentCapabilityProfile(
                    agent_id="agent-ledger",
                    role="Ledger Verifier",
                    supported_capabilities={"ledger.verify"},
                )
            ],
        )
        self.assertTrue(plan.valid)
        self.assertEqual(plan.assignments[0].agent_id, "agent-ledger")
