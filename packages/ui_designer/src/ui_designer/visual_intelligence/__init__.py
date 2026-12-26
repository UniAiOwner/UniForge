"""UniUiDesigner P11: Visual Intelligence & Design Refinement Engine."""

from ui_designer.visual_intelligence.accessibility import VisualAccessibilityAnalyzer
from ui_designer.visual_intelligence.design_mapping import VisualDesignMapper
from ui_designer.visual_intelligence.evaluation import VisualQualityEvaluator
from ui_designer.visual_intelligence.ingestion import VisualIngestionEngine, VisualIngestionError
from ui_designer.visual_intelligence.models import (
    BoundingBox,
    DesignTokenMapping,
    RefinementExecutionResult,
    RefinementProposal,
    VerificationScope,
    VisualAnalysisRequest,
    VisualAssetMetadata,
    VisualCertificationRecord,
    VisualComparisonReport,
    VisualComparisonRequest,
    VisualDocument,
    VisualElement,
    VisualElementRole,
    VisualFinding,
    VisualFindingCategory,
    VisualInput,
    VisualQualityReport,
    VisualRegion,
    VisualSourceKind,
)
from ui_designer.visual_intelligence.omniparser_adapter import (
    OmniParserProbe,
    OmniParserScreenMap,
    OmniParserState,
    ParsedUIElement,
    parse_omniparser_detections,
    probe_omniparser,
)
from ui_designer.visual_intelligence.refinement import RefinementEngine
from ui_designer.visual_intelligence.regression import VisualRegressionEngine
from ui_designer.visual_intelligence.structure import VisualStructureExtractor

__all__ = [
    "BoundingBox",
    "DesignTokenMapping",
    "OmniParserProbe",
    "OmniParserScreenMap",
    "OmniParserState",
    "ParsedUIElement",
    "RefinementEngine",
    "RefinementExecutionResult",
    "RefinementProposal",
    "VerificationScope",
    "VisualAccessibilityAnalyzer",
    "VisualAnalysisRequest",
    "VisualAssetMetadata",
    "VisualCertificationRecord",
    "VisualComparisonReport",
    "VisualComparisonRequest",
    "VisualDesignMapper",
    "VisualDocument",
    "VisualElement",
    "VisualElementRole",
    "VisualFinding",
    "VisualFindingCategory",
    "VisualIngestionEngine",
    "VisualIngestionError",
    "VisualInput",
    "VisualQualityEvaluator",
    "VisualQualityReport",
    "VisualRegion",
    "VisualRegressionEngine",
    "VisualSourceKind",
    "VisualStructureExtractor",
    "parse_omniparser_detections",
    "probe_omniparser",
]
