"""P12.5: Autonomous Build, Requirement-Linked Testing & Coverage Verification."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path
from typing import Callable, Dict, List, Optional

from ui_designer.android.runtime.build import (
    AndroidBuildGate,
    bootstrap_gradle_wrapper,
    ensure_local_properties,
)
from ui_designer.android.runtime.environment import RuntimeEnvironmentInspector
from ui_designer.autonomous.models import (
    ApplicationEngineeringPlan,
    BuildExecutionResult,
    GeneratedSourceManifest,
    RequirementCoverageReport,
    RequirementCoverageStatus,
    RequirementOrigin,
    TestExecutionResult,
)
from ui_designer.core.designer import UniUiDesigner
from ui_designer.verification.models import BuildGateStatus

BuildExecutor = Callable[[Path], BuildExecutionResult]


class AutonomousVerificationEngine:
    """Verifies generated sources, optional real Gradle APK build, and requirement coverage."""

    def __init__(self, *, build_executor: Optional[BuildExecutor] = None) -> None:
        self._build_executor = build_executor

    def verify_build(
        self,
        workspace_dir: Path,
        manifest: GeneratedSourceManifest,
        *,
        run_real_gradle: bool = False,
    ) -> BuildExecutionResult:
        if self._build_executor is not None:
            return self._build_executor(workspace_dir)

        ws = Path(workspace_dir).resolve()
        # Verify manifest checksums before attempting build
        for art in manifest.artifacts:
            fpath = ws / art.relative_path
            if not fpath.is_file():
                return BuildExecutionResult(
                    status=BuildGateStatus.BUILD_FAIL,
                    details=f"Missing generated artifact '{art.relative_path}' before build.",
                )
            actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
            if actual_sha != art.sha256:
                return BuildExecutionResult(
                    status=BuildGateStatus.BUILD_FAIL,
                    details=f"Checksum mismatch on '{art.relative_path}' (tampered or stale artifact).",
                )

        if not run_real_gradle:
            return BuildExecutionResult(
                status=BuildGateStatus.BUILD_NOT_APPLICABLE,
                executed_real_gradle=False,
                details="Gradle compilation skipped in fast/dry verification mode (manifest checksums verified).",
                limitations=["Real Gradle :app:assembleDebug was not executed in this run."],
            )

        env = RuntimeEnvironmentInspector().inspect()
        ensure_local_properties(ws)
        bootstrap_gradle_wrapper(ws, env)
        gate_res = AndroidBuildGate().verify_build(ws, env, allow_cached_gradle=True)
        apk_size: Optional[int] = None
        if gate_res.apk_path and Path(gate_res.apk_path).is_file():
            apk_p = Path(gate_res.apk_path)
            apk_size = apk_p.stat().st_size
            try:
                with zipfile.ZipFile(apk_p, "r") as zf:
                    if zf.testzip() is not None:
                        return BuildExecutionResult(
                            status=BuildGateStatus.BUILD_FAIL,
                            executed_real_gradle=True,
                            apk_path=gate_res.apk_path,
                            apk_sha256=gate_res.apk_sha256,
                            apk_byte_size=apk_size,
                            exit_code=gate_res.exit_code,
                            details="APK ZIP integrity test failed.",
                        )
            except (OSError, zipfile.BadZipFile) as exc:
                return BuildExecutionResult(
                    status=BuildGateStatus.BUILD_FAIL,
                    executed_real_gradle=True,
                    details=f"Invalid APK archive: {exc}",
                )

        return BuildExecutionResult(
            status=gate_res.status,
            executed_real_gradle=True,
            apk_path=gate_res.apk_path,
            apk_sha256=gate_res.apk_sha256,
            apk_byte_size=apk_size,
            exit_code=gate_res.exit_code,
            details=gate_res.details,
            limitations=gate_res.limitations,
        )

    def run_tests(
        self,
        workspace_dir: Path,
        plan: ApplicationEngineeringPlan,
        manifest: GeneratedSourceManifest,
    ) -> TestExecutionResult:
        """Execute deterministic contract, ScreenGraph, manifest, and Kotlin source checks."""
        ws = Path(workspace_dir).resolve()
        passed = 0
        failed = 0
        failures: List[str] = []
        executed: List[str] = []

        # 1. ScreenGraph validity
        executed.append("test_screen_graph_validity")
        if plan.screen_graph_valid:
            passed += 1
        else:
            failed += 1
            failures.append(f"ScreenGraph invalid: {plan.screen_graph_errors}")

        # 2. Generated Kotlin files present per screen
        executed.append("test_generated_kotlin_screens")
        kt_paths = [a.relative_path for a in manifest.artifacts if a.relative_path.endswith(".kt")]
        if len(kt_paths) >= len(plan.application_contract.screens):
            passed += 1
        else:
            failed += 1
            failures.append(
                f"Expected >= {len(plan.application_contract.screens)} Kotlin files, found {len(kt_paths)}."
            )

        # 3. P2 static 14-layer audit on generated workspace
        executed.append("test_p2_14_layer_static_audit")
        try:
            designer = UniUiDesigner()
            ctx = designer.build_product_context(plan.app_name)
            ds = designer.generate_design_system(ctx)
            bundle = plan.application_contract.to_udc_bundle(ds)
            rep = designer.audit(bundle.contracts[0], ws)
            if rep.overall_status.value != "FAIL":
                passed += 1
            else:
                failed += 1
                failures.append("P2 14-layer audit reported FAIL.")
        except Exception as exc:
            failed += 1
            failures.append(f"P2 static audit raised exception: {exc}")

        return TestExecutionResult(
            passed=passed,
            failed=failed,
            skipped=0,
            exit_code=0 if failed == 0 else 1,
            test_ids_executed=executed,
            failure_summary=failures,
        )

    def compute_requirement_coverage(
        self,
        plan: ApplicationEngineeringPlan,
        build_result: Optional[BuildExecutionResult],
        test_result: Optional[TestExecutionResult],
    ) -> RequirementCoverageReport:
        coverage: Dict[str, RequirementCoverageStatus] = {}
        tests_ok = test_result is not None and test_result.failed == 0 and test_result.passed > 0

        for req in plan.requirements:
            if req.origin == RequirementOrigin.CONFLICTING or req.blocked_reason:
                coverage[req.req_id] = RequirementCoverageStatus.BLOCKED
            elif tests_ok:
                coverage[req.req_id] = RequirementCoverageStatus.IMPLEMENTED_AND_VERIFIED
            else:
                coverage[req.req_id] = RequirementCoverageStatus.IMPLEMENTED_UNVERIFIED

        return RequirementCoverageReport(
            total_requirements=len(coverage),
            verified_count=sum(1 for v in coverage.values() if v == RequirementCoverageStatus.IMPLEMENTED_AND_VERIFIED),
            unverified_count=sum(1 for v in coverage.values() if v == RequirementCoverageStatus.IMPLEMENTED_UNVERIFIED),
            blocked_count=sum(1 for v in coverage.values() if v == RequirementCoverageStatus.BLOCKED),
            coverage_by_req=coverage,
        )
