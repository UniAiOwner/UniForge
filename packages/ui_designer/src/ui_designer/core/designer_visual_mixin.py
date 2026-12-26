"""Visual intelligence and autonomous engineering mixin for UniUiDesigner."""

from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional

from ui_designer.verification.models import VisualComparisonResult


class DesignerVisualAndAutonomousMixin:
    """Mixin providing P11 visual intelligence and P12 autonomous engineering methods."""

    def compare_visual(
        self,
        screenshot_path: Path,
        baseline_path: Optional[Path],
        *,
        diff_output_path: Optional[Path] = None,
        warn_threshold: float = 0.005,
        fail_threshold: float = 0.02,
    ) -> VisualComparisonResult:
        """Compare a runtime screenshot against an approved visual baseline."""
        return self.runtime_orchestrator.visual_engine.compare(
            screenshot_path=Path(screenshot_path),
            baseline_path=Path(baseline_path) if baseline_path is not None else None,
            diff_output_path=diff_output_path,
            warn_threshold=warn_threshold,
            fail_threshold=fail_threshold,
        )

    def analyze_visual(self, request: Any) -> tuple[Any, Any]:
        """P11: Analyze a visual artifact into VisualDocument and VisualQualityReport."""
        from ui_designer.visual_intelligence import (
            VisualAccessibilityAnalyzer,
            VisualDesignMapper,
            VisualIngestionEngine,
            VisualQualityEvaluator,
            VisualStructureExtractor,
        )
        from ui_designer.visual_intelligence.models import VisualDocument

        metadata, rgb_array = VisualIngestionEngine().ingest(request.visual_input)
        regions, elements, xml_count, ocr_used, limitations = VisualStructureExtractor().extract(
            visual_input=request.visual_input,
            metadata=metadata,
            rgb_array=rgb_array,
            enable_ocr=request.enable_ocr,
        )
        token_mapping = VisualDesignMapper().map_to_tokens(
            screen_id=request.visual_input.screen_id,
            rgb_array=rgb_array,
            elements=elements,
            expected_token_colors=request.expected_token_colors,
            expected_spacing_grid_px=request.expected_spacing_grid_px,
        )
        doc = VisualDocument(
            document_id=f"vdoc-{metadata.asset_id}",
            screen_id=request.visual_input.screen_id,
            metadata=metadata,
            regions=regions,
            elements=elements,
            token_mapping=token_mapping,
            xml_node_count=xml_count,
            ocr_used=ocr_used,
            limitations=limitations,
        )
        a11y_findings = VisualAccessibilityAnalyzer().analyze(
            doc,
            min_contrast_ratio=request.min_contrast_ratio,
            min_touch_dp=request.expected_min_touch_dp,
        )
        report = VisualQualityEvaluator().evaluate_single(doc, a11y_findings)
        return doc, report

    def evaluate_visual_suite(self, requests: List[Any]) -> tuple[List[Any], Any]:
        """P11: Analyze and cross-evaluate a multi-screen visual suite."""
        from ui_designer.visual_intelligence import VisualQualityEvaluator

        pairs = [self.analyze_visual(req) for req in requests]
        suite_report = VisualQualityEvaluator().evaluate_suite(pairs)
        return pairs, suite_report

    def propose_visual_refinements(self, report: Any) -> List[Any]:
        """P11: Generate bounded, reversible refinement proposals from visual findings."""
        from ui_designer.visual_intelligence import RefinementEngine

        return RefinementEngine().generate_proposals(report.findings)

    def compare_visual_intelligence(self, request: Any) -> Any:
        """P11: Viewport-aware, masked, structural visual regression comparison."""
        from ui_designer.visual_intelligence import VisualRegressionEngine

        return VisualRegressionEngine().compare(request)

    def plan_application_from_brief(self, brief: Any) -> Any:
        """P12: Parse an ApplicationBrief and produce an executable ApplicationEngineeringPlan."""
        from ui_designer.autonomous import (
            ApplicationPlanningEngine,
            RequirementsIntelligenceEngine,
        )

        reqs, errors = RequirementsIntelligenceEngine().analyze(brief)
        plan = ApplicationPlanningEngine().build_plan(brief, reqs)
        if errors:
            plan = plan.model_copy(update={"blocked_reasons": list(plan.blocked_reasons) + errors})
        return plan

    def run_autonomous_engineering(
        self,
        brief: Any,
        workspace_dir: Path,
        *,
        autonomy_level: Any = None,
        run_real_gradle: bool = False,
    ) -> Any:
        """P12: Execute end-to-end governed autonomous application engineering."""
        from ui_designer.autonomous import (
            AutonomousEngineeringOrchestrator,
            AutonomyLevel,
        )

        level = autonomy_level or AutonomyLevel.LEVEL_4_CERTIFY
        return AutonomousEngineeringOrchestrator().execute(
            brief,
            Path(workspace_dir),
            autonomy_level=level,
            run_real_gradle=run_real_gradle,
        )

    def resume_autonomous_engineering(
        self,
        workspace_dir: Path,
        *,
        run_real_gradle: bool = False,
    ) -> Any:
        """P12: Resume an interrupted autonomous engineering run from checkpoint."""
        from ui_designer.autonomous import AutonomousEngineeringOrchestrator

        return AutonomousEngineeringOrchestrator().resume_run(
            Path(workspace_dir),
            run_real_gradle=run_real_gradle,
        )

    def recommend_design_directions(
        self,
        *,
        domain: str,
        purpose: str = "",
        density_preference: str = "balanced",
        accessibility_priority: bool = False,
        top_k: int = 5,
    ) -> List[Any]:
        """Recommend multiple distinct, provenance-backed design directions for a product."""
        from ui_designer.design_intelligence import DesignDecisionEngine

        return DesignDecisionEngine().recommend_directions(
            domain=domain,
            purpose=purpose,
            density_preference=density_preference,
            accessibility_priority=accessibility_priority,
            top_k=top_k,
        )

    def get_design_direction_profile(self, profile: Any) -> Any:
        """Build a complete DesignSystemProfile for a named DesignDirectionProfile."""
        from ui_designer.design_intelligence import DesignDecisionEngine

        return DesignDecisionEngine().build_profile(profile)


__all__ = ["DesignerVisualAndAutonomousMixin"]
