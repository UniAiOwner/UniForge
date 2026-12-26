"""Visual QA baseline & pixel-diff regression package (`P5`)."""

from ui_designer.visual_qa.baseline import VisualBaselineManager
from ui_designer.visual_qa.comparison import VisualComparisonEngine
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
    "RunnerState",
    "VisualBaselineManager",
    "VisualComparisonEngine",
    "VisualQARunResult",
    "VisualQARunnerProbe",
    "generate_composable_preview_scanner_test",
    "generate_playwright_axe_spec",
    "generate_roborazzi_compose_test",
    "probe_playwright_axe_runner",
    "probe_roborazzi_runner",
    "run_roborazzi_verify",
]
