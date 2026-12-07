import unittest

from uniskill.composition import SkillIOContract, build_composition_plan
from uniskill.contracts import ProvenanceRecord, SkillDependency, SkillManifest
from uniskill.dependencies import resolve_skill_dependencies


def _m(skill_id: str, version: str, deps: list[tuple[str, str]] | None = None) -> SkillManifest:
    return SkillManifest(
        skill_id=skill_id,
        name=skill_id,
        version=version,
        description=f"Manifest {skill_id}",
        author="Shoeb Ahmad",
        publisher="uniai-core",
        capabilities=[f"cap.{skill_id}"],
        dependencies=[SkillDependency(skill_id=d, version_constraint=c) for d, c in (deps or [])],
        provenance=ProvenanceRecord(
            source_repo="https://github.com/UniAiOwner/UniForge-2.0",
            source_revision="1bd2756",
            publisher_id="uniai-core",
        ),
    )


class TestWS09WS10Composition(unittest.TestCase):
    def test_ws09_resolves_transitive_deps_and_detects_cycles(self):
        manifests = {
            "billing-fix": [_m("billing-fix", "1.0.0", [("tx-guard", ">=1.0.0"), ("test-gen", "^1.0.0")])],
            "tx-guard": [_m("tx-guard", "1.1.0", [("paise-math", ">=1.0.0")])],
            "test-gen": [_m("test-gen", "1.2.0")],
            "paise-math": [_m("paise-math", "1.0.0"), _m("paise-math", "2.0.0")],
        }
        rep = resolve_skill_dependencies(root_skill_ids=["billing-fix"], available_manifests=manifests)
        self.assertTrue(rep.valid)
        self.assertEqual(rep.resolved_versions["paise-math"], "2.0.0")
        self.assertEqual(rep.topological_order[-1], "billing-fix")

        # Cycle detection
        cyclic = {
            "skill-a": [_m("skill-a", "1.0.0", [("skill-b", ">=1.0.0")])],
            "skill-b": [_m("skill-b", "1.0.0", [("skill-a", ">=1.0.0")])],
        }
        cyc_rep = resolve_skill_dependencies(root_skill_ids=["skill-a"], available_manifests=cyclic)
        self.assertFalse(cyc_rep.valid)
        self.assertTrue(len(cyc_rep.cycles) > 0)

    def test_ws10_builds_layered_composition_and_detects_assumption_conflicts(self):
        manifests = {
            "billing-fix": [_m("billing-fix", "1.0.0", [("tx-guard", ">=1.0.0"), ("test-gen", ">=1.0.0")])],
            "tx-guard": [_m("tx-guard", "1.0.0")],
            "test-gen": [_m("test-gen", "1.0.0")],
        }
        io = {
            "tx-guard": SkillIOContract(
                skill_id="tx-guard",
                inputs={"bug_report"},
                outputs={"tx_patch"},
                assumptions={"currency": "integer_paise"},
            ),
            "test-gen": SkillIOContract(
                skill_id="test-gen",
                inputs={"bug_report"},
                outputs={"test_suite"},
                assumptions={"currency": "integer_paise"},
            ),
            "billing-fix": SkillIOContract(
                skill_id="billing-fix",
                inputs={"tx_patch", "test_suite"},
                outputs={"verified_fix"},
            ),
        }
        plan = build_composition_plan(
            plan_id="plan-1",
            task_id="T-200",
            root_skill_ids=["billing-fix"],
            available_manifests=manifests,
            io_contracts=io,
            initial_inputs={"bug_report"},
        )
        self.assertTrue(plan.valid)
        self.assertEqual(len(plan.execution_layers), 2)
        self.assertEqual(len(plan.execution_layers[0]), 2)  # tx-guard and test-gen parallelizable

        # Conflicting assumption rejected
        io["test-gen"].assumptions["currency"] = "float_rupees"
        bad_plan = build_composition_plan(
            plan_id="plan-2",
            task_id="T-201",
            root_skill_ids=["billing-fix"],
            available_manifests=manifests,
            io_contracts=io,
            initial_inputs={"bug_report"},
        )
        self.assertFalse(bad_plan.valid)
        self.assertTrue(any("Conflicting assumption" in c for c in bad_plan.conflicts))
