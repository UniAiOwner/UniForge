"""P12.4: Autonomous Application Engineering Orchestrator & Checkpoint/Resume FSM."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from ui_designer.autonomous.generation import AutonomousGenerationEngine
from ui_designer.autonomous.governance import GovernanceController
from ui_designer.autonomous.models import (
    ApplicationBrief,
    ApplicationEngineeringPlan,
    AutonomyLevel,
    BuildExecutionResult,
    CertificationVerdict,
    EngineeringCertification,
    EngineeringCheckpoint,
    EngineeringEvent,
    EngineeringExecutionState,
    EngineeringRisk,
    EngineeringRun,
    GenerationRequest,
    ReleaseReadinessReport,
    RiskDisposition,
    TestExecutionResult,
    VisualFeedbackResult,
    WorkItemStatus,
)
from ui_designer.autonomous.planning import ApplicationPlanningEngine
from ui_designer.autonomous.requirements import RequirementsIntelligenceEngine
from ui_designer.autonomous.verification import AutonomousVerificationEngine
from ui_designer.autonomous.visual_feedback import VisualFeedbackController
from ui_designer.core.models import AuditSeverity
from ui_designer.design_intelligence.style_gate import ProjectStyleContract, load_style_lock
from ui_designer.intelligence.pattern_sanitizer import PatternSanitizer
from ui_designer.verification.models import BuildGateStatus
from ui_designer.visual_qa.reference_free_inspector import (
    inspect_layout_bounds,
    write_ui_qa_proof,
)

_RUN_STATE_FILE = ".uniforge_engineering_run.json"
logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _inherited_p10_p11_risks() -> List[EngineeringRisk]:
    return [
        EngineeringRisk(
            risk_id="RISK-P11-FLAG-SECURE",
            severity=AuditSeverity.MEDIUM,
            disposition=RiskDisposition.CARRIED_FORWARD,
            description="Live FLAG_SECURE pixel screenshots on target Android hardware cannot be captured without bypassing OS protection.",
            evidence="P11_PILOT_REPORT.md",
            closure_condition="Verify non-FLAG_SECURE staging build or on-device instrumentation screenshot.",
            blocking_p12=False,
        ),
        EngineeringRisk(
            risk_id="RISK-P10-P11-TALKBACK",
            severity=AuditSeverity.MEDIUM,
            disposition=RiskDisposition.CARRIED_FORWARD,
            description="Spoken TalkBack traversal, live IME keyboard occlusion, and Macrobenchmark remain unverified.",
            evidence="P11_FINAL_CERTIFICATION.md",
            closure_condition="Execute physical TalkBack & Macrobenchmark suite on target Android hardware.",
            blocking_p12=False,
        ),
        EngineeringRisk(
            risk_id="RISK-P10-FOLDABLE",
            severity=AuditSeverity.LOW,
            disposition=RiskDisposition.CARRIED_FORWARD,
            description="Physical tablet and foldable hinge transitions not yet tested on physical hardware.",
            evidence="P10_FINAL_CERTIFICATION.md",
            closure_condition="Run physical tablet/foldable verification.",
            blocking_p12=False,
        ),
    ]


class AutonomousEngineeringOrchestrator:
    """Coordinates P12 end-to-end lifecycle with checkpoints, safe resume, cancel, and audit trail."""

    def __init__(
        self,
        *,
        governance: Optional[GovernanceController] = None,
        requirements_engine: Optional[RequirementsIntelligenceEngine] = None,
        planning_engine: Optional[ApplicationPlanningEngine] = None,
        generation_engine: Optional[AutonomousGenerationEngine] = None,
        verification_engine: Optional[AutonomousVerificationEngine] = None,
        visual_controller: Optional[VisualFeedbackController] = None,
        require_style_lock: bool = False,
        style_contract: Optional[ProjectStyleContract] = None,
    ) -> None:
        self.governance = governance or GovernanceController()
        self.requirements_engine = requirements_engine or RequirementsIntelligenceEngine()
        self.planning_engine = planning_engine or ApplicationPlanningEngine()
        self.generation_engine = generation_engine or AutonomousGenerationEngine()
        self.verification_engine = verification_engine or AutonomousVerificationEngine()
        self.visual_controller = visual_controller or VisualFeedbackController(
            max_iterations=self.governance.max_refinement_iterations
        )
        self.require_style_lock = require_style_lock
        self.style_contract = style_contract

    def _append_event(
        self,
        run: EngineeringRun,
        state: EngineeringExecutionState,
        event_type: str,
        details: str,
    ) -> None:
        run.state = state
        run.events.append(
            EngineeringEvent(
                seq=len(run.events) + 1,
                timestamp=_now_iso(),
                state=state,
                event_type=event_type,
                details=self.governance.redact_secrets(details),
            )
        )

    def _save_run(self, run: EngineeringRun) -> None:
        ws = Path(run.workspace_dir).resolve()
        ws.mkdir(parents=True, exist_ok=True)
        run.checkpoint = EngineeringCheckpoint(
            run_id=run.run_id,
            brief_checksum=run.brief_checksum,
            current_state=run.state,
            completed_work_items=[
                w.work_item_id for w in (run.plan.work_items if run.plan else []) if w.status == "COMPLETED"
            ],
            failed_work_items=[
                w.work_item_id for w in (run.plan.work_items if run.plan else []) if w.status == "FAILED"
            ],
            cancelled=(run.state == EngineeringExecutionState.CANCELLED),
            updated_at=_now_iso(),
        )
        (ws / _RUN_STATE_FILE).write_text(
            json.dumps(run.model_dump(mode="json"), indent=2) + "\n",
            encoding="utf-8",
        )

    def cancel_run(self, workspace_dir: Path) -> EngineeringRun:
        ws = Path(workspace_dir).resolve()
        state_file = ws / _RUN_STATE_FILE
        if not state_file.is_file():
            raise FileNotFoundError(f"No engineering run checkpoint found at {state_file}")
        run = EngineeringRun.model_validate_json(state_file.read_text(encoding="utf-8"))
        self._append_event(run, EngineeringExecutionState.CANCELLED, "RUN_CANCELLED", "Run cancelled by operator.")
        self._save_run(run)
        return run

    def resume_run(
        self,
        workspace_dir: Path,
        *,
        run_real_gradle: bool = False,
        require_style_lock: Optional[bool] = None,
        style_contract: Optional[ProjectStyleContract] = None,
    ) -> EngineeringRun:
        ws = Path(workspace_dir).resolve()
        state_file = ws / _RUN_STATE_FILE
        if not state_file.is_file():
            raise FileNotFoundError(f"No engineering run checkpoint found at {state_file}")
        run = EngineeringRun.model_validate_json(state_file.read_text(encoding="utf-8"))
        if run.state == EngineeringExecutionState.CANCELLED:
            self._append_event(
                run,
                EngineeringExecutionState.CANCELLED,
                "RESUME_SKIPPED",
                "Cancelled run cannot resume without new explicit run.",
            )
            self._save_run(run)
            return run
        return self._execute_pipeline(
            run,
            run_real_gradle=run_real_gradle,
            resuming=True,
            require_style_lock=require_style_lock,
            style_contract=style_contract,
        )

    def execute(
        self,
        brief: ApplicationBrief,
        workspace_dir: Path,
        *,
        autonomy_level: AutonomyLevel = AutonomyLevel.LEVEL_4_CERTIFY,
        run_real_gradle: bool = False,
        require_style_lock: Optional[bool] = None,
        style_contract: Optional[ProjectStyleContract] = None,
    ) -> EngineeringRun:
        ws = Path(workspace_dir).resolve()
        ws.mkdir(parents=True, exist_ok=True)
        effective_require = self.require_style_lock if require_style_lock is None else require_style_lock
        effective_style = style_contract if style_contract is not None else self.style_contract
        if effective_style is None:
            effective_style = load_style_lock(ws, require=effective_require)
        brief_sha = self.requirements_engine.checksum_brief(brief)
        run_id = "run-" + hashlib.sha256(f"{brief.app_name}:{brief_sha}".encode()).hexdigest()[:12]

        # Idempotent reuse if completed run with identical brief exists
        state_file = ws / _RUN_STATE_FILE
        if state_file.is_file():
            try:
                existing = EngineeringRun.model_validate_json(state_file.read_text(encoding="utf-8"))
                if (
                    existing.brief_checksum == brief_sha
                    and existing.autonomy_level == autonomy_level
                    and existing.state in {EngineeringExecutionState.COMPLETED, EngineeringExecutionState.COMPLETED_WITH_WARNINGS}
                ):
                    self._append_event(
                        existing,
                        existing.state,
                        "IDEMPOTENT_REUSE",
                        "Reused completed engineering run with matching brief checksum.",
                    )
                    self._save_run(existing)
                    return existing
            except (OSError, ValueError) as exc:
                logger.debug("Ignoring unreadable orchestrator run state %s: %s", state_file, exc)

        run = EngineeringRun(
            run_id=run_id,
            autonomy_level=autonomy_level,
            state=EngineeringExecutionState.CREATED,
            brief=brief,
            brief_checksum=brief_sha,
            workspace_dir=str(ws),
        )
        self._append_event(run, EngineeringExecutionState.CREATED, "RUN_CREATED", f"Run {run_id} initialized.")
        self._save_run(run)
        return self._execute_pipeline(
            run,
            run_real_gradle=run_real_gradle,
            resuming=False,
            require_style_lock=effective_require,
            style_contract=effective_style,
        )

    def _execute_pipeline(
        self,
        run: EngineeringRun,
        *,
        run_real_gradle: bool,
        resuming: bool,
        require_style_lock: Optional[bool] = None,
        style_contract: Optional[ProjectStyleContract] = None,
    ) -> EngineeringRun:
        ws = Path(run.workspace_dir).resolve()
        effective_require = self.require_style_lock if require_style_lock is None else require_style_lock
        effective_style = style_contract if style_contract is not None else self.style_contract
        if effective_style is None:
            effective_style = load_style_lock(ws, require=effective_require)
        completed_ids = set(run.checkpoint.completed_work_items) if (resuming and run.checkpoint) else set()

        # Stage 1: Requirements Intelligence
        if run.plan is None:
            self._append_event(run, EngineeringExecutionState.REQUIREMENTS_ANALYSIS, "REQUIREMENTS_STARTED", "Analyzing brief.")
            reqs, req_errors = self.requirements_engine.analyze(run.brief)
            if req_errors:
                self._append_event(
                    run,
                    EngineeringExecutionState.BLOCKED,
                    "REQUIREMENTS_BLOCKED",
                    f"Validation errors: {'; '.join(req_errors)}",
                )
                cov = self.verification_engine.compute_requirement_coverage(
                    self.planning_engine.build_plan(run.brief, reqs), None, None
                )
                run.certification = EngineeringCertification(
                    run_id=run.run_id,
                    app_name=run.brief.app_name,
                    verdict="P12_BLOCKED",
                    autonomy_level=run.autonomy_level,
                    requirement_coverage=cov,
                    risks=_inherited_p10_p11_risks(),
                    limitations=req_errors,
                )
                self._save_run(run)
                return run

            self._append_event(run, EngineeringExecutionState.ARCHITECTURE_PLANNING, "PLANNING_STARTED", "Building DAG plan.")
            plan = self.planning_engine.build_plan(run.brief, reqs)
            run.plan = plan
            if not plan.screen_graph_valid:
                self._append_event(
                    run,
                    EngineeringExecutionState.BLOCKED,
                    "SCREEN_GRAPH_INVALID",
                    f"ScreenGraph errors: {'; '.join(plan.screen_graph_errors)}",
                )
                self._save_run(run)
                return run
            self._mark_work_item(plan, "WI-01-CONTRACT", "COMPLETED")
            self._save_run(run)

        plan: ApplicationEngineeringPlan = run.plan
        if run.autonomy_level in {AutonomyLevel.LEVEL_0_ANALYSE, AutonomyLevel.LEVEL_1_PLAN}:
            self._append_event(
                run,
                EngineeringExecutionState.COMPLETED,
                "PLAN_ONLY_COMPLETED",
                f"Stopped cleanly at autonomy boundary {run.autonomy_level.value}.",
            )
            self._save_run(run)
            return run

        # Stage 2: Generation
        if "WI-02-GENERATE" not in completed_ids or run.source_manifest is None:
            self._append_event(run, EngineeringExecutionState.GENERATION, "GENERATION_STARTED", "Compiling multi-screen sources.")
            manifest = self.generation_engine.generate(
                GenerationRequest(
                    run_id=run.run_id,
                    workspace_dir=str(ws),
                    contract=plan.application_contract,
                    input_checksum=run.brief_checksum,
                    style_contract=effective_style,
                )
            )
            run.source_manifest = manifest
            self._mark_work_item(plan, "WI-02-GENERATE", "COMPLETED")
            self._save_run(run)

        assert run.source_manifest is not None

        # Stage 3: Build Verification
        if "WI-03-COMPILE" not in completed_ids or run.build_result is None:
            self._append_event(run, EngineeringExecutionState.COMPILATION, "BUILD_STARTED", "Verifying build.")
            build_res: BuildExecutionResult = self.verification_engine.verify_build(
                ws, run.source_manifest, run_real_gradle=run_real_gradle
            )
            run.build_result = build_res
            if build_res.status == BuildGateStatus.BUILD_FAIL:
                self._mark_work_item(plan, "WI-03-COMPILE", "FAILED", build_res.details)
                self._append_event(run, EngineeringExecutionState.FAILED, "BUILD_FAILED", build_res.details)
                self._finalize_certification(run, forced_verdict="P12_FAIL")
                self._save_run(run)
                return run
            self._mark_work_item(plan, "WI-03-COMPILE", "COMPLETED")
            self._save_run(run)

        # Stage 4: Testing
        if "WI-04-TEST" not in completed_ids or run.test_result is None:
            self._append_event(run, EngineeringExecutionState.TESTING, "TESTS_STARTED", "Running verification tests.")
            test_res: TestExecutionResult = self.verification_engine.run_tests(ws, plan, run.source_manifest)
            run.test_result = test_res
            if test_res.failed > 0:
                self._mark_work_item(plan, "WI-04-TEST", "FAILED", "; ".join(test_res.failure_summary))
                self._append_event(run, EngineeringExecutionState.FAILED, "TESTS_FAILED", "; ".join(test_res.failure_summary))
                self._finalize_certification(run, forced_verdict="P12_FAIL")
                self._save_run(run)
                return run
            self._mark_work_item(plan, "WI-04-TEST", "COMPLETED")
            self._save_run(run)

        # Stage 5: Visual Feedback Loop (P11)
        if "WI-05-VISUAL" not in completed_ids or run.visual_feedback is None:
            self._append_event(run, EngineeringExecutionState.VISUAL_ANALYSIS, "VISUAL_LOOP_STARTED", "Running P11 visual feedback.")
            kotlin_sources = [
                p.read_text(encoding="utf-8", errors="ignore")
                for p in sorted(ws.rglob("*.kt"))[:200]
                if p.is_file()
            ]
            budget_no_blur = (
                effective_style is not None and effective_style.a11y_floor == "budget_no_blur"
            )
            qa_report = inspect_layout_bounds(
                (),
                kotlin_sources=kotlin_sources,
                budget_no_blur=budget_no_blur,
            )
            sanitized = PatternSanitizer.sanitize_and_score(
                plan.application_contract.app_name,
                plan.application_contract.start_screen_id,
                " ".join(s.name for s in plan.application_contract.screens),
            )
            if not sanitized.sanitization_verified:
                qa_report.passed = False
                qa_report.violations.extend(
                    f"PATTERN_SANITIZER_LEAK: {f}" for f in sanitized.leak_findings
                )
            artifact_sha256 = hashlib.sha256(
                "|".join(
                    f"{a.relative_path}:{a.sha256}"
                    for a in sorted(run.source_manifest.artifacts, key=lambda x: x.relative_path)
                ).encode("utf-8")
            ).hexdigest()
            write_ui_qa_proof(
                ws,
                style_pack_id=(
                    effective_style.style_pack_id.value
                    if effective_style is not None
                    else "pack_m3_expressive"
                ),
                report=qa_report,
                gates={
                    "pattern_sanitizer": "PASS" if sanitized.sanitization_verified else "BLOCKED",
                    "law_acc_001": "PASS" if qa_report.currency_float_violations == 0 else "BLOCKED",
                    "reference_free_qa": "PASS" if qa_report.passed else "BLOCKED",
                },
                artifact_sha256=artifact_sha256,
            )
            vfb: VisualFeedbackResult = self.visual_controller.run_feedback_loop(
                ws,
                plan,
                autonomy_level=run.autonomy_level,
                kotlin_sources=kotlin_sources,
                budget_no_blur=budget_no_blur,
                expected_artifact_sha256=artifact_sha256,
            )
            run.visual_feedback = vfb
            self._mark_work_item(plan, "WI-05-VISUAL", "COMPLETED")
            self._save_run(run)

        # Stage 6: Certification & Provenance
        self._append_event(run, EngineeringExecutionState.CERTIFICATION, "CERTIFICATION_STARTED", "Aggregating provenance.")
        self._finalize_certification(run)
        self._mark_work_item(plan, "WI-06-CERTIFY", "COMPLETED")
        final_state = (
            EngineeringExecutionState.COMPLETED
            if run.certification and run.certification.verdict == "P12_PASS"
            else EngineeringExecutionState.COMPLETED_WITH_WARNINGS
        )
        self._append_event(run, final_state, "RUN_FINISHED", f"Verdict: {run.certification.verdict if run.certification else 'UNKNOWN'}")
        self._save_run(run)
        return run

    def _mark_work_item(
        self,
        plan: ApplicationEngineeringPlan,
        work_item_id: str,
        status: WorkItemStatus,
        err: Optional[str] = None,
    ) -> None:
        for item in plan.work_items:
            if item.work_item_id == work_item_id:
                item.status = status
                item.error_message = err
                break

    def _finalize_certification(
        self,
        run: EngineeringRun,
        *,
        forced_verdict: Optional[CertificationVerdict] = None,
    ) -> None:
        assert run.plan is not None
        cov = self.verification_engine.compute_requirement_coverage(run.plan, run.build_result, run.test_result)
        risks = _inherited_p10_p11_risks()
        limitations: List[str] = []
        if run.build_result:
            limitations.extend(run.build_result.limitations)
        if run.visual_feedback:
            limitations.extend(run.visual_feedback.limitations)

        verdict: CertificationVerdict
        if forced_verdict:
            verdict = forced_verdict
        elif (
            run.build_result is not None
            and run.build_result.status == BuildGateStatus.BUILD_PASS
            and run.test_result is not None
            and run.test_result.failed == 0
            and cov.blocked_count == 0
        ):
            # Conditional pass when inherited device/TalkBack limitations remain open
            verdict = "P12_CONDITIONAL_PASS"
        elif run.test_result is not None and run.test_result.failed == 0:
            verdict = "P12_CONDITIONAL_PASS"
        else:
            verdict = "P12_PARTIALLY_COMPLETE"

        run.certification = EngineeringCertification(
            run_id=run.run_id,
            app_name=run.brief.app_name,
            verdict=verdict,
            autonomy_level=run.autonomy_level,
            requirement_coverage=cov,
            build_result=run.build_result,
            test_result=run.test_result,
            visual_feedback=run.visual_feedback,
            risks=risks,
            limitations=limitations,
        )
        checksums: Dict[str, str] = {"brief_sha256": run.brief_checksum}
        if run.build_result and run.build_result.apk_sha256:
            checksums["apk_sha256"] = run.build_result.apk_sha256
        run.release_readiness = ReleaseReadinessReport(
            run_id=run.run_id,
            ready_for_local_artifact_handoff=(verdict in {"P12_PASS", "P12_CONDITIONAL_PASS"}),
            requires_human_approval_for_release=True,
            blocking_items=[] if verdict != "P12_FAIL" else ["Build or test failure detected"],
            provenance_checksums=checksums,
        )
        run.provenance = {
            "run_id": run.run_id,
            "brief_checksum": run.brief_checksum,
            "plan_id": run.plan.plan_id,
            "artifact_count": len(run.source_manifest.artifacts) if run.source_manifest else 0,
            "verdict": verdict,
        }
