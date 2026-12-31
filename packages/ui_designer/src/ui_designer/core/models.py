"""Foundational Pydantic models and canonical enums for UniUiDesigner P1."""

from __future__ import annotations

import math
from enum import Enum
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr, field_validator


class LayerId(str, Enum):
    """Canonical 14-layer Android/UI engineering identifiers."""

    L01 = "L01"
    L02 = "L02"
    L03 = "L03"
    L04 = "L04"
    L05 = "L05"
    L06 = "L06"
    L07 = "L07"
    L08 = "L08"
    L09 = "L09"
    L10 = "L10"
    L11 = "L11"
    L12 = "L12"
    L13 = "L13"
    L14 = "L14"


class LayerStatus(str, Enum):
    """Canonical audit status vocabulary (NOT_APPLICABLE is the single canonical spelling)."""

    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNVERIFIED = "UNVERIFIED"


class CapabilityStatus(str, Enum):
    """Honest capability maturity states."""

    IMPLEMENTED = "IMPLEMENTED"
    PARTIAL = "PARTIAL"
    PLANNED = "PLANNED"
    UNAVAILABLE = "UNAVAILABLE"


class TargetPlatform(str, Enum):
    """Supported target platforms in UDC v1.0."""

    ANDROID = "android"
    WEB = "web"
    DESKTOP = "desktop"
    CLI = "cli"


class ApprovalStatus(str, Enum):
    """Governance approval states for UDC."""

    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    SUPERSEDED = "SUPERSEDED"


class RequirementLevel(str, Enum):
    """Verification or accessibility requirement levels."""

    REQUIRED = "required"
    OPTIONAL = "optional"
    DISABLED = "disabled"


