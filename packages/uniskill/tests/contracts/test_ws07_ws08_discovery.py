import unittest

from uniskill.contracts import ProvenanceRecord, SkillLifecycleState, SkillManifest, TrustTier
from uniskill.discovery import (
    ComplexityLevel,
    RegisteredSkillCandidate,
    RiskLevel,
    TaskSpecification,
    analyze_task_specification,
    discover_and_route_skills,
)


def _cand(
    skill_id: str,
    version: str,
    caps: list[str],
    *,
    state: SkillLifecycleState = SkillLifecycleState.AVAILABLE,
    tier: TrustTier = TrustTier.T4_GOVERNANCE_VERIFIED,
    success_rate: float = 0.95,
    perms: list[str] | None = None,
) -> RegisteredSkillCandidate:
    m = SkillManifest(
        skill_id=skill_id,
        name=skill_id,
        version=version,
        description=f"Skill {skill_id}",
        author="Shoeb Ahmad",
        publisher="uniai-core",
        capabilities=caps,
        required_permissions=perms or ["workspace.read"],
        provenance=ProvenanceRecord(
            source_repo="https://github.com/UniAiOwner/UniForge-2.0",
            source_revision="1bd2756",
            publisher_id="uniai-core",
        ),
    )
    return RegisteredSkillCandidate(
        manifest=m,
        lifecycle_state=state,
        trust_tier=tier,
        historical_success_rate=success_rate,
    )


class TestWS07WS08Discovery(unittest.TestCase):
    def test_ws07_task_understanding_and_ambiguity(self):
        spec = TaskSpecification(
            task_id="T-101",
            objective="Fix duplicate billing invoice generation in Kotlin Room transaction",
            expected_outputs=["Atomic transaction fix", "Regression tests"],
            constraints=["Law ACC-001 integer paise"],
        )
        profile = analyze_task_specification(spec)
        self.assertEqual(profile.risk_level, RiskLevel.HIGH)
        self.assertEqual(profile.complexity, ComplexityLevel.COMPLEX)
        self.assertIn("kotlin.transactions", profile.required_capabilities)
        self.assertIn("ledger.verify", profile.required_capabilities)
        self.assertIn("python.testing", profile.required_capabilities)
        self.assertFalse(profile.ambiguous)

        terse = analyze_task_specification(TaskSpecification(task_id="T-102", objective="Do it"))
        self.assertTrue(terse.ambiguous)

    def test_ws08_deterministic_routing_filters_revoked_and_untrusted(self):
        profile = analyze_task_specification(
            TaskSpecification(
                task_id="T-103",
                objective="Verify billing ledger transactions",
                required_capabilities=["kotlin.transactions", "ledger.verify"],
            )
        )
        candidates = [
            _cand("kotlin-tx", "1.0.0", ["kotlin.transactions"], success_rate=0.98),
            _cand("ledger-check", "1.0.0", ["ledger.verify"], success_rate=0.92),
            _cand("revoked-tx", "1.0.0", ["kotlin.transactions"], state=SkillLifecycleState.REVOKED),
            _cand("untrusted-tx", "1.0.0", ["kotlin.transactions"], tier=TrustTier.T1_PARSED),
            _cand("greedy-tx", "1.0.0", ["kotlin.transactions"], perms=["network.egress"]),
        ]
        d1 = discover_and_route_skills(
            profile=profile,
            candidates=candidates,
            allowed_permissions={"workspace.read"},
        )
        d2 = discover_and_route_skills(
            profile=profile,
            candidates=candidates,
            allowed_permissions={"workspace.read"},
        )
        self.assertEqual(d1.model_dump(), d2.model_dump())
        self.assertTrue(d1.sufficient_expertise)
        selected_ids = [s.skill_id for s in d1.selected_skills]
        self.assertEqual(sorted(selected_ids), ["kotlin-tx", "ledger-check"])
        rejected_ids = {r.skill_id for r in d1.rejected_candidates}
        self.assertEqual(rejected_ids, {"revoked-tx", "untrusted-tx", "greedy-tx"})
