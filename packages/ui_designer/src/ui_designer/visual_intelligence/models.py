"""Typed Pydantic v2 Contracts for UniUiDesigner P11 Visual Intelligence (`UD-P11-01`)."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr

from ui_designer.core.intelligence_models import MeasurementMethod
from ui_designer.core.models import AuditSeverity
from ui_designer.verification.models import VisualComparisonStatus


class VisualSourceKind(str, Enum):
    """Supported visual artifact origin types."""

    SCREENSHOT = "SCREENSHOT"
    MOCKUP = "MOCKUP"
    RENDERED_PREVIEW = "RENDERED_PREVIEW"
    SVG_DIAGRAM = "SVG_DIAGRAM"


class VisualElementRole(str, Enum):
    """Deterministic structural role classifications for detected UI regions."""

    TOP_BAR = "TOP_BAR"
    NAVIGATION = "NAVIGATION"
    CARD = "CARD"
    LIST_ITEM = "LIST_ITEM"
    BUTTON = "BUTTON"
    INPUT = "INPUT"
    ICON = "ICON"
    TEXT_BLOCK = "TEXT_BLOCK"
    SURFACE = "SURFACE"
    MEDIA = "MEDIA"
    UNKNOWN = "UNKNOWN"


class VisualFindingCategory(str, Enum):
    """Categories of visual QA and design alignment findings."""

    CONTRAST = "CONTRAST"
    TOUCH_TARGET = "TOUCH_TARGET"
    ALIGNMENT = "ALIGNMENT"
    CLIPPING = "CLIPPING"
    CROWDING = "CROWDING"
    HIERARCHY = "HIERARCHY"
    CONSISTENCY = "CONSISTENCY"
    TOKEN_DRIFT = "TOKEN_DRIFT"
    REGRESSION = "REGRESSION"


class VerificationScope(str, Enum):
    """Honest classification of how a visual claim was verified."""

    STATIC_ANALYSIS = "STATIC_ANALYSIS"
    VISUAL_PIXEL_HEURISTIC = "VISUAL_PIXEL_HEURISTIC"
    UI_HIERARCHY_XML = "UI_HIERARCHY_XML"
    UNIT_TEST = "UNIT_TEST"
    INTEGRATION_TEST = "INTEGRATION_TEST"
    PHYSICAL_DEVICE_RUNTIME = "PHYSICAL_DEVICE_RUNTIME"
    UNVERIFIED = "UNVERIFIED"


class BoundingBox(BaseModel):
    """Pixel-space bounding rectangle `(x1, y1, x2, y2)`."""

    model_config = ConfigDict(extra="forbid")

    x1: StrictInt = Field(ge=0)
    y1: StrictInt = Field(ge=0)
    x2: StrictInt = Field(ge=0)
    y2: StrictInt = Field(ge=0)

    @property
    def width(self) -> int:
        return max(0, self.x2 - self.x1)

    @property
    def height(self) -> int:
        return max(0, self.y2 - self.y1)

    @property
    def area(self) -> int:
        return self.width * self.height


class VisualInput(BaseModel):
    """Validated input descriptor for a visual asset."""

    model_config = ConfigDict(extra="forbid")

    screen_id: StrictStr = Field(min_length=1, max_length=64)
    image_path: StrictStr = Field(min_length=1)
    source_kind: VisualSourceKind = VisualSourceKind.RENDERED_PREVIEW
    theme_mode: Literal["light", "dark", "unknown"] = "light"
    device_class: Literal["compact", "medium", "expanded", "unknown"] = "compact"
    density_dpi: StrictInt = Field(default=420, ge=72, le=960)
    ui_hierarchy_xml_path: Optional[StrictStr] = None
    flag_secure_active: StrictBool = False


class VisualAssetMetadata(BaseModel):
    """Provenance and physical image attributes verified at ingestion."""

    model_config = ConfigDict(extra="forbid")

    asset_id: StrictStr
    source_path: StrictStr
    source_kind: VisualSourceKind
    format_name: StrictStr
    sha256: StrictStr
    byte_size: StrictInt = Field(ge=1)
    width: StrictInt = Field(ge=1)
    height: StrictInt = Field(ge=1)
    aspect_ratio: StrictFloat = Field(gt=0.0)
    density_dpi: StrictInt = Field(default=420, ge=72, le=960)
    has_alpha: StrictBool = False
    flag_secure_active: StrictBool = False
    ingested_at: StrictStr


class VisualAnalysisRequest(BaseModel):
    """Request contract for analyzing one visual artifact."""

    model_config = ConfigDict(extra="forbid")

    visual_input: VisualInput
    enable_ocr: StrictBool = False
    expected_token_colors: Dict[str, str] = Field(default_factory=dict)
    expected_spacing_grid_px: StrictInt = Field(default=8, ge=1, le=64)
    expected_min_touch_dp: StrictFloat = Field(default=48.0, ge=24.0, le=96.0)
    min_contrast_ratio: StrictFloat = Field(default=4.5, ge=1.0, le=21.0)


class RecognitionEvidence(BaseModel):
    """Auditable signal explaining why a region/element received its classification."""

    model_config = ConfigDict(extra="forbid")

    signal_name: StrictStr
    measurement_method: MeasurementMethod
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    details: StrictStr


class VisualElement(BaseModel):
    """Detected atomic UI element inside a region."""

    model_config = ConfigDict(extra="forbid")

    element_id: StrictStr
    role: VisualElementRole
    bounds: BoundingBox
    parent_region_id: Optional[StrictStr] = None
    dominant_fg_hex: StrictStr
    dominant_bg_hex: StrictStr
    contrast_ratio: StrictFloat = Field(ge=1.0, le=21.0)
    ocr_text: Optional[StrictStr] = None
    xml_resource_id: Optional[StrictStr] = None
    xml_class_name: Optional[StrictStr] = None
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    evidence: List[RecognitionEvidence] = Field(default_factory=list)


class VisualRegion(BaseModel):
    """Structural UI zone (e.g. top bar, card, bottom nav, content surface)."""

    model_config = ConfigDict(extra="forbid")

    region_id: StrictStr
    role: VisualElementRole
    bounds: BoundingBox
    dominant_bg_hex: StrictStr
    child_element_ids: List[StrictStr] = Field(default_factory=list)
    density_ratio: StrictFloat = Field(ge=0.0, le=1.0)
    confidence: StrictFloat = Field(ge=0.0, le=1.0)


class DesignTokenMapping(BaseModel):
    """Mapping between extracted visual properties and TokenEngine DTCG tokens."""

    model_config = ConfigDict(extra="forbid")

    screen_id: StrictStr
    extracted_palette_hex: List[StrictStr] = Field(default_factory=list)
    matched_tokens: Dict[str, str] = Field(default_factory=dict)
    unmatched_colors: List[StrictStr] = Field(default_factory=list)
    estimated_base_spacing_px: Optional[StrictInt] = None
    estimated_corner_radius_px: Optional[StrictInt] = None
    estimated_heading_to_body_ratio: Optional[StrictFloat] = None
    token_alignment_score: StrictFloat = Field(ge=0.0, le=1.0)
    measurement_method: MeasurementMethod
    notes: List[StrictStr] = Field(default_factory=list)


class VisualFinding(BaseModel):
    """Actionable finding discovered by P11 visual evaluation or accessibility checks."""

    model_config = ConfigDict(extra="forbid")

    finding_id: StrictStr
    screen_id: StrictStr
    category: VisualFindingCategory
    severity: AuditSeverity
    title: StrictStr
    description: StrictStr
    bounds: Optional[BoundingBox] = None
    measured_value: Optional[StrictStr] = None
    expected_value: Optional[StrictStr] = None
    verification_scope: VerificationScope = VerificationScope.VISUAL_PIXEL_HEURISTIC
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    limitations: List[StrictStr] = Field(default_factory=list)
    remediation_hint: StrictStr


class VisualDocument(BaseModel):
    """Complete structured representation extracted from a single visual input."""

    model_config = ConfigDict(extra="forbid")

    document_id: StrictStr
    screen_id: StrictStr
    metadata: VisualAssetMetadata
    regions: List[VisualRegion] = Field(default_factory=list)
    elements: List[VisualElement] = Field(default_factory=list)
    token_mapping: Optional[DesignTokenMapping] = None
    xml_node_count: StrictInt = Field(default=0, ge=0)
    ocr_used: StrictBool = False
    limitations: List[StrictStr] = Field(default_factory=list)


class VisualQualityReport(BaseModel):
    """Single-screen or multi-screen visual quality and accessibility report."""

    model_config = ConfigDict(extra="forbid")

    report_id: StrictStr
    screen_ids: List[StrictStr] = Field(default_factory=list)
    overall_score: StrictFloat = Field(ge=0.0, le=100.0)
    hierarchy_score: StrictFloat = Field(ge=0.0, le=100.0)
    alignment_score: StrictFloat = Field(ge=0.0, le=100.0)
    accessibility_score: StrictFloat = Field(ge=0.0, le=100.0)
    consistency_score: StrictFloat = Field(ge=0.0, le=100.0)
    findings: List[VisualFinding] = Field(default_factory=list)
    verification_scopes: List[VerificationScope] = Field(default_factory=list)
    limitations: List[StrictStr] = Field(default_factory=list)


class RefinementProposal(BaseModel):
    """Bounded, reversible architecture/token refinement derived from visual findings."""

    model_config = ConfigDict(extra="forbid")

    proposal_id: StrictStr
    screen_id: StrictStr
    finding_id: StrictStr
    target_layer: Literal["design_tokens", "screen_spec", "adaptive_layout"]
    target_key: StrictStr
    current_value: StrictStr
    proposed_value: StrictStr
    rationale: StrictStr
    risk_level: Literal["LOW", "MEDIUM", "HIGH"] = "LOW"
    requires_explicit_approval: StrictBool = True
    approved_by: Optional[StrictStr] = None


class RefinementExecutionResult(BaseModel):
    """Result of dry-run, apply, or rollback of a refinement proposal."""

    model_config = ConfigDict(extra="forbid")

    proposal_id: StrictStr
    action: Literal["dry_run", "apply", "rollback", "rejected"]
    applied: StrictBool
    snapshot_id: Optional[StrictStr] = None
    details: StrictStr
    updated_values: Dict[str, str] = Field(default_factory=dict)


class VisualComparisonRequest(BaseModel):
    """Request for viewport-aware, masked visual regression comparison."""

    model_config = ConfigDict(extra="forbid")

    screen_id: StrictStr
    baseline_path: StrictStr
    candidate_path: StrictStr
    expected_viewport: Optional[Tuple[StrictInt, StrictInt]] = None
    ignored_regions: List[Tuple[StrictInt, StrictInt, StrictInt, StrictInt]] = Field(default_factory=list)
    warn_threshold: StrictFloat = Field(default=0.005, ge=0.0, le=1.0)
    fail_threshold: StrictFloat = Field(default=0.02, ge=0.0, le=1.0)
    diff_output_path: Optional[StrictStr] = None


class VisualComparisonReport(BaseModel):
    """Extended pixel + structural + geometry comparison outcome."""

    model_config = ConfigDict(extra="forbid")

    comparison_id: StrictStr
    screen_id: StrictStr
    status: VisualComparisonStatus
    viewport_matched: StrictBool
    pixel_diff_ratio: StrictFloat = Field(ge=0.0, le=1.0)
    structural_region_delta: StrictInt
    element_count_delta: StrictInt
    geometry_drift_score: StrictFloat = Field(ge=0.0, le=1.0)
    baseline_sha256: Optional[StrictStr] = None
    candidate_sha256: Optional[StrictStr] = None
    diff_image_path: Optional[StrictStr] = None
    details: StrictStr


class VisualCertificationRecord(BaseModel):
    """Honest P11 certification summary distinguishing verified vs unverified scopes."""

    model_config = ConfigDict(extra="forbid")

    campaign_id: StrictStr = "UD-P11-01"
    verdict: Literal["P11_PASS", "P11_CONDITIONAL_PASS", "P11_FAIL"]
    screens_analyzed: StrictInt = Field(ge=0)
    average_quality_score: StrictFloat = Field(ge=0.0, le=100.0)
    critical_findings: StrictInt = Field(ge=0)
    high_findings: StrictInt = Field(ge=0)
    verified_scopes: List[VerificationScope] = Field(default_factory=list)
    unverified_items: List[StrictStr] = Field(default_factory=list)
    limitations: List[StrictStr] = Field(default_factory=list)
