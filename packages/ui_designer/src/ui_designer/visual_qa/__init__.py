"""Visual QA baseline, pixel-diff regression & reference-free APCA inspection (`P5` / `R4`)."""

from ui_designer.visual_qa.baseline import VisualBaselineManager
from ui_designer.visual_qa.comparison import VisualComparisonEngine
from ui_designer.visual_qa.reference_free_inspector import (
    MaskedRegionAPCAResult,
    QAProofError,
    ReferenceFreeQAReport,
    SemanticBox,
    apca_contrast,
    build_baseline_key,
    check_law_acc_001_kotlin,
    inspect_layout_bounds,
    sample_rendered_region_apca,
    verify_ui_qa_proof,
    write_ui_qa_proof,
)
from ui_designer.visual_qa.runner_adapters import (
    RunnerState,
    VisualQARunnerProbe,
    VisualQARunResult,
    generate_composable_preview_scanner_test,
    generate_playwright_axe_spec,
    generate_roborazzi_compose_test,
    probe_playwright_axe_runner,
    probe_roborazzi_runner,
    run_roborazzi_verify,
)

__all__ = [
    "MaskedRegionAPCAResult",
    "QAProofError",
    "ReferenceFreeQAReport",
    "RunnerState",
    "SemanticBox",
    "VisualBaselineManager",
    "VisualComparisonEngine",
    "VisualQARunResult",
    "VisualQARunnerProbe",
    "apca_contrast",
    "build_baseline_key",
    "check_law_acc_001_kotlin",
    "generate_composable_preview_scanner_test",
    "generate_playwright_axe_spec",
    "generate_roborazzi_compose_test",
    "inspect_layout_bounds",
    "probe_playwright_axe_runner",
    "probe_roborazzi_runner",
    "run_roborazzi_verify",
    "sample_rendered_region_apca",
    "verify_ui_qa_proof",
    "write_ui_qa_proof",
]
