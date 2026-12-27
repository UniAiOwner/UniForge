"""UF-MA-02 WP-2: Comprehensive Positive, Negative, Crash Recovery, Rollback & Concurrency Tests."""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from unigov.db import get_db, init_workspace_folders
from unigov.governance_approvals import (
    evaluate_governance_approval,
    revoke_policy_decision,
    verify_governance_decision_in_db,
)
from uniskill.evolution import SkillEvolutionEngine
from uniskill.learning_lifecycle import (
    EpisodeObservationRef,
    LearningLifecycleError,
    LearningProposalStatus,
)
from uniskill.promotion_engine import (
    DurablePromotionEngine,
    PromotionTransactionState,
    SyncStatus,
)
from uniskill.promotion_models import PROMOTION_SCHEMA_VERSION
from uniskill.promotion_recovery import _PromotionRecoveryMixin
from uniskill.promotion_tx import _PromotionTxMixin
from univerify.artifact_verifier import (
    ArtifactExpectation,
    ArtifactOperation,
    ArtifactVerificationVerdict,
    TestExemptionPolicy,
    TrustedExecutionContext,
    TrustedTaskExpectationSpec,
    verify_execution_artifacts,
)


class _SimulatedCrash(RuntimeError):
    pass


class TestUFMA02WP2PromotionEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        init_workspace_folders(self.root)
        get_db(self.root, require_init=False).close()
        self.db_path = self.root / ".unigov" / "state.db"
        self.canonical_root = self.root / "canonical_skills"
        self.canonical_root.mkdir(parents=True)
        self.engine = DurablePromotionEngine(self.db_path, self.canonical_root, governance_verifier=verify_governance_decision_in_db)
        self.evo = SkillEvolutionEngine(db_path=self.db_path, canonical_root=self.canonical_root, governance_verifier=verify_governance_decision_in_db)
        self.obs = [
            EpisodeObservationRef(
                episode_id="ep-wp2-1",
                source_component="unigov.executor",
                error_category="SYNC_ERROR",
                failure_signature="sig-wp2",
            )
        ]

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _prepare_verified_proposal(
        self,
        *,
        skill_id: str = "billing-skill",
        baseline_version: str = "1.0.0",
        target_version: str = "1.0.1",
        lesson: str = "Always validate integer paise totals before persisting invoice.",
        baseline_text: str | None = "# Baseline lessons\n",
        require_human: bool = False,
    ):
        if baseline_text is not None:
            canon = self.engine.canonical_lessons_path(skill_id)
            canon.parent.mkdir(parents=True, exist_ok=True)
            canon.write_text(baseline_text, encoding="utf-8")

        prop = self.engine.ledger.create_proposal(
            skill_id=skill_id,
            baseline_version=baseline_version,
            target_version=target_version,
            candidate_lesson=lesson,
            source_component="unigov.executor",
            observations=self.obs,
            source_execution_id="exec-wp2-1",
        )
        staged = self.engine.stage_candidate_artifact(prop.proposal_id)
        cand_dir = staged.parent
        ws_id = f"ws-{skill_id}"
        ctx = TrustedExecutionContext(
            execution_id="exec-wp2-1",
            workspace_id=ws_id,
            workspace_root=str(cand_dir),
            producer_id="uniforge-live-exec",
            correlation_id="corr-wp2-1",
        )
        spec = TrustedTaskExpectationSpec(
            task_id=prop.proposal_id,
            authorized_by="unigov-policy-engine",
            trust_source="uniskill-manifest",
            expected_artifacts=[
                ArtifactExpectation(
                    relative_path="LESSONS_LEARNED.md",
                    expected_operation=ArtifactOperation.CREATED,
                    run_invariants=False,
                )
            ],
        )
        exemption = TestExemptionPolicy(
            exempt=True,
            reason="Markdown lesson candidate verified via artifact digest & screening.",
            governance_decision_id="pol-exempt-1",
            policy_authorized=True,
            scope=prop.proposal_id,
        )
        bundle = verify_execution_artifacts(
            verification_id=f"ver-{prop.proposal_id}",
            exec_context=ctx,
            task_spec=spec,
            test_exemption=exemption,
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.VERIFIED)

        self.engine.ledger.attach_verification_binding(
            proposal_id=prop.proposal_id,
            verification_id=bundle.verification_id,
            verification_bundle_digest=bundle.bundle_digest,
            workspace_identity=bundle.workspace_id,
            verifier_producer_id="univerify-gatekeeper",
            verdict=bundle.verdict.value,
            candidate_digest=prop.candidate_digest,
        )

        op_id = f"skill.promote:{skill_id}@{target_version}"
        gov_scope = {
            "proposal_id": prop.proposal_id,
            "skill_id": skill_id,
            "target_version": target_version,
            "candidate_digest": prop.candidate_digest,
            "verification_id": bundle.verification_id,
        }
        gov_res = evaluate_governance_approval(
            self.db_path,
            operation_id=op_id,
            operation_type="skill.evolution.promote",
            scope=gov_scope,
            evidence_ids=[bundle.verification_id],
            require_human_approval=require_human,
        )
        return prop, bundle, gov_res["decision_id"]

    # --- Positive Matrix (P01..P10) ---

    def test_p01_to_p06_governed_promotion_snapshot_history_and_idempotency(self) -> None:
        prop, bundle, gov_id = self._prepare_verified_proposal()
        res = self.evo.promote_proposal(
            proposal_id=prop.proposal_id,
            verification_bundle=bundle,
            governance_decision_id=gov_id,
            require_human_approval=False,
        )
        self.assertTrue(res.promoted, res.reason)
        self.assertEqual(res.status, LearningProposalStatus.PROMOTED)
        self.assertEqual(res.active_version, "1.0.1")

        # P03: Exact candidate bytes on disk
        canon = self.engine.canonical_lessons_path("billing-skill")
        self.assertEqual(hashlib.sha256(canon.read_bytes()).hexdigest(), prop.candidate_digest)

        # P04: Baseline snapshot preserved
        snap = self.canonical_root / "billing-skill" / ".versions" / "1.0.0" / "LESSONS_LEARNED.md"
        self.assertTrue(snap.is_file())
        self.assertEqual(snap.read_text(encoding="utf-8"), "# Baseline lessons\n")

        # P05: Version history persists across fresh engine instance
        fresh = DurablePromotionEngine(self.db_path, self.canonical_root, governance_verifier=verify_governance_decision_in_db)
        active = fresh.get_active_version("billing-skill")
        self.assertIsNotNone(active)
        self.assertEqual(active.version, "1.0.1")

        # P06: Idempotent replay does not duplicate version
        replay = fresh.promote_proposal(
            proposal_id=prop.proposal_id,
            verification_bundle=bundle,
            governance_decision_id=gov_id,
            require_human_approval=False,
        )
        self.assertTrue(replay.promoted)
        self.assertTrue(replay.idempotent_replay)
        self.assertEqual(len(fresh.list_version_history("billing-skill")), 1)

    def test_p07_independent_skills_promote_without_cross_blocking(self) -> None:
        p1, b1, g1 = self._prepare_verified_proposal(skill_id="skill-a", lesson="Skill A lesson for independent test.")
        p2, b2, g2 = self._prepare_verified_proposal(skill_id="skill-b", lesson="Skill B lesson for independent test.")

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(self.engine.promote_proposal, proposal_id=p1.proposal_id, verification_bundle=b1, governance_decision_id=g1, require_human_approval=False)
            f2 = pool.submit(self.engine.promote_proposal, proposal_id=p2.proposal_id, verification_bundle=b2, governance_decision_id=g2, require_human_approval=False)
            r1, r2 = f1.result(), f2.result()
        self.assertTrue(r1.promoted and r2.promoted)

    def test_p10_external_sync_failure_leaves_canonical_promoted_intact(self) -> None:
        prop, bundle, gov_id = self._prepare_verified_proposal()
        res = self.engine.promote_proposal(
            proposal_id=prop.proposal_id,
            verification_bundle=bundle,
            governance_decision_id=gov_id,
            require_human_approval=False,
        )
        self.assertTrue(res.promoted)
        self.engine.record_env_sync_status(
            skill_id="billing-skill",
            canonical_version="1.0.1",
            environment_name="agents",
            target_digest=prop.candidate_digest,
            sync_status=SyncStatus.SYNC_FAILED,
            error_summary="Permission denied on target dir",
        )
        syncs = self.engine.list_env_sync_status("billing-skill")
        self.assertEqual(syncs[0].sync_status, SyncStatus.SYNC_FAILED)
        self.assertEqual(self.engine.get_active_version("billing-skill").version, "1.0.1")

    # --- Negative Security Matrix (N01..N25) ---

    def test_n01_to_n17_negative_governance_verification_and_toctou_cases(self) -> None:
        # N01: Missing proposal
        r_miss = self.engine.promote_proposal(proposal_id="prop-missing", verification_bundle=None, governance_decision_id="g1", require_human_approval=False)
        self.assertFalse(r_miss.promoted)

        prop, bundle, gov_id = self._prepare_verified_proposal(skill_id="sec-skill", lesson="Security baseline lesson text.")

        # N14 / N13 / N15: Human-gated proposal MUST stay AUTHORIZATION_PENDING
        r_human = self.engine.promote_proposal(
            proposal_id=prop.proposal_id,
            verification_bundle=bundle,
            governance_decision_id=gov_id,
            require_human_approval=True,
        )
        self.assertFalse(r_human.promoted)
        self.assertEqual(r_human.status, LearningProposalStatus.AUTHORIZATION_PENDING)

        # N10 / N24: Missing/forged governance decision ID in DB rejected
        r_bad_gov = self.engine.promote_proposal(
            proposal_id=prop.proposal_id,
            verification_bundle=bundle,
            governance_decision_id="forged-in-memory-id",
            require_human_approval=False,
        )
        self.assertFalse(r_bad_gov.promoted)

        # N11: Revoked governance decision rejected
        revoke_policy_decision(self.db_path, decision_id=gov_id, revoked_by="shoeb-ahmad")
        r_rev = self.engine.promote_proposal(
            proposal_id=prop.proposal_id,
            verification_bundle=bundle,
            governance_decision_id=gov_id,
            require_human_approval=False,
        )
        self.assertFalse(r_rev.promoted)

        # N17: TOCTOU candidate mutation detected before canonical replacement
        p2, b2, g2 = self._prepare_verified_proposal(skill_id="toctou-skill", lesson="Original verified candidate lesson.")
        staged = self.canonical_root / "toctou-skill" / ".candidates" / p2.proposal_id / "LESSONS_LEARNED.md"
        staged.write_text("TAMPERED candidate after verification!", encoding="utf-8")
        r_toctou = self.engine.promote_proposal(
            proposal_id=p2.proposal_id,
            verification_bundle=b2,
            governance_decision_id=g2,
            require_human_approval=False,
        )
        self.assertFalse(r_toctou.promoted)
        self.assertEqual(r_toctou.error_code, "TOCTOU_MUTATION_DETECTED")
        self.assertEqual(self.engine.canonical_lessons_path("toctou-skill").read_text(encoding="utf-8"), "# Baseline lessons\n")

    def test_n18_n19_path_confinement_and_symlink_escape_rejected(self) -> None:
        with self.assertRaises(LearningLifecycleError):
            self.engine.canonical_lessons_path("../escape")
        outside = self.root / "outside_dir"
        outside.mkdir()
        os.symlink(outside, self.canonical_root / "sym-skill")
        with self.assertRaises(LearningLifecycleError):
            self.engine.canonical_lessons_path("sym-skill")

    # --- Crash Recovery Matrix (C01..C10) ---

    def test_c01_crash_before_replace_aborts_or_rolls_back_cleanly(self) -> None:
        prop, bundle, gov_id = self._prepare_verified_proposal(skill_id="c01-skill", lesson="Crash before replace lesson.")

        def _hook(stage: str, tx_id: str) -> None:
            if stage == "BEFORE_REPLACE":
                raise _SimulatedCrash("Simulated crash before os.replace")

        with self.assertRaises(_SimulatedCrash):
            self.engine.promote_proposal(
                proposal_id=prop.proposal_id,
                verification_bundle=bundle,
                governance_decision_id=gov_id,
                require_human_approval=False,
                crash_hook=_hook,
            )

        fresh = DurablePromotionEngine(self.db_path, self.canonical_root, governance_verifier=verify_governance_decision_in_db)
        rec = fresh.reconcile_incomplete_promotions(skill_id="c01-skill")
        self.assertEqual(len(rec.rolled_back_tx_ids), 1)
        self.assertEqual(fresh.canonical_lessons_path("c01-skill").read_text(encoding="utf-8"), "# Baseline lessons\n")

    def test_c02_c03_crash_after_replace_before_db_commit_recovers_deterministically(self) -> None:
        prop, bundle, gov_id = self._prepare_verified_proposal(skill_id="c02-skill", lesson="Crash after replace before DB commit.")
        captured_tx: list[str] = []

        def _hook(stage: str, tx_id: str) -> None:
            if stage == "AFTER_REPLACE_BEFORE_JOURNAL":
                captured_tx.append(tx_id)
                raise _SimulatedCrash("Simulated power loss right after os.replace()")

        with self.assertRaises(_SimulatedCrash):
            self.engine.promote_proposal(
                proposal_id=prop.proposal_id,
                verification_bundle=bundle,
                governance_decision_id=gov_id,
                require_human_approval=False,
                crash_hook=_hook,
            )

        # Fresh process/engine reconciles deterministically -> COMPLETE RECOVERY
        fresh = DurablePromotionEngine(self.db_path, self.canonical_root, governance_verifier=verify_governance_decision_in_db)
        rec = fresh.reconcile_incomplete_promotions(skill_id="c02-skill")
        self.assertEqual(rec.completed_tx_ids, captured_tx)
        j = fresh.get_journal_record(captured_tx[0])
        self.assertEqual(j.transaction_state, PromotionTransactionState.RECOVERED_COMPLETED)
        self.assertEqual(fresh.ledger.get_proposal(prop.proposal_id).status, LearningProposalStatus.PROMOTED)

        # C06: Repeated recovery is idempotent
        rec2 = fresh.reconcile_incomplete_promotions(skill_id="c02-skill")
        self.assertEqual(rec2.recovered_count, 0)

    def test_c07_c08_corrupt_snapshot_quarantines_skill_and_blocks_promotion(self) -> None:
        prop, bundle, gov_id = self._prepare_verified_proposal(skill_id="c08-skill", lesson="Corrupt snapshot quarantine test.")

        def _hook(stage: str, tx_id: str) -> None:
            if stage == "BEFORE_DB_COMMIT":
                raise _SimulatedCrash("Simulated crash before DB commit")

        with self.assertRaises(_SimulatedCrash):
            self.engine.promote_proposal(
                proposal_id=prop.proposal_id,
                verification_bundle=bundle,
                governance_decision_id=gov_id,
                require_human_approval=False,
                crash_hook=_hook,
            )

        # Corrupt BOTH canonical file and baseline snapshot before recovery
        self.engine.canonical_lessons_path("c08-skill").write_text("UNKNOWN_CORRUPT_BYTES", encoding="utf-8")
        snap = self.canonical_root / "c08-skill" / ".versions" / "1.0.0" / "LESSONS_LEARNED.md"
        snap.write_text("CORRUPT_SNAPSHOT", encoding="utf-8")

        fresh = DurablePromotionEngine(self.db_path, self.canonical_root, governance_verifier=verify_governance_decision_in_db)
        rec = fresh.reconcile_incomplete_promotions(skill_id="c08-skill")
        self.assertEqual(rec.quarantined_skills, ["c08-skill"])
        self.assertIsNotNone(fresh.is_skill_quarantined("c08-skill"))

        blocked = fresh.promote_proposal(
            proposal_id=prop.proposal_id,
            verification_bundle=bundle,
            governance_decision_id=gov_id,
            require_human_approval=False,
        )
        self.assertFalse(blocked.promoted)
        self.assertEqual(blocked.error_code, "PROMOTION_INCONSISTENT")

    # --- Rollback Matrix (R01..R06) ---

    def test_r01_to_r06_disk_backed_rollback_preserves_history_and_rejects_corrupt_snapshot(self) -> None:
        prop, bundle, gov_id = self._prepare_verified_proposal(skill_id="rb-skill", lesson="New lesson v1.0.1 for rollback check.")
        res = self.evo.promote_proposal(
            proposal_id=prop.proposal_id,
            verification_bundle=bundle,
            governance_decision_id=gov_id,
            require_human_approval=False,
        )
        self.assertTrue(res.promoted)

        rb = self.evo.rollback_version(skill_id="rb-skill", target_version="1.0.1", actor_id="shoeb-ahmad")
        self.assertEqual(rb.status, LearningProposalStatus.ROLLED_BACK)
        self.assertEqual(self.engine.canonical_lessons_path("rb-skill").read_text(encoding="utf-8"), "# Baseline lessons\n")
        self.assertEqual(len(self.engine.list_version_history("rb-skill")), 1)

        # R03: Corrupt snapshot rejected
        snap = self.canonical_root / "rb-skill" / ".versions" / "1.0.0" / "LESSONS_LEARNED.md"
        snap.write_text("CORRUPTED", encoding="utf-8")
        with self.assertRaises(LearningLifecycleError):
            self.evo.rollback_version(skill_id="rb-skill", target_version="1.0.1")


def test_promotion_submodules_direct_contract() -> None:
    """Verify split promotion_models, promotion_tx, and promotion_recovery modules directly."""
    assert PROMOTION_SCHEMA_VERSION >= 2
    assert issubclass(DurablePromotionEngine, _PromotionTxMixin)
    assert issubclass(DurablePromotionEngine, _PromotionRecoveryMixin)
