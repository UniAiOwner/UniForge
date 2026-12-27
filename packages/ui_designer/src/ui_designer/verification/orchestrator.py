"""WS-04 & WS-13: P5 Runtime Verification Orchestrator & L01-L14 Evidence Integrator."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from ui_designer.android.runtime.build import AndroidBuildGate
from ui_designer.android.runtime.device import select_target_device
from ui_designer.android.runtime.environment import RuntimeEnvironmentInspector
from ui_designer.android.runtime.privacy import PrivacyAndPermissionVerifier
from ui_designer.android.runtime.screenshot import ScreenshotCaptureEngine
from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import LayerId, LayerStatus
from ui_designer.design_intelligence.style_gate import load_style_lock
from ui_designer.intelligence.pattern_sanitizer import PatternSanitizer
from ui_designer.verification.layer_audit import LayerAuditEngine
from ui_designer.verification.models import (
    AndroidDeviceInfo,
    BuildGateStatus,
    LayerEvidence,
    P5VerificationReport,
    RuntimeTestResult,
    ScreenshotArtifact,
    VisualComparisonResult,
)
from ui_designer.verification.plan import RuntimeVerificationPlanner
from ui_designer.visual_qa.baseline import VisualBaselineManager
from ui_designer.visual_qa.comparison import VisualComparisonEngine
from ui_designer.visual_qa.reference_free_inspector import (
    SemanticBox,
    inspect_layout_bounds,
    verify_ui_qa_proof,
    write_ui_qa_proof,
)


class P5RuntimeOrchestrator:
    """Executes truthful build, privacy, device, screenshot & visual QA verification."""

    def __init__(
        self,
        *,
        env_inspector: Optional[RuntimeEnvironmentInspector] = None,
        build_gate: Optional[AndroidBuildGate] = None,
        screenshot_engine: Optional[ScreenshotCaptureEngine] = None,
        visual_engine: Optional[VisualComparisonEngine] = None,
    ) -> None:
        self.env_inspector = env_inspector or RuntimeEnvironmentInspector()
        self.build_gate = build_gate or AndroidBuildGate()
        self.screenshot_engine = screenshot_engine or ScreenshotCaptureEngine()
        self.visual_engine = visual_engine or VisualComparisonEngine()
        self.planner = RuntimeVerificationPlanner()
        self.privacy = PrivacyAndPermissionVerifier()
        self.p2_audit = LayerAuditEngine()

    def verify(
        self,
        contract: UniDesignContract,
        project_path: Path,
        *,
        device_serial: Optional[str] = None,
        artifacts_dir: Optional[Path] = None,
        baselines_dir: Optional[Path] = None,
        require_style_lock: bool = False,
        require_qa_proof: bool = False,
        semantic_boxes: Optional[Sequence[SemanticBox]] = None,
        rendered_image: Optional[Path] = None,
        density_scale: float = 1.0,
    ) -> P5VerificationReport:
        root = Path(project_path).resolve()
        style_contract = load_style_lock(root, require=require_style_lock)
        style_pack_id = style_contract.style_pack_id.value if style_contract else "pack_m3_expressive"
        budget_no_blur = (style_contract.a11y_floor == "budget_no_blur") if style_contract else False

        p2_report = self.p2_audit.audit(contract, root)
        proj_hash = p2_report.discovery.source_tree_hash or "empty"
        plan = self.planner.build_plan(contract, root, project_hash=proj_hash)
        env = self.env_inspector.inspect()

        selected_device: Optional[AndroidDeviceInfo] = None
        device_error: Optional[str] = None
        if env.ready_device_serials or device_serial is not None:
            try:
                selected_device = select_target_device(env, device_serial)
            except (LookupError, RuntimeError, ValueError) as exc:
                device_error = str(exc)
        else:
            device_error = "No ready Android device or running emulator connected."

        build_res = self.build_gate.verify_build(
            root,
            env,
            device_serial=selected_device.serial if selected_device else None,
        )
        privacy_findings = self.privacy.inspect(contract, root)

        now = datetime.now(timezone.utc).isoformat()
        env_fp = (
            f"device={selected_device.serial};api={selected_device.api_level}"
            if selected_device
            else "device=none;api=none"
        )

        screenshots: List[ScreenshotArtifact] = []
        visual_results: List[VisualComparisonResult] = []
        test_results: List[RuntimeTestResult] = []

        can_capture = (
            selected_device is not None
            and env.adb_path is not None
            and build_res.status == BuildGateStatus.BUILD_PASS
            and artifacts_dir is not None
        )

        if can_capture and artifacts_dir is not None and selected_device is not None and env.adb_path is not None:
            shot_path = Path(artifacts_dir) / "screenshots" / f"{plan.plan_id}_entry.png"
            shot = self.screenshot_engine.capture(
                adb_path=env.adb_path,
                device=selected_device,
                out_path=shot_path,
                test_id="P5-VIS-001",
                route=contract.navigation.route if contract.navigation else "entry",
                build_hash=build_res.apk_sha256 or proj_hash,
            )
            screenshots.append(shot)
            baseline_p = (
                VisualBaselineManager(baselines_dir).get_approved_baseline("entry")
                if baselines_dir is not None
                else None
            )
            cmp_res = self.visual_engine.compare(
                screenshot_path=Path(shot.file_path),
                baseline_path=baseline_p,
                screenshot_id=shot.screenshot_id,
                diff_output_path=Path(artifacts_dir) / "visual_diffs" / f"{shot.screenshot_id}_diff.png",
            )
            visual_results.append(cmp_res)

        for tc in plan.test_cases:
            if tc.category == "privacy":
                has_fail = any(f["static_status"] == LayerStatus.FAIL.value for f in privacy_findings)
                has_warn = any(f["static_status"] == LayerStatus.WARN.value for f in privacy_findings)
                status = LayerStatus.FAIL if has_fail else (LayerStatus.WARN if has_warn else LayerStatus.UNVERIFIED)
                actual = (
                    "; ".join(f["detail"] for f in privacy_findings)
                    if privacy_findings
                    else "No privacy/permission triggers in contract."
                )
                lims = ["Runtime FLAG_SECURE screenshot block & permission dialog require live device execution."]
            elif tc.category == "visual" and visual_results:
                vr = visual_results[0]
                if vr.status.value == "VISUAL_PASS":
                    status = LayerStatus.PASS
                elif vr.status.value == "VISUAL_FAIL":
                    status = LayerStatus.FAIL
                elif vr.status.value == "VISUAL_WARN":
                    status = LayerStatus.WARN
                else:
                    status = LayerStatus.UNVERIFIED
                actual = vr.details
                lims = []
            else:
                status = LayerStatus.UNVERIFIED
                actual = f"Runtime check not executed: {device_error or build_res.details}"
                lims = [device_error or build_res.details]

            test_results.append(
                RuntimeTestResult(
                    test_id=tc.test_id,
                    layer_id=tc.layer_id,
                    category=tc.category,
                    expected_behavior=tc.expected_behavior,
                    actual_behavior=actual,
                    status=status,
                    environment_fingerprint=env_fp,
                    artifact_refs=[s.file_path for s in screenshots] if tc.category == "visual" else [],
                    limitations=lims,
                    executed_at=now,
                    project_hash=proj_hash,
                )
            )

        by_layer: Dict[LayerId, List[RuntimeTestResult]] = {lid: [] for lid in LayerId}
        for r in test_results:
            by_layer[r.layer_id].append(r)

        layer_evidence: List[LayerEvidence] = []
        for l_res in p2_report.layers:
            lid = l_res.layer_id
            if l_res.status == LayerStatus.NOT_APPLICABLE:
                layer_evidence.append(
                    LayerEvidence(
                        layer_id=lid,
                        static_status=LayerStatus.NOT_APPLICABLE,
                        runtime_status=LayerStatus.NOT_APPLICABLE,
                        visual_status=LayerStatus.NOT_APPLICABLE,
                        accessibility_status=LayerStatus.NOT_APPLICABLE,
                        performance_status=LayerStatus.NOT_APPLICABLE,
                        limitations=[f"Excluded: {l_res.exclusion_reason}"],
                    )
                )
                continue
            r_items = by_layer[lid]
            r_statuses = {x.status for x in r_items}
            rt_stat = (
                LayerStatus.FAIL
                if LayerStatus.FAIL in r_statuses
                else (LayerStatus.WARN if LayerStatus.WARN in r_statuses else (LayerStatus.PASS if r_statuses == {LayerStatus.PASS} else LayerStatus.UNVERIFIED))
            )
            layer_evidence.append(
                LayerEvidence(
                    layer_id=lid,
                    static_status=l_res.static_status,
                    runtime_status=rt_stat,
                    visual_status=rt_stat if lid == LayerId.L14 and visual_results else LayerStatus.UNVERIFIED,
                    accessibility_status=LayerStatus.UNVERIFIED,
                    performance_status=LayerStatus.UNVERIFIED,
                    evidence_refs=[ref for x in r_items for ref in x.artifact_refs],
                    limitations=["TalkBack, 2.0x font scale, and Macrobenchmark remain UNVERIFIED without live device."],
                )
            )

        kotlin_sources = [
            p.read_text(encoding="utf-8", errors="ignore")
            for p in sorted(root.rglob("*.kt"))[:200]
            if p.is_file()
        ]
        sanitized = PatternSanitizer.sanitize_and_score(
            contract.contract_id,
            getattr(contract, "screen_title", contract.contract_id),
            contract.model_dump_json(),
        )
        shot_for_qa: Optional[Path] = Path(screenshots[0].file_path) if screenshots else rendered_image
        qa_report = inspect_layout_bounds(
            semantic_boxes or (),
            kotlin_sources=kotlin_sources,
            budget_no_blur=budget_no_blur,
            rendered_image=shot_for_qa,
            density_scale=density_scale,
        )
        if not sanitized.sanitization_verified:
            qa_report.passed = False
            qa_report.violations.extend(f"PATTERN_SANITIZER_LEAK: {f}" for f in sanitized.leak_findings)

        artifact_sha256 = (
            screenshots[0].sha256
            if screenshots
            else hashlib.sha256(proj_hash.encode("utf-8")).hexdigest()
        )
        write_ui_qa_proof(
            root,
            style_pack_id=style_pack_id,
            report=qa_report,
            gates={
                "pattern_sanitizer": "PASS" if sanitized.sanitization_verified else "BLOCKED",
                "law_acc_001": "PASS" if qa_report.currency_float_violations == 0 else "BLOCKED",
                "reference_free_qa": "PASS" if qa_report.passed else "BLOCKED",
            },
            artifact_sha256=artifact_sha256,
        )
        if require_qa_proof:
            verify_ui_qa_proof(root, expected_artifact_sha256=artifact_sha256)

        all_rt = {tr.status for tr in test_results}
        overall_rt = (
            LayerStatus.FAIL
            if LayerStatus.FAIL in all_rt
            else (LayerStatus.UNVERIFIED if LayerStatus.UNVERIFIED in all_rt else (LayerStatus.WARN if LayerStatus.WARN in all_rt else LayerStatus.PASS))
        )

        run_id = f"p5-{hashlib.sha256(f'{plan.plan_id}:{now}'.encode('utf-8')).hexdigest()[:10]}"
        limitations = [
            f"Build gate: {build_res.status.value} ({build_res.details})",
            f"Device target: {selected_device.serial if selected_device else (device_error or 'none')}",
            "Static PASS never promotes runtime UNVERIFIED to PASS.",
        ]

        return P5VerificationReport(
            run_id=run_id,
            project_path=str(root),
            contract_id=contract.contract_id,
            environment=env,
            build_gate=build_res,
            plan=plan,
            test_results=test_results,
            screenshots=screenshots,
            visual_comparisons=visual_results,
            layer_evidence=layer_evidence,
            privacy_findings=privacy_findings,
            overall_runtime_status=overall_rt,
            limitations=limitations,
        )
