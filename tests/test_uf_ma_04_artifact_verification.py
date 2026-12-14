"""UF-MA-04: Positive, Negative, Security, and Integration Tests for Artifact-Bound Verification."""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from uniforge.skill_runtime import LiveUniVerifyPort
from uniskill.ecosystem import ExecutionResponseContract, VerificationStatus
from univerify.artifact_verifier import (
    ArtifactExpectation,
    ArtifactOperation,
    ArtifactVerificationVerdict,
    TestExecutionEvidence,
    TestExemptionPolicy,
    TrustedExecutionContext,
    TrustedTaskExpectationSpec,
    recheck_artifact_bundle,
    build_test_evidence_from_run_result,
    verify_execution_artifacts,
)
from univerify.models import TestRunResult


class TestUFMA04ArtifactBoundVerification(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ws = Path(self.temp_dir.name) / "workspace"
        self.ws.mkdir(parents=True)
        self.exec_id = "exec-001"
        self.ws_id = "ws-001"
        self.ctx = TrustedExecutionContext(
            execution_id=self.exec_id,
            workspace_id=self.ws_id,
            workspace_root=str(self.ws),
            producer_id="uniforge-live-exec",
            correlation_id="corr-001",
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _passing_test_ev(self, *, exec_id: str | None = None, ws_id: str | None = None, producer: str = "univerify-test-runner", bundle_digest: str | None = None) -> TestExecutionEvidence:
        return TestExecutionEvidence(
            test_evidence_id="te-001",
            execution_id=exec_id or self.exec_id,
            producer_id=producer,
            test_command="pytest tests/test_mod.py",
            framework="pytest",
            workspace_id=ws_id or self.ws_id,
            exit_code=0,
            status="PASS",
            passed_count=3,
            failed_count=0,
            skipped_count=0,
            artifact_bundle_digest=bundle_digest,
        )

    # --- Positive Matrix (P01..P07) ---

    def test_p01_created_artifact_verified(self) -> None:
        target = self.ws / "mod.py"
        code = 'def add(a: int, b: int) -> int:\n    return a + b\n'
        target.write_text(code, encoding="utf-8")
        expected_sha = hashlib.sha256(code.encode("utf-8")).hexdigest()

        spec = TrustedTaskExpectationSpec(
            task_id="T-P01",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="mod.py", expected_operation=ArtifactOperation.CREATED)],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-p01",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.VERIFIED)
        self.assertEqual(bundle.decision_status, "PASS")
        self.assertEqual(bundle.artifact_records[0].after_digest, expected_sha)

    def test_p02_modified_artifact_before_after_digests(self) -> None:
        target = self.ws / "mod.py"
        before_sha = hashlib.sha256(b"x = 1\n").hexdigest()
        target.write_text("x = 2\n", encoding="utf-8")
        after_sha = hashlib.sha256(b"x = 2\n").hexdigest()

        spec = TrustedTaskExpectationSpec(
            task_id="T-P02",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[
                ArtifactExpectation(
                    relative_path="mod.py",
                    expected_operation=ArtifactOperation.MODIFIED,
                    before_digest=before_sha,
                    expected_after_digest=after_sha,
                )
            ],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-p02",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.VERIFIED)
        self.assertEqual(bundle.artifact_records[0].before_digest, before_sha)
        self.assertEqual(bundle.artifact_records[0].after_digest, after_sha)

    def test_p03_multiple_artifacts_reconciled(self) -> None:
        (self.ws / "a.py").write_text("A = 1\n", encoding="utf-8")
        (self.ws / "b.py").write_text("B = 2\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-P03",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[
                ArtifactExpectation(relative_path="a.py", expected_operation=ArtifactOperation.CREATED),
                ArtifactExpectation(relative_path="b.py", expected_operation=ArtifactOperation.CREATED),
            ],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-p03",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.VERIFIED)
        self.assertEqual(len(bundle.artifact_records), 2)

    def test_p04_p05_test_runner_conversion_and_correlation(self) -> None:
        (self.ws / "m.py").write_text("VAL = 42\n", encoding="utf-8")
        run_res = TestRunResult(
            command="pytest tests/test_m.py",
            exit_code=0,
            passed=True,
            status="PASS",
            total_tests=2,
            passed_tests=2,
            failed_tests=0,
        )
        te = build_test_evidence_from_run_result(
            run_res,
            test_evidence_id="te-runner-1",
            execution_id=self.exec_id,
            workspace_id=self.ws_id,
        )
        spec = TrustedTaskExpectationSpec(
            task_id="T-P04",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-p04",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=te,
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.VERIFIED)
        self.assertEqual(bundle.test_status, "PASS")
        self.assertEqual(bundle.test_evidence_refs, ["te-runner-1"])

    def test_p06_authorized_test_exemption_yields_not_applicable(self) -> None:
        (self.ws / "README.md").write_text("# Docs\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-P06",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="README.md", expected_operation=ArtifactOperation.CREATED, run_invariants=False)],
        )
        exemption = TestExemptionPolicy(
            exempt=True,
            reason="Documentation-only update",
            governance_decision_id="apr-doc-123",
            policy_authorized=True,
            scope="T-P06",
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-p06",
            exec_context=self.ctx,
            task_spec=spec,
            test_exemption=exemption,
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.VERIFIED)
        self.assertEqual(bundle.test_status, "NOT_APPLICABLE")

    def test_p07_live_univerify_port_consumes_artifact_bundle(self) -> None:
        (self.ws / "ok.py").write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-P07",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="ok.py", expected_operation=ArtifactOperation.CREATED)],
        )
        port = LiveUniVerifyPort(
            trusted_task_spec=spec,
            test_evidence=self._passing_test_ev(),
            trusted_workspace_root=self.ws,
            trusted_workspace_id=self.ws_id,
        )
        res = port.verify_outcome(
            correlation_id="corr-001",
            skill_id="ok-skill",
            skill_version="1.0.0",
            execution_response=ExecutionResponseContract(
                executed=True,
                exit_code=0,
                stdout="ok\n",
                execution_id=self.exec_id,
                workspace_id=self.ws_id,
                workspace_root=str(self.ws),
            ),
        )
        self.assertEqual(res.status, VerificationStatus.VERIFIED_PASS)
        self.assertIsNotNone(res.verified_digest)
        self.assertEqual(len(res.artifact_evidence), 1)

    # --- Negative & Security Matrix (N01..N18 + Extra Security) ---

    def test_n01_n17_stdout_success_but_missing_artifact_fails(self) -> None:
        spec = TrustedTaskExpectationSpec(
            task_id="T-N01",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="nonexistent_artifact.py", expected_operation=ArtifactOperation.CREATED)],
        )
        port = LiveUniVerifyPort(
            trusted_task_spec=spec,
            test_evidence=self._passing_test_ev(),
            trusted_workspace_root=self.ws,
            trusted_workspace_id=self.ws_id,
        )
        res = port.verify_outcome(
            correlation_id="corr-n01",
            skill_id="fake-skill",
            skill_version="1.0.0",
            execution_response=ExecutionResponseContract(
                executed=True,
                exit_code=0,
                stdout='{"status": "ok", "created_file": "nonexistent_artifact.py"}\n',
                execution_id=self.exec_id,
                workspace_id=self.ws_id,
                workspace_root=str(self.ws),
            ),
        )
        self.assertEqual(res.status, VerificationStatus.VERIFIED_FAIL)
        self.assertTrue(any("MISSING_REQUIRED_ARTIFACT" in r for r in res.failure_reasons))

    def test_n02_unchanged_required_modification_fails(self) -> None:
        (self.ws / "mod.py").write_text("x = 1\n", encoding="utf-8")
        same_sha = hashlib.sha256(b"x = 1\n").hexdigest()
        spec = TrustedTaskExpectationSpec(
            task_id="T-N02",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[
                ArtifactExpectation(
                    relative_path="mod.py",
                    expected_operation=ArtifactOperation.MODIFIED,
                    before_digest=same_sha,
                )
            ],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-n02",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.FAILED)
        self.assertTrue(any("ARTIFACT_UNCHANGED" in r for r in bundle.failure_reasons))

    def test_n03_corrupted_or_invariant_violating_artifact_fails(self) -> None:
        (self.ws / "bad.py").write_text("res = eval('1+1')\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-N03",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="bad.py", expected_operation=ArtifactOperation.CREATED)],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-n03",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.FAILED)
        self.assertFalse(bundle.invariant_passed)

    def test_n04_digest_mismatch_fails(self) -> None:
        (self.ws / "m.py").write_text("x = 1\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-N04",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[
                ArtifactExpectation(
                    relative_path="m.py",
                    expected_operation=ArtifactOperation.CREATED,
                    expected_after_digest="0" * 64,
                )
            ],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-n04",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.FAILED)
        self.assertTrue(any("DIGEST_MISMATCH" in r for r in bundle.failure_reasons))

    def test_n05_failed_tests_rejected(self) -> None:
        (self.ws / "m.py").write_text("x = 1\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-N05",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
        )
        bad_test = self._passing_test_ev().model_copy(update={"exit_code": 1, "status": "FAIL", "failed_count": 1, "passed_count": 2})
        bundle = verify_execution_artifacts(
            verification_id="ver-n05",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=bad_test,
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.FAILED)

    def test_n06_missing_test_evidence_incomplete(self) -> None:
        (self.ws / "m.py").write_text("x = 1\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-N06",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-n06",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=None,
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.INCOMPLETE)

    def test_n07_cross_execution_and_untrusted_test_evidence_rejected(self) -> None:
        (self.ws / "m.py").write_text("x = 1\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-N07",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
        )
        other_exec = self._passing_test_ev(exec_id="exec-OTHER")
        b1 = verify_execution_artifacts(verification_id="ver-n07a", exec_context=self.ctx, task_spec=spec, test_evidence=other_exec)
        self.assertEqual(b1.verdict, ArtifactVerificationVerdict.FAILED)

        self_reported = self._passing_test_ev(producer="agent-self-report")
        b2 = verify_execution_artifacts(verification_id="ver-n07b", exec_context=self.ctx, task_spec=spec, test_evidence=self_reported)
        self.assertEqual(b2.verdict, ArtifactVerificationVerdict.FAILED)

        stale_digest = self._passing_test_ev(bundle_digest="f" * 64)
        b3 = verify_execution_artifacts(verification_id="ver-n07c", exec_context=self.ctx, task_spec=spec, test_evidence=stale_digest)
        self.assertEqual(b3.verdict, ArtifactVerificationVerdict.FAILED)

    def test_n08_toctou_post_verification_mutation_invalidates_verdict(self) -> None:
        target = self.ws / "m.py"
        target.write_text("x = 1\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-N08",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-n08",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.VERIFIED)

        # Mutate artifact after verification
        target.write_text("x = 999  # tampered\n", encoding="utf-8")
        rechecked = recheck_artifact_bundle(bundle, workspace_root=self.ws)
        self.assertEqual(rechecked.verdict, ArtifactVerificationVerdict.FAILED)
        self.assertEqual(rechecked.decision_status, "INVALID")
        self.assertTrue(any("TOCTOU_MUTATION_DETECTED" in r for r in rechecked.failure_reasons))

    def test_n09_path_traversal_rejected(self) -> None:
        for bad_path in ("../secret.txt", "/etc/passwd", "sub\x00/a.py"):
            spec = TrustedTaskExpectationSpec(
                task_id="T-N09",
                authorized_by="shoeb-ahmad",
                expected_artifacts=[ArtifactExpectation(relative_path=bad_path, expected_operation=ArtifactOperation.CREATED)],
            )
            bundle = verify_execution_artifacts(
                verification_id="ver-n09",
                exec_context=self.ctx,
                task_spec=spec,
                test_evidence=self._passing_test_ev(),
            )
            self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.FAILED)

    def test_n10_symlink_escape_rejected(self) -> None:
        outside = Path(self.temp_dir.name) / "outside.py"
        outside.write_text("SECRET = 1\n", encoding="utf-8")
        link = self.ws / "escape.py"
        os.symlink(outside, link)

        spec = TrustedTaskExpectationSpec(
            task_id="T-N10",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="escape.py", expected_operation=ArtifactOperation.CREATED)],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-n10",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.FAILED)
        self.assertTrue(any("SYMLINK_ESCAPE" in r for r in bundle.failure_reasons))

    def test_n11_unexpected_protected_file_modification_fails(self) -> None:
        prot = self.ws / "protected.py"
        before_sha = hashlib.sha256(b"LOCKED = True\n").hexdigest()
        prot.write_text("LOCKED = False\n", encoding="utf-8")
        (self.ws / "m.py").write_text("x = 1\n", encoding="utf-8")

        spec = TrustedTaskExpectationSpec(
            task_id="T-N11",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
            protected_paths=["protected.py"],
            protected_before_digests={"protected.py": before_sha},
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-n11",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.FAILED)
        self.assertTrue(any("UNEXPECTED_PROTECTED_MODIFICATION" in r for r in bundle.failure_reasons))

    def test_n12_backend_unavailable_blocked(self) -> None:
        spec = TrustedTaskExpectationSpec(
            task_id="T-N12",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-n12",
            exec_context=self.ctx,
            task_spec=spec,
            test_evidence=self._passing_test_ev(),
            backend_available=False,
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.BLOCKED)

    def test_n13_n14_n15_n16_missing_exec_cancelled_tests_and_untrusted_specs(self) -> None:
        spec = TrustedTaskExpectationSpec(
            task_id="T-N13",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
        )
        # N13: Missing execution context
        b_exec = verify_execution_artifacts(verification_id="ver-n13", exec_context=None, task_spec=spec)
        self.assertEqual(b_exec.verdict, ArtifactVerificationVerdict.INCOMPLETE)

        # N14: Partial failure (one exists, one missing)
        (self.ws / "m.py").write_text("x = 1\n", encoding="utf-8")
        spec_multi = TrustedTaskExpectationSpec(
            task_id="T-N14",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[
                ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED),
                ArtifactExpectation(relative_path="missing2.py", expected_operation=ArtifactOperation.CREATED),
            ],
        )
        b_part = verify_execution_artifacts(verification_id="ver-n14", exec_context=self.ctx, task_spec=spec_multi, test_evidence=self._passing_test_ev())
        self.assertEqual(b_part.verdict, ArtifactVerificationVerdict.FAILED)

        # N15: Cancelled test run
        cancelled_ev = self._passing_test_ev().model_copy(update={"status": "CANCELLED"})
        b_cancel = verify_execution_artifacts(verification_id="ver-n15", exec_context=self.ctx, task_spec=spec, test_evidence=cancelled_ev)
        self.assertEqual(b_cancel.verdict, ArtifactVerificationVerdict.INCOMPLETE)

        # N16: Untrusted task spec source (e.g. agent-stdout) & empty expectations
        untrusted_spec = TrustedTaskExpectationSpec(
            task_id="T-N16",
            authorized_by="shoeb-ahmad",
            trust_source="agent-stdout",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
        )
        b_untrusted = verify_execution_artifacts(verification_id="ver-n16", exec_context=self.ctx, task_spec=untrusted_spec, test_evidence=self._passing_test_ev())
        self.assertEqual(b_untrusted.verdict, ArtifactVerificationVerdict.INCOMPLETE)

        empty_spec = TrustedTaskExpectationSpec(task_id="T-EMPTY", authorized_by="shoeb-ahmad", expected_artifacts=[])
        b_empty = verify_execution_artifacts(verification_id="ver-empty", exec_context=self.ctx, task_spec=empty_spec, test_evidence=self._passing_test_ev())
        self.assertEqual(b_empty.verdict, ArtifactVerificationVerdict.INCOMPLETE)

    def test_n18_unauthorized_test_exemption_rejected(self) -> None:
        (self.ws / "m.py").write_text("x = 1\n", encoding="utf-8")
        spec = TrustedTaskExpectationSpec(
            task_id="T-N18",
            authorized_by="shoeb-ahmad",
            expected_artifacts=[ArtifactExpectation(relative_path="m.py", expected_operation=ArtifactOperation.CREATED)],
        )
        # policy_authorized=False or missing governance_decision_id must fail closed
        fake_exempt = TestExemptionPolicy(
            exempt=True,
            reason="Skip tests",
            governance_decision_id="",
            policy_authorized=False,
        )
        bundle = verify_execution_artifacts(
            verification_id="ver-n18",
            exec_context=self.ctx,
            task_spec=spec,
            test_exemption=fake_exempt,
        )
        self.assertEqual(bundle.verdict, ArtifactVerificationVerdict.FAILED)
        self.assertTrue(any("UNAUTHORIZED_TEST_EXEMPTION" in r for r in bundle.failure_reasons))