def _check_finite_number(value: float, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a finite number")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"{field_name} must be finite (NaN/Inf rejected)")
    return fval


class ProductContext(BaseModel):
    """Product domain and ergonomic context inside UDC."""

    model_config = ConfigDict(extra="forbid")

    project_name: StrictStr = Field(min_length=1, max_length=120)
    domain: StrictStr = Field(default="GENERAL", min_length=1, max_length=64)
    archetype: StrictStr = Field(default="LINEAR_MINIMAL_WORKSPACE", min_length=1, max_length=64)
    offline_first: StrictBool = False
    positive_design_dna: List[StrictStr] = Field(default_factory=list)
    forbidden_design_dna: List[StrictStr] = Field(default_factory=list)
    feedback_channel: Literal["snackbar", "toast", "either"] = "snackbar"

    @field_validator("domain", mode="after")
    @classmethod
    def _validate_domain(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError("domain must be a non-empty identifier without whitespace")
        return cleaned


class TargetConfiguration(BaseModel):
    """Target platform, stack, and form-factor configuration."""

    model_config = ConfigDict(extra="forbid")

    platform: TargetPlatform = TargetPlatform.ANDROID
    stack: StrictStr = Field(default="kotlin_compose", min_length=1, max_length=64)
    form_factors: List[StrictStr] = Field(default_factory=lambda: ["compact", "medium", "expanded"])

    @field_validator("form_factors", mode="after")
    @classmethod
    def _validate_form_factors(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("form_factors must not be empty")
        allowed = {"compact", "medium", "expanded"}
        for item in v:
            if item not in allowed:
                raise ValueError(f"Unsupported form_factor '{item}'; expected one of {sorted(allowed)}")
        return v


class DesignTokenConfiguration(BaseModel):
    """Design-token configuration inside UDC."""

    model_config = ConfigDict(extra="forbid")

    dtcg_version: StrictStr = Field(default="2025.10", min_length=1, max_length=32)
    themes: List[StrictStr] = Field(default_factory=lambda: ["light", "dark"])
    dynamic_color_fallback: StrictStr = Field(default="brand_preserving", min_length=1, max_length=64)
    typography_scale: StrictStr = Field(default="material3_adaptive", min_length=1, max_length=64)
    tabular_numerals_required: StrictBool = False

    @field_validator("themes", mode="after")
    @classmethod
    def _validate_themes(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("themes must contain at least one theme")
        return v


class ArchitectureConfiguration(BaseModel):
    """Canonical 14-layer accounting inside UDC."""

    model_config = ConfigDict(extra="forbid")

    applicable_layers: List[LayerId] = Field(default_factory=list)
    excluded_layers: Dict[LayerId, StrictStr] = Field(default_factory=dict)


class NavigationConfiguration(BaseModel):
    """Screen navigation metadata inside UDC."""

    model_config = ConfigDict(extra="forbid")

    route: StrictStr = Field(min_length=1, max_length=128)
    container: StrictStr = Field(default="adaptive_rail_or_bottom_bar", min_length=1, max_length=64)
    deep_links: List[StrictStr] = Field(default_factory=list)
    predictive_back: StrictBool = True


class ComponentContract(BaseModel):
    """Reusable component contract declaration inside UDC."""

    model_config = ConfigDict(extra="forbid")

    id: StrictStr = Field(min_length=1, max_length=64)
    type: StrictStr = Field(min_length=1, max_length=32)
    min_touch_target_dp: StrictInt = Field(default=48, ge=48, le=256)
    states: List[StrictStr] = Field(default_factory=lambda: ["default"])


class AccessibilityConfiguration(BaseModel):
    """Accessibility invariants declared on a UDC screen."""

    model_config = ConfigDict(extra="forbid")

    touch_target_min_dp: StrictInt = Field(default=48, ge=48, le=256)
    min_contrast_ratio: StrictFloat | StrictInt = 4.5
    talkback_semantics: RequirementLevel = RequirementLevel.REQUIRED
    rtl_required: StrictBool = True
    font_scale_max: StrictFloat | StrictInt = 2.0

    @field_validator("min_contrast_ratio", mode="after")
    @classmethod
    def _validate_contrast(cls, v: float | int) -> float:
        fval = _check_finite_number(v, "min_contrast_ratio")
        if fval < 3.0 or fval > 21.0:
            raise ValueError("min_contrast_ratio must be between 3.0 and 21.0")
        return fval

    @field_validator("font_scale_max", mode="after")
    @classmethod
    def _validate_font_scale(cls, v: float | int) -> float:
        fval = _check_finite_number(v, "font_scale_max")
        if fval < 1.0 or fval > 4.0:
            raise ValueError("font_scale_max must be between 1.0 and 4.0")
        return fval


class SecurityPrivacyConfiguration(BaseModel):
    """Security and privacy UX policy inside UDC."""

    model_config = ConfigDict(extra="forbid")

    sensitive_screen: StrictBool = False
    flag_secure: StrictBool = False
    destructive_confirm_required: StrictBool = True


class VerificationConfiguration(BaseModel):
    """Verification gate requirements declared in UDC."""

    model_config = ConfigDict(extra="forbid")

    static_14_layer: RequirementLevel = RequirementLevel.REQUIRED
    visual_regression: RequirementLevel = RequirementLevel.REQUIRED
    runtime_ui_test: RequirementLevel = RequirementLevel.REQUIRED
    unireview_gate: StrictBool = True


class ContractGovernance(BaseModel):
    """Ownership and governance metadata inside UDC."""

    model_config = ConfigDict(extra="forbid")

    owner_pillar: StrictStr = Field(default="UniUiDesigner", min_length=1, max_length=64)
    approval_status: ApprovalStatus = ApprovalStatus.DRAFT
    approved_by: Optional[StrictStr] = None


class ContractVersionEntry(BaseModel):
    """Single historical entry in UDC provenance."""

    model_config = ConfigDict(extra="forbid")

    version: StrictStr = Field(min_length=1, max_length=32)
    note: StrictStr = Field(min_length=1, max_length=256)


class ContractProvenance(BaseModel):
    """Provenance metadata inside UDC."""

    model_config = ConfigDict(extra="forbid")

    generated_by: StrictStr = Field(default="ui_designer", min_length=1, max_length=64)
    source_patterns: List[StrictStr] = Field(default_factory=list)
    created_at: Optional[StrictStr] = None
    version_history: List[ContractVersionEntry] = Field(default_factory=list)


class ContractValidationResult(BaseModel):
    """Structured result returned by UDC validation."""

    model_config = ConfigDict(extra="forbid")

    valid: bool
    contract_id: Optional[str] = None
    contract_version: Optional[str] = None
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class CapabilityEntry(BaseModel):
    """Honest status descriptor for a UniUiDesigner capability."""

    model_config = ConfigDict(extra="forbid")

    name: str
    phase: str
    status: CapabilityStatus
    detail: str


class DesignerStatus(BaseModel):
    """Health and readiness report for UniUiDesigner."""

    model_config = ConfigDict(extra="forbid")

    pillar: str = "UniUiDesigner"
    pillar_number: int = 10
    phase: str = "P1"
    status: str = "READY"
    supported_contract_versions: List[str] = Field(default_factory=list)
    supported_platforms: List[str] = Field(default_factory=list)
    supported_archetypes: List[str] = Field(default_factory=list)
    yaml_available: bool = False
    capabilities: List[CapabilityEntry] = Field(default_factory=list)


class AuditSeverity(str, Enum):
    """Finding severity levels for 14-layer audits."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class EvidenceType(str, Enum):
    """Provenance type of an audit finding or check."""

    STATIC_AST = "STATIC_AST"
    STATIC_PATTERN = "STATIC_PATTERN"
    MANIFEST_XML = "MANIFEST_XML"
    TOKEN_SCHEMA = "TOKEN_SCHEMA"
    COLOR_MATH = "COLOR_MATH"
    CONTRACT_RULE = "CONTRACT_RULE"
    RUNTIME_ABSENT = "RUNTIME_ABSENT"


class LayerDefinition(BaseModel):
    """Canonical specification for one of the 14 UI engineering layers (L01-L14)."""

    model_config = ConfigDict(extra="forbid")

    layer_id: LayerId
    name: str
    description: str
    engineering_scope: tuple[str, ...]
    platforms: tuple[str, ...]
    required_capabilities: tuple[str, ...]
    static_checks: tuple[str, ...]
    runtime_checks: tuple[str, ...]
    acceptance_criteria: tuple[str, ...]
    rule_ids: tuple[str, ...]


class LayerFinding(BaseModel):
    """Evidence-backed finding produced by a 14-layer check."""

    model_config = ConfigDict(extra="forbid")

    finding_id: str
    rule_id: str
    check_id: str
    layer_id: LayerId
    status: LayerStatus
    static_status: LayerStatus
    runtime_status: LayerStatus = LayerStatus.UNVERIFIED
    tool: str
    file_path: str
    line: Optional[int] = None
    severity: AuditSeverity
    evidence: str
    evidence_type: EvidenceType
    confidence: float = Field(ge=0.0, le=1.0)
    source_hash: Optional[str] = None
    remediation: str
    limitations: List[str] = Field(default_factory=list)


class LayerAuditResult(BaseModel):
    """Aggregated outcome for a single canonical layer."""

    model_config = ConfigDict(extra="forbid")

    layer_id: LayerId
    layer_name: str
    applicable: bool
    exclusion_reason: Optional[str] = None
    status: LayerStatus
    static_status: LayerStatus
    runtime_status: LayerStatus
    findings: List[LayerFinding] = Field(default_factory=list)
    checks_executed: int = 0
    unsupported_checks: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


class SourceDiscoveryStats(BaseModel):
    """Traceable summary of files discovered during static audit."""

    model_config = ConfigDict(extra="forbid")

    discovered_files: int = 0
    supported_files: List[str] = Field(default_factory=list)
    excluded_files: int = 0
    unsupported_files: List[str] = Field(default_factory=list)
    unreadable_files: List[str] = Field(default_factory=list)
    source_tree_hash: str = ""


class AuditSummary(BaseModel):
    """Deterministic counts across all 14 canonical layers."""

    model_config = ConfigDict(extra="forbid")

    total_layers: int = 14
    applicable_layers: int = 0
    not_applicable_layers: int = 0
    pass_layers: int = 0
    warn_layers: int = 0
    fail_layers: int = 0
    unverified_layers: int = 0
    total_findings: int = 0
    findings_by_severity: Dict[str, int] = Field(default_factory=dict)
    static_checks_executed: int = 0
    runtime_checks_verified: int = 0
    runtime_checks_unverified: int = 0


class PsychologyRubricScore(BaseModel):
    """Deterministic psychology and UX hygiene rubric score computed from static checks."""

    model_config = ConfigDict(extra="forbid")

    score: int = Field(ge=0, le=100)
    max_score: int = Field(default=100, ge=1)
    checks_passed: int = Field(ge=0)
    checks_total: int = Field(ge=0)
    breakdown: Dict[str, int] = Field(default_factory=dict)
    deductions: List[str] = Field(default_factory=list)


class AuditReport(BaseModel):
    """Complete deterministic 14-layer static audit report."""

    model_config = ConfigDict(extra="forbid")

    audit_id: str
    contract_id: str
    contract_version: str
    target_path: str
    timestamp: str
    engine_version: str = "2.0.0-p2"
    overall_status: LayerStatus
    static_overall_status: LayerStatus
    runtime_overall_status: LayerStatus = LayerStatus.UNVERIFIED
    discovery: SourceDiscoveryStats
    layers: List[LayerAuditResult]
    summary: AuditSummary
    psychology_score: Optional[PsychologyRubricScore] = None
    unsupported_checks: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
