#!/usr/bin/env python3
"""UniForge 3.0 Evolution Orchestrator (T5.2).

Reuses ``unigov.evolution.SandboxEvolutionEngine`` (single evolution ledger)
and layers ``UF-BM`` metrics (``retrieval_recall``, ``token_count``,
``latency_ms``, ``pass_rate``), ``UniExec`` isolation verification,
``UniVerify`` (``EvidenceAssuranceGate``) qualification, and automatic rollback
on post-apply regression.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from uniexec.platforms.linux import verify_sandbox_trust_posture
from unigov.evolution import (
    EvolutionProposal,
    EvolutionStatus,
    EvolutionTarget,
    SandboxEvolutionEngine,
)
from univerify.assurance_gate import (
    AssuranceGateResult,
    EvidenceAssuranceGate,
    EvidenceItem,
    EvidenceKind,
)

from uniforge.uf_bm_runner import (
    UFBMStatisticalReport,
    UFBMSuiteRunner,
    UFBMTrialPoint,
    evaluate_paired_trials,
)


class UFBMMetrics(BaseModel):
    """Benchmark metrics for UniForge 3.0 self-evolution (UF-BM)."""

    retrieval_recall: float = Field(ge=0.0, le=1.0)
    token_count: int = Field(ge=0)
    latency_ms: float = Field(ge=0.0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    test_pass_count: int = Field(default=1, ge=0)


class UFBMEvaluationResult(BaseModel):
    """Combined outcome of UF-BM evaluation, isolation, assurance, and ledger state."""

    model_config = ConfigDict(frozen=True)

    proposal: EvolutionProposal
    baseline_metrics: UFBMMetrics
    candidate_metrics: UFBMMetrics
    isolation_verified: bool
    isolation_details: dict[str, Any] = Field(default_factory=dict)
    assurance_result: AssuranceGateResult | None = None
    improved: bool
    promoted: bool = False
    rolled_back: bool = False
    reasons: list[str] = Field(default_factory=list)
    statistical_report: UFBMStatisticalReport | None = None
    source_tag: str = "SYNTHETIC_UNVERIFIED"


class EvolutionOrchestrator:
    """Orchestrates UF-BM evolution proposals on top of ``SandboxEvolutionEngine``."""

    def __init__(
        self,
        repo_root: Path,
        *,
        ledger_db: Path | None = None,
        assurance_gate: EvidenceAssuranceGate | None = None,
        isolation_checker: Callable[[], dict[str, Any]] | None = None,
    ) -> None:
        self.engine = SandboxEvolutionEngine(repo_root=repo_root, ledger_db=ledger_db)
        self.assurance_gate = assurance_gate or EvidenceAssuranceGate()
        self._isolation_checker = isolation_checker or verify_sandbox_trust_posture

    def check_isolation(self) -> tuple[bool, dict[str, Any]]:
        """Run UniExec sandbox trust posture check; fails closed on error or unverified posture."""
        try:
            details = dict(self._isolation_checker())
        except Exception as exc:  # noqa: BLE001
            return False, {"verified": False, "error": str(exc)}
        verified = bool(details.get("verified", False))
        return verified, details

    @staticmethod
    def evaluate_uf_bm_delta(
        baseline: UFBMMetrics,
        candidate: UFBMMetrics,
    ) -> tuple[bool, list[str]]:
        """Verify zero regressions across UF-BM metrics and at least one strict improvement."""
        regressions: list[str] = []
        if candidate.pass_rate < baseline.pass_rate:
            regressions.append(
                f"pass_rate regressed ({baseline.pass_rate:.4f} -> {candidate.pass_rate:.4f})"
            )
        if candidate.retrieval_recall < baseline.retrieval_recall:
            regressions.append(
                f"retrieval_recall regressed ({baseline.retrieval_recall:.4f} -> {candidate.retrieval_recall:.4f})"
            )
        if candidate.latency_ms > baseline.latency_ms:
            regressions.append(
                f"latency_ms regressed ({baseline.latency_ms:.2f} -> {candidate.latency_ms:.2f})"
            )
        if candidate.token_count > baseline.token_count:
            regressions.append(
                f"token_count regressed ({baseline.token_count} -> {candidate.token_count})"
            )

        if regressions:
            return False, regressions

        improved = (
            candidate.pass_rate > baseline.pass_rate
            or candidate.retrieval_recall > baseline.retrieval_recall
            or candidate.latency_ms < baseline.latency_ms
            or candidate.token_count < baseline.token_count
        )
        if not improved:
            return False, ["No strict improvement observed across UF-BM metrics."]
        return True, []

    def _reject_proposal(
        self,
        proposal: EvolutionProposal,
        reason: str,
    ) -> EvolutionProposal:
        proposal.status = EvolutionStatus.REJECTED
        proposal.rejection_reason = reason
        self.engine.ledger.record_proposal(proposal)
        return proposal

    def propose_and_evaluate(
        self,
        *,
        target_file: Path | str,
        candidate_content: str,
        baseline_metrics: UFBMMetrics,
        candidate_metrics: UFBMMetrics,
        target_metric: EvolutionTarget = EvolutionTarget.LATENCY,
        evidence_items: Sequence[EvidenceItem] = (),
        expected_revision_id: str | None = None,
    ) -> UFBMEvaluationResult:
        """Evaluate candidate via SandboxEvolutionEngine, UniExec isolation, UF-BM, and UniVerify."""
        proposal = self.engine.evaluate_candidate(
            target_file=target_file,
            candidate_content=candidate_content,
            target_metric=target_metric,
            baseline_test_count=baseline_metrics.test_pass_count,
            candidate_test_count=candidate_metrics.test_pass_count,
            baseline_latency_ms=baseline_metrics.latency_ms,
            candidate_latency_ms=candidate_metrics.latency_ms,
        )

        # Persist full UF-BM metrics inside the single SandboxEvolutionEngine ledger.
        proposal.baseline_metrics.update(baseline_metrics.model_dump())
        proposal.candidate_metrics.update(candidate_metrics.model_dump())
        self.engine.ledger.record_proposal(proposal)

        isolation_ok, isolation_details = self.check_isolation()
        improved, delta_reasons = self.evaluate_uf_bm_delta(baseline_metrics, candidate_metrics)

        if proposal.status == EvolutionStatus.REJECTED:
            return UFBMEvaluationResult(
                proposal=proposal,
                baseline_metrics=baseline_metrics,
                candidate_metrics=candidate_metrics,
                isolation_verified=isolation_ok,
                isolation_details=isolation_details,
                improved=improved,
                reasons=[proposal.rejection_reason or "Rejected by SandboxEvolutionEngine"],
            )

        if not isolation_ok:
            reason = f"UniExec isolation check failed: {isolation_details}"
            proposal = self._reject_proposal(proposal, reason)
            return UFBMEvaluationResult(
                proposal=proposal,
                baseline_metrics=baseline_metrics,
                candidate_metrics=candidate_metrics,
                isolation_verified=False,
                isolation_details=isolation_details,
                improved=improved,
                reasons=[reason],
            )

        if not improved:
            reason = f"UF-BM regression/no-improvement: {'; '.join(delta_reasons)}"
            proposal = self._reject_proposal(proposal, reason)
            return UFBMEvaluationResult(
                proposal=proposal,
                baseline_metrics=baseline_metrics,
                candidate_metrics=candidate_metrics,
                isolation_verified=True,
                isolation_details=isolation_details,
                improved=False,
                reasons=delta_reasons,
            )

        assurance = self.assurance_gate.evaluate(
            evidence_items,
            expected_revision_id=expected_revision_id,
        )
        if not assurance.passed or not evidence_items:
            reasons_list = list(assurance.rejected_reasons) if not assurance.passed else ["EMPTY_EVIDENCE_ITEMS"]
            reason = f"EvidenceAssuranceGate rejected: {'; '.join(reasons_list)}"
            proposal = self._reject_proposal(proposal, reason)
            return UFBMEvaluationResult(
                proposal=proposal,
                baseline_metrics=baseline_metrics,
                candidate_metrics=candidate_metrics,
                isolation_verified=True,
                isolation_details=isolation_details,
                assurance_result=assurance,
                improved=True,
                reasons=reasons_list,
                source_tag="SYNTHETIC_UNVERIFIED",
            )

        proposal.assurance_passed = True
        proposal.assurance_evidence_id = evidence_items[0].evidence_id
        self.engine.ledger.record_proposal(proposal)

        return UFBMEvaluationResult(
            proposal=proposal,
            baseline_metrics=baseline_metrics,
            candidate_metrics=candidate_metrics,
            isolation_verified=True,
            isolation_details=isolation_details,
            assurance_result=assurance,
            improved=True,
            reasons=[],
            source_tag="SYNTHETIC_UNVERIFIED",
        )

    def approve_and_promote(
        self,
        eval_result: UFBMEvaluationResult,
        *,
        human_approved_by: str = "founder",
        allow_synthetic_unverified: bool = False,
    ) -> tuple[bool, str, UFBMEvaluationResult]:
        """Promote a qualified PENDING_APPROVAL proposal via ``SandboxEvolutionEngine``."""
        if not eval_result.isolation_verified:
            return False, "Cannot promote without verified UniExec isolation.", eval_result
        if not eval_result.improved:
            return False, "Cannot promote without UF-BM improvement.", eval_result
        if eval_result.assurance_result is None or not eval_result.assurance_result.passed:
            return False, "Cannot promote without passing EvidenceAssuranceGate.", eval_result

        if not allow_synthetic_unverified:
            if eval_result.source_tag != "UF_BM_SUITE_RUNNER":
                return False, (
                    f"Promotion blocked: source_tag='{eval_result.source_tag}' is not attested by UFBMSuiteRunner."
                ), eval_result
            if not eval_result.proposal.runner_execution_id or not self.engine.ledger.verify_runner_receipt(
                eval_result.proposal.runner_execution_id,
                candidate_sha256=eval_result.proposal.candidate_sha256,
            ):
                return False, (
                    "Promotion blocked: missing or forged UFBMSuiteRunner DB receipt in .unigov/evolution.db."
                ), eval_result
        else:
            self.engine.ledger.append_audit_event(
                eval_result.proposal.proposal_id,
                "SYNTHETIC_UNVERIFIED_PROMOTE_FLAG",
                human_approved_by,
                "allow_synthetic_unverified=True exercised",
            )

        ev_id = eval_result.proposal.assurance_evidence_id or ""
        ok, msg = self.engine.approve_and_apply(
            eval_result.proposal.proposal_id,
            human_approved_by=human_approved_by,
            assurance_evidence_id=ev_id,
            require_runner_receipt=not allow_synthetic_unverified,
        )
        updated = self.engine.ledger.get_proposal(eval_result.proposal.proposal_id) or eval_result.proposal
        new_result = eval_result.model_copy(
            update={
                "proposal": updated,
                "promoted": ok,
                "reasons": [] if ok else [msg],
            }
        )
        return ok, msg, new_result

    def verify_post_apply_or_rollback(
        self,
        proposal_id: str,
        *,
        baseline_metrics: UFBMMetrics,
        post_apply_metrics: UFBMMetrics,
    ) -> UFBMEvaluationResult:
        """Automatically roll back an applied proposal if post-apply UF-BM metrics degrade."""
        proposal = self.engine.ledger.get_proposal(proposal_id)
        if proposal is None:
            raise ValueError(f"Proposal '{proposal_id}' not found in SandboxEvolutionEngine ledger.")

        ok_no_regression, reasons = self.evaluate_uf_bm_delta(baseline_metrics, post_apply_metrics)
        # Note: if post-apply equals baseline (no strict improvement), check specifically for degradation.
        degraded = (
            post_apply_metrics.pass_rate < baseline_metrics.pass_rate
            or post_apply_metrics.retrieval_recall < baseline_metrics.retrieval_recall
            or post_apply_metrics.latency_ms > baseline_metrics.latency_ms
            or post_apply_metrics.token_count > baseline_metrics.token_count
        )

        if degraded and proposal.status == EvolutionStatus.APPLIED:
            rb_ok, rb_msg = self.engine.rollback(proposal_id)
            updated = self.engine.ledger.get_proposal(proposal_id) or proposal
            return UFBMEvaluationResult(
                proposal=updated,
                baseline_metrics=baseline_metrics,
                candidate_metrics=post_apply_metrics,
                isolation_verified=True,
                improved=False,
                promoted=False,
                rolled_back=rb_ok,
                reasons=reasons if rb_ok else [*reasons, rb_msg],
            )

        return UFBMEvaluationResult(
            proposal=proposal,
            baseline_metrics=baseline_metrics,
            candidate_metrics=post_apply_metrics,
            isolation_verified=True,
            improved=ok_no_regression,
            promoted=proposal.status == EvolutionStatus.APPLIED,
            rolled_back=False,
            reasons=[] if not degraded else reasons,
        )

    def propose_and_evaluate_paired(
        self,
        *,
        target_file: Path | str,
        candidate_content: str,
        baseline_trials: Sequence[UFBMTrialPoint] | None = None,
        candidate_trials: Sequence[UFBMTrialPoint] | None = None,
        baseline_root: Path | None = None,
        candidate_root: Path | None = None,
        n_trials: int = 10,
        profile: str = "ci",
        target_metric: EvolutionTarget = EvolutionTarget.LATENCY,
        evidence_items: Sequence[EvidenceItem] = (),
        expected_revision_id: str | None = None,
    ) -> UFBMEvaluationResult:
        """Evaluate candidate using N>=10 paired UF-BM trials (bootstrap 95% CI + Wilcoxon + Holm)."""
        if baseline_trials is None or candidate_trials is None:
            if baseline_root is None or candidate_root is None:
                raise ValueError("Provide either (baseline_trials, candidate_trials) or (baseline_root, candidate_root).")
            b_pts, c_pts, stat_report = UFBMSuiteRunner.run_paired_trials(
                baseline_root, candidate_root, n_trials=n_trials, profile=profile
            )
        else:
            b_pts = list(baseline_trials)
            c_pts = list(candidate_trials)
            stat_report = evaluate_paired_trials(b_pts, c_pts, profile=profile)

        base_m = UFBMMetrics(
            retrieval_recall=stat_report.metrics["retrieval_recall"].baseline_median,
            token_count=int(round(stat_report.metrics["token_count"].baseline_median)),
            latency_ms=stat_report.metrics["latency_ms"].baseline_median,
            pass_rate=stat_report.metrics["pass_rate"].baseline_median,
            test_pass_count=max(1, len(b_pts)),
        )
        cand_m = UFBMMetrics(
            retrieval_recall=stat_report.metrics["retrieval_recall"].candidate_median,
            token_count=int(round(stat_report.metrics["token_count"].candidate_median)),
            latency_ms=stat_report.metrics["latency_ms"].candidate_median,
            pass_rate=stat_report.metrics["pass_rate"].candidate_median,
            test_pass_count=max(1, len(c_pts)),
        )
        effective_evidence = list(evidence_items)
        effective_rev = expected_revision_id
        if not effective_evidence and stat_report.runner_execution_id and stat_report.source_tag == "UF_BM_SUITE_RUNNER":
            import hashlib as _hashlib

            cand_rev = _hashlib.sha256(candidate_content.encode("utf-8")).hexdigest()[:12]
            effective_rev = effective_rev or cand_rev
            effective_evidence = [
                EvidenceItem(
                    evidence_id=stat_report.runner_execution_id,
                    kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
                    revision_id=effective_rev,
                    source="uf_bm_runner",
                    summary=f"UFBMSuiteRunner paired evaluation ({stat_report.n_trials} trials, promote_allowed={stat_report.promote_allowed})",
                )
            ]

        res = self.propose_and_evaluate(
            target_file=target_file,
            candidate_content=candidate_content,
            baseline_metrics=base_m,
            candidate_metrics=cand_m,
            target_metric=target_metric,
            evidence_items=effective_evidence,
            expected_revision_id=effective_rev,
        )
        if res.proposal.status == EvolutionStatus.PENDING_APPROVAL and stat_report.runner_execution_id:
            self.engine.ledger.record_runner_receipt(
                runner_execution_id=stat_report.runner_execution_id,
                baseline_tree_sha256=stat_report.baseline_tree_sha256,
                candidate_sha256=res.proposal.candidate_sha256,
                eval_suite_sha256=stat_report.eval_suite_sha256,
                n_trials=stat_report.n_trials,
                distinct_task_count=stat_report.distinct_task_count,
                promote_allowed=stat_report.promote_allowed,
            )
            res.proposal.runner_execution_id = stat_report.runner_execution_id
            self.engine.ledger.record_proposal(res.proposal)

        if not stat_report.promote_allowed:
            rejected = self._reject_proposal(
                res.proposal,
                f"UF-BM statistical gate blocked: {'; '.join(stat_report.reasons)}",
            )
            return res.model_copy(
                update={
                    "proposal": rejected,
                    "improved": False,
                    "promoted": False,
                    "statistical_report": stat_report,
                    "source_tag": stat_report.source_tag,
                    "reasons": stat_report.reasons,
                }
            )
        return res.model_copy(
            update={
                "statistical_report": stat_report,
                "source_tag": stat_report.source_tag,
            }
        )
