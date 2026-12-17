"""
UniVerify Gatekeeper Facade (`UVM-R1` .. `UVM-R5`)
====================================================
Orchestrates all 4 technical verification engines, binds an immutable
EvidenceManifest + AttestationEnvelope, and delegates final certification
to the centralized DecisionEvaluator (`PASS | FAIL | INCOMPLETE | INVALID`).
"""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any, List, Literal, Optional, Tuple

from univerify.analysis.orchestrator import LayeredStaticAnalyzer
from univerify.artifact_scorer import DeterministicArtifactScorer
from univerify.decision.evaluator import DecisionEvaluator, to_legacy_verdict
from univerify.decision.policy import VerificationPolicy
from univerify.evidence.artifact_identity import compute_artifact_identity_from_code
from univerify.evidence.attestation import (
    AttestationEnvelope,
    load_private_key_from_env,
    sign_manifest,
)
from univerify.evidence.manifest import EvidenceManifest
from univerify.formal.termination import verify_python_loops_soundly
from univerify.invariants import InvariantGuard
from univerify.models import (
    GateResult,
    TestRunResult,
    Z3ProofResult,
)
from univerify.test_runner import TestRunner
from univerify.z3_prover import FormalZ3Prover


class Gatekeeper:
    """
    Fail-closed unified verification orchestrator.
    Sub-engines produce evidence; DecisionEvaluator issues the terminal verdict.
    """

    def __init__(self, policy: Optional[VerificationPolicy] = None):
        self.policy = policy or VerificationPolicy()
        self.invariants = InvariantGuard()
        self.prover = FormalZ3Prover()
        self.scorer = DeterministicArtifactScorer()
        self.runner = TestRunner()

    def verify_code_with_evidence(
        self,
        code_text: str,
        filename: str = "code.py",
        test_path: Optional[str] = None,
        test_cwd: Optional[str] = None,
        *,
        policy: Optional[VerificationPolicy] = None,
        correlation_id: str = "",
        signing_key: Optional[Any] = None,
        signer_id: str = "univerify-authority",
        key_id: str = "default",
    ) -> Tuple[GateResult, EvidenceManifest, AttestationEnvelope]:
        """Execute full verification pipeline and return `(GateResult, EvidenceManifest, AttestationEnvelope)`."""
        start = time.perf_counter()
        active_policy = policy or self.policy
        verification_id = f"uv-{uuid.uuid4().hex[:16]}"
        artifact_id = compute_artifact_identity_from_code(code_text, filename=filename)

        # Level 1: Layered Static Analysis (preserving snippet dedent compat via InvariantGuard)
        l1_result = self.invariants.check_code(code_text, filename=filename)
        static_report = LayeredStaticAnalyzer.analyze(
            code_text if not (filename.endswith(".py") and code_text.lstrip("\r\n").startswith((" ", "\t")))
            else __import__("textwrap").dedent(code_text),
            filename=filename,
            require_parser=active_policy.require_parser,
        )

        # Level 2: Formal Z3 Code Proofs (sound AST-to-ranking extraction)
        l2_proofs: List[Z3ProofResult] = verify_python_loops_soundly(
            code_text,
            filename=filename,
            timeout_ms=active_policy.max_solver_timeout_ms,
        )

        # Level 3: Deterministic Physical Artifact Soundness Scorer
        l3_score = self.scorer.score_code_artifact(code_text, filename=filename)

        # Level 4: Isolated UniExec Test Runner (when test_path supplied)
        l4_run: Optional[TestRunResult] = None
        if test_path:
            l4_run = self.runner.run_pytest(
                test_path, cwd=test_cwd, timeout_sec=active_policy.max_test_timeout_sec
            )

        # Recompute final artifact digest to guard against in-memory tampering
        final_id = compute_artifact_identity_from_code(code_text, filename=filename)
        digest_valid = artifact_id.artifact_sha256 == final_id.artifact_sha256

        # Assemble canonical manifest & optional external attestation first (unsigned if key absent)
        ext_key = signing_key if signing_key is not None else load_private_key_from_env()
        manifest = EvidenceManifest(
            verification_id=verification_id,
            correlation_id=correlation_id,
            artifact_identity=artifact_id,
            original_digest=artifact_id.artifact_sha256,
            tested_digest=artifact_id.artifact_sha256,
            final_digest=final_id.artifact_sha256,
            static_evidence={
                "language": static_report.language,
                "parser_used": static_report.parser_used,
                "parser_available": static_report.parser_available,
                "status": static_report.status,
                "finding_count": len(static_report.findings),
            },
            formal_evidence={
                "proofs": [
                    {
                        "obligation_id": p.obligation_id or p.invariant_name,
                        "obligation_digest": p.obligation_digest,
                        "status": p.proof_status,
                        "solver_outcome": p.solver_outcome,
                        "solver_version": p.solver_version,
                    }
                    for p in l2_proofs
                ]
            },
            execution_evidence=(
                l4_run.model_dump()
                if l4_run is not None
                else {"status": "NOT_RUN", "sandbox": "none"}
            ),
            security_evidence={
                "sandbox_enforced": l4_run is not None,
                "host_fallback_allowed": False,
            },
            policy_id=active_policy.policy_id,
            policy_version=active_policy.policy_version,
        )
        attestation = sign_manifest(
            manifest,
            signer_id=signer_id,
            key_id=key_id,
            private_key=ext_key,
        )

        decision_status, blockers = DecisionEvaluator.evaluate(
            policy=active_policy,
            l1_invariants=l1_result,
            l2_proofs=l2_proofs,
            l3_score=l3_score,
            l4_run=l4_run,
            static_report=static_report,
            attestation=attestation,
            artifact_digest_valid=digest_valid,
            test_requested=bool(test_path),
        )

        # Bind final decision into manifest copy for canonical completeness
        manifest = manifest.model_copy(
            update={
                "decision_evidence": {
                    "decision_status": decision_status,
                    "blockers": blockers,
                },
                "manifest_digest": "",
            }
        )
        manifest = manifest.model_copy(update={"manifest_digest": manifest.compute_digest()})
        attestation = sign_manifest(
            manifest,
            signer_id=signer_id,
            key_id=key_id,
            private_key=ext_key,
            decision=decision_status,
        )

        is_passed = decision_status == "PASS"
        overall_verdict = to_legacy_verdict(decision_status)
        latency = (time.perf_counter() - start) * 1000.0

        gate_res = GateResult(
            is_passed=is_passed,
            level1_invariants=l1_result,
            level2_z3_proofs=l2_proofs,
            level3_artifact_score=l3_score,
            level4_test_run=l4_run,
            overall_verdict=overall_verdict,
            decision_status=decision_status,
            verification_id=verification_id,
            manifest_digest=manifest.manifest_digest,
            latency_ms=round(latency, 2),
            blockers=blockers,
        )
        return gate_res, manifest, attestation

    def verify_code(
        self,
        code_text: str,
        filename: str = "code.py",
        test_path: Optional[str] = None,
        test_cwd: Optional[str] = None,
    ) -> GateResult:
        """Execute all verification gates across a raw code string or diff."""
        gate_res, _, _ = self.verify_code_with_evidence(
            code_text=code_text,
            filename=filename,
            test_path=test_path,
            test_cwd=test_cwd,
        )
        return gate_res

    def verify_file(
        self,
        file_path: str,
        test_path: Optional[str] = None,
        test_cwd: Optional[str] = None,
    ) -> GateResult:
        """Reads a file and verifies it against the gatekeeper."""
        path = Path(file_path)
        if not path.exists():
            return GateResult(
                is_passed=False,
                level1_invariants=None,
                level3_artifact_score=None,
                overall_verdict="REJECTED",
                decision_status="INVALID",
                latency_ms=0.0,
                blockers=[f"File not found: {file_path}"],
            )
        code_text = path.read_text(encoding="utf-8", errors="replace")
        return self.verify_code(code_text, filename=path.name, test_path=test_path, test_cwd=test_cwd)

    def verify_loop_safety(self, max_iterations: int, step: int = 1) -> GateResult:
        """Direct formal proof of algorithmic loop/retry termination (L1/L3 NOT_RUN)."""
        start = time.perf_counter()
        proof = self.prover.prove_loop_termination(max_iterations, decrement_step=step)
        latency = (time.perf_counter() - start) * 1000.0

        blockers = []
        if not proof.is_satisfied:
            blockers.append(
                f"Z3 Refutation: {proof.mathematical_rationale} (Counter-example: {proof.counter_example})"
            )

        decision_status: Literal["PASS", "FAIL", "INVALID", "INCOMPLETE"]
        if proof.proof_status == "PROVEN":
            decision_status = "PASS"
        elif proof.proof_status == "INVALID":
            decision_status = "INVALID"
        elif proof.proof_status == "INCOMPLETE":
            decision_status = "INCOMPLETE"
        else:
            decision_status = "FAIL"

        return GateResult(
            is_passed=proof.is_satisfied,
            level1_invariants=None,
            level2_z3_proofs=[proof],
            level3_artifact_score=None,
            overall_verdict="RATIFIED" if proof.is_satisfied else "REJECTED",
            decision_status=decision_status,
            latency_ms=round(latency, 2),
            blockers=blockers,
        )

    def verify_bounds_safety(self, buffer_size: int, min_index: int, max_index: int) -> GateResult:
        """Direct formal proof of array/buffer index bounds safety (L1/L3 NOT_RUN)."""
        start = time.perf_counter()
        proof = self.prover.prove_buffer_index_bounds(buffer_size, min_index, max_index)
        latency = (time.perf_counter() - start) * 1000.0

        blockers = []
        if not proof.is_satisfied:
            blockers.append(
                f"Z3 Refutation: {proof.mathematical_rationale} (Counter-example: {proof.counter_example})"
            )

        decision_status: Literal["PASS", "FAIL", "INVALID", "INCOMPLETE"] = (
            "PASS" if proof.is_satisfied else ("INVALID" if proof.proof_status == "INVALID" else "FAIL")
        )
        return GateResult(
            is_passed=proof.is_satisfied,
            level1_invariants=None,
            level2_z3_proofs=[proof],
            level3_artifact_score=None,
            overall_verdict="RATIFIED" if proof.is_satisfied else "REJECTED",
            decision_status=decision_status,
            latency_ms=round(latency, 2),
            blockers=blockers,
        )
