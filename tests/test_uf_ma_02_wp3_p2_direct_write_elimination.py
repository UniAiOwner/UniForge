"""UF-MA-02 WP-3 P2: Direct-Write Elimination Acceptance & Negative Security Tests."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from unigov.db import get_db, init_workspace_folders
from unigov.reflexive_learner import ErrorCategory, ReflexiveLearner
from uniskill.cli import app as uniskill_app
from uniskill.learner import distill_lesson_into_skill
from uniskill.learning_lifecycle import LearningProposalLedger, LearningProposalStatus


class TestUFMA02WP3P2DirectWriteElimination(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        init_workspace_folders(self.root)
        get_db(self.root, require_init=False).close()
        self.state_db = self.root / ".unigov" / "state.db"

        self.canon_root = self.root / "skills"
        self.skill_dir = self.canon_root / "billing-skill"
        (self.skill_dir / "references").mkdir(parents=True)
        (self.skill_dir / "SKILL.md").write_text("---\nname: billing-skill\n---\n", encoding="utf-8")
        self.canonical_lessons = self.skill_dir / "references" / "LESSONS_LEARNED.md"
        self.canonical_lessons.write_text("# Trusted Lessons\n", encoding="utf-8")
        self.baseline_hash = hashlib.sha256(self.canonical_lessons.read_bytes()).hexdigest()

        self.proj_dir = self.root / "my_project"
        self.proj_dir.mkdir()
        (self.proj_dir / "dev_logs.txt").write_text(
            "## 📅 Date: 2026-12-12 — Invoice Fix\n\n- Enforced integer paise validation.\n",
            encoding="utf-8",
        )
        self.fake_skill = {
            "skill_name": "billing-skill",
            "file_path": str(self.skill_dir / "SKILL.md"),
            "version": "1.0.0",
        }

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_n01_learner_never_direct_writes_canonical_or_syncs(self) -> None:
        with patch("uniskill.learner.get_skill", return_value=self.fake_skill):
            ok, msg, details = distill_lesson_into_skill(
                self.proj_dir,
                target_skill_name="billing-skill",
                state_db_path=self.state_db,
                canonical_root=self.canon_root,
                source_component="uniskill.cli",
            )
        self.assertTrue(ok, msg)
        self.assertFalse(details["promoted"])
        self.assertFalse(details["synced"])
        self.assertEqual(details["status"], "CLASSIFIED")
        # Canonical LESSONS_LEARNED.md MUST remain untouched
        self.assertEqual(hashlib.sha256(self.canonical_lessons.read_bytes()).hexdigest(), self.baseline_hash)
        # Candidate MUST be staged in .candidates/<proposal_id>/LESSONS_LEARNED.md
        staged = Path(details["staged_path"])
        self.assertTrue(staged.is_file())
        self.assertEqual(hashlib.sha256(staged.read_bytes()).hexdigest(), details["candidate_digest"])
        # Proposal persists across restart
        reloaded = LearningProposalLedger(self.state_db).get_proposal(details["proposal_id"])
        self.assertIsNotNone(reloaded)
        self.assertEqual(reloaded.status, LearningProposalStatus.CLASSIFIED)

    def test_n01b_learner_rejects_secret_bearing_dev_log(self) -> None:
        (self.proj_dir / "dev_logs.txt").write_text(
            "## 📅 Date: 2026-12-12 — Bad\n\n- api_key='supersecret12345'\n",
            encoding="utf-8",
        )
        with patch("uniskill.learner.get_skill", return_value=self.fake_skill):
            ok, msg, details = distill_lesson_into_skill(
                self.proj_dir,
                target_skill_name="billing-skill",
                state_db_path=self.state_db,
                canonical_root=self.canon_root,
            )
        self.assertFalse(ok)
        self.assertEqual(details["status"], "REJECTED")
        self.assertEqual(hashlib.sha256(self.canonical_lessons.read_bytes()).hexdigest(), self.baseline_hash)

    def test_n02_cli_learn_reports_proposal_never_learning_sealed_on_creation(self) -> None:
        runner = CliRunner()
        with patch(
            "uniskill.cli.distill_lesson_into_skill",
            return_value=(
                True,
                "Proposal created",
                {"proposal_id": "prop-123", "status": "CLASSIFIED", "promoted": False},
            ),
        ):
            res = runner.invoke(uniskill_app, ["learn", "--project", str(self.proj_dir), "--skill", "billing-skill"])
        self.assertEqual(res.exit_code, 0, res.stdout)
        self.assertIn("PROPOSAL CREATED", res.stdout)
        self.assertNotIn("LEARNING SEALED", res.stdout)

    def test_n03_executor_verify_and_unlock_has_no_direct_write_path(self) -> None:
        # Verify executor.py invokes distill_lesson_into_skill with source_component="unigov.executor"
        # and does not write LESSONS_LEARNED.md directly
        with patch("uniskill.learner.get_skill", return_value=self.fake_skill):
            ok, _, details = distill_lesson_into_skill(
                self.proj_dir,
                target_skill_name="billing-skill",
                state_db_path=self.state_db,
                canonical_root=self.canon_root,
                source_component="unigov.executor",
            )
        self.assertTrue(ok)
        self.assertFalse(details["promoted"])
        self.assertEqual(hashlib.sha256(self.canonical_lessons.read_bytes()).hexdigest(), self.baseline_hash)

        unigov_src_dir = Path(__file__).resolve().parents[1] / "packages" / "unigov" / "src" / "unigov"
        exec_src = "\n".join(
            (unigov_src_dir / fname).read_text(encoding="utf-8")
            for fname in ("executor.py", "executor_verify.py")
        )
        self.assertIn('source_component="unigov.executor"', exec_src)
        self.assertNotIn("LESSONS_LEARNED.md", exec_src)

    def test_n08_reflexive_learner_proposes_only_and_reconciles_status(self) -> None:
        rl = ReflexiveLearner(storage_dir=self.root / "rl")
        rl.record_failure(ErrorCategory.SYNTAX_ERROR, "a.py", "Missing colon in function def")
        rl.record_failure(ErrorCategory.SYNTAX_ERROR, "b.py", "Missing colon in function def")

        submitted = rl.propose_skill_lessons(
            skill_id="billing-skill",
            state_db_path=self.state_db,
            canonical_root=self.canon_root,
            recurrence_threshold=2,
        )
        self.assertEqual(len(submitted), 1)
        self.assertFalse(submitted[0]["promoted"])
        self.assertEqual(submitted[0]["status"], "CLASSIFIED")
        self.assertEqual(hashlib.sha256(self.canonical_lessons.read_bytes()).hexdigest(), self.baseline_hash)

        # Reconcile RAM rule status with durable WP-1 ledger
        rules = rl.cluster_and_synthesize_rules(recurrence_threshold=2)
        reconciled = ReflexiveLearner.reconcile_rule_statuses(
            rules,
            state_db_path=self.state_db,
            proposal_ids_by_rule={submitted[0]["rule_id"]: submitted[0]["proposal_id"]},
        )
        self.assertEqual(reconciled[0].status, "CLASSIFIED")
