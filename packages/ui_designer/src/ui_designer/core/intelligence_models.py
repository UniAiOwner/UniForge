"""Shared typed contracts for Plane A — Design Intelligence (`P3`)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr

from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import ApprovalStatus, LayerId, TargetPlatform


class EngineStatus(str, Enum):
    """Execution status for Plane-A intelligence engines."""

    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    REQUIRES_INPUT = "REQUIRES_INPUT"
    UNAVAILABLE = "UNAVAILABLE"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


class TrustTier(str, Enum):
    """Explicit trust model for design research & patterns."""

    T0_UNTRUSTED = "T0_UNTRUSTED"
    T1_QUARANTINED = "T1_QUARANTINED"
    T2_CURATED = "T2_CURATED"
    T3_VERIFIED = "T3_VERIFIED"


class SyncState(str, Enum):
    """Lifecycle states for provenance-gated UniMemory synchronization."""

    LOCAL_ONLY = "LOCAL_ONLY"
    STAGED = "STAGED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    SYNCED = "SYNCED"
    REJECTED = "REJECTED"
    SYNC_FAILED = "SYNC_FAILED"


class MeasurementMethod(str, Enum):
    """Provenance of a visual-reference property."""

    DIRECTLY_MEASURED = "DIRECTLY_MEASURED"
    STRUCTURALLY_INFERRED = "STRUCTURALLY_INFERRED"
    OCR_DERIVED = "OCR_DERIVED"
    MODEL_SUGGESTED = "MODEL_SUGGESTED"
    UNAVAILABLE = "UNAVAILABLE"


class ProposalType(str, Enum):
    """Controlled evolution proposal categories."""

    PATTERN_UPDATE = "PATTERN_UPDATE"
    PATTERN_DEPRECATION = "PATTERN_DEPRECATION"
    TOKEN_REFINEMENT = "TOKEN_REFINEMENT"
    COMPONENT_GUIDANCE = "COMPONENT_GUIDANCE"
    ACCESSIBILITY_IMPROVEMENT = "ACCESSIBILITY_IMPROVEMENT"
    ARCHITECTURE_DECISION = "ARCHITECTURE_DECISION"


class EngineMetadata(BaseModel):
    """Reproducibility and limitation envelope attached to engine outputs."""

    model_config = ConfigDict(extra="forbid")

    engine_id: str
    engine_version: str = "1.0.0"
    operation_id: str
    status: EngineStatus
    input_hash: str
    assumptions: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


class ProductPersona(BaseModel):
    """Target user persona derived from product requirements."""

    model_config = ConfigDict(extra="forbid")

    persona_id: StrictStr
    role: StrictStr
    primary_goals: List[StrictStr] = Field(default_factory=list)


class UserWorkflow(BaseModel):
    """Key user workflow identified by E01."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: StrictStr
    name: StrictStr
    priority: StrictStr = "primary"  # primary | secondary | critical
    offline_capable: StrictBool = False


class DeviceConstraint(BaseModel):
    """Hardware or connectivity constraint."""

    model_config = ConfigDict(extra="forbid")

    constraint_id: StrictStr
    detail: StrictStr


class RichProductContext(BaseModel):
    """Full typed ProductContext produced by E01."""

    model_config = ConfigDict(extra="forbid")

    project_name: StrictStr = Field(min_length=1, max_length=120)
    domain: StrictStr
    category: StrictStr
    archetype: StrictStr
    offline_first: StrictBool = False
    platforms: List[TargetPlatform] = Field(default_factory=lambda: [TargetPlatform.ANDROID])
    form_factors: List[StrictStr] = Field(default_factory=lambda: ["compact", "medium", "expanded"])
    personas: List[ProductPersona] = Field(default_factory=list)
    workflows: List[UserWorkflow] = Field(default_factory=list)
    hardware_dependencies: List[StrictStr] = Field(default_factory=list)
    security_constraints: List[StrictStr] = Field(default_factory=list)
    applicable_layers: List[LayerId] = Field(default_factory=list)
    excluded_layers: Dict[LayerId, StrictStr] = Field(default_factory=dict)
    assumptions: List[StrictStr] = Field(default_factory=list)
    missing_information: List[StrictStr] = Field(default_factory=list)
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    metadata: EngineMetadata


class ResearchSource(BaseModel):
    """Explicitly supplied or curated research source descriptor."""

    model_config = ConfigDict(extra="forbid")

    source_id: StrictStr
    source_type: StrictStr  # curated_doc | local_doc | offline_seed | visual_meta | requirement
    title: StrictStr
    url_or_path: StrictStr
    license: StrictStr = "UNKNOWN"
    requested_trust: TrustTier = TrustTier.T1_QUARANTINED


class SourceProvenance(BaseModel):
    """Immutable provenance envelope for ingested research."""

    model_config = ConfigDict(extra="forbid")

    source_id: StrictStr
    source_type: StrictStr
    source_hash: StrictStr
    retrieved_at: StrictStr
    extraction_method: StrictStr
    license: StrictStr = "UNKNOWN"
    reviewed_by: Optional[StrictStr] = None


class RetrievedDocument(BaseModel):
    """Sanitized document returned by a ResearchSourceProvider."""

    model_config = ConfigDict(extra="forbid")

    source: ResearchSource
    content_text: StrictStr
    content_hash: StrictStr
    rejected_reasons: List[StrictStr] = Field(default_factory=list)


class DesignPatternCard(BaseModel):
    """Versioned, provenance-backed design pattern card."""

    model_config = ConfigDict(extra="forbid")

    pattern_id: StrictStr
    pattern_version: StrictStr = "1.0.0"
    title: StrictStr
    category: StrictStr
    description: StrictStr
    design_principle: StrictStr
    applicable_domains: List[StrictStr] = Field(default_factory=list)
    applicable_layers: List[LayerId] = Field(default_factory=list)
    source_provenance: SourceProvenance
    source_url: StrictStr
    license: StrictStr = "UNKNOWN"
    trust_tier: TrustTier
    evidence: List[StrictStr] = Field(default_factory=list)
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    created_at: StrictStr
    updated_at: StrictStr
    deduplication_key: StrictStr
    token_recommendations: Dict[str, str] = Field(default_factory=dict)
    known_limitations: List[StrictStr] = Field(default_factory=list)


class VisualRegion(BaseModel):
    """Measured or structurally inferred visual layout region."""

    model_config = ConfigDict(extra="forbid")

    region_id: StrictStr
    bounds_norm: tuple[float, float, float, float]
    candidate_role: StrictStr
    method: MeasurementMethod


class VisualTokenCandidate(BaseModel):
    """Color/spacing candidate extracted from a visual reference."""

    model_config = ConfigDict(extra="forbid")

    role_hint: StrictStr
    value: StrictStr
    method: MeasurementMethod


class VisualReferenceProfile(BaseModel):
    """Structured output of E04 Visual Reference Intelligence Engine."""

    model_config = ConfigDict(extra="forbid")

    reference_id: StrictStr
    source_hash: StrictStr
    source_type: StrictStr
    image_dimensions: Optional[tuple[int, int]] = None
    aspect_ratio: Optional[float] = None
    dominant_palette: List[VisualTokenCandidate] = Field(default_factory=list)
    layout_regions: List[VisualRegion] = Field(default_factory=list)
    density_profile: StrictStr = "medium"
    hierarchy_candidates: List[StrictStr] = Field(default_factory=list)
    component_candidates: List[StrictStr] = Field(default_factory=list)
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    analysis_method: StrictStr
    limitations: List[StrictStr] = Field(default_factory=list)
    provenance: SourceProvenance


class TypographyStyleSpec(BaseModel):
    """Single typography role specification."""

    model_config = ConfigDict(extra="forbid")

    role: StrictStr
    font_family: StrictStr
    weight: StrictInt
    size_sp: StrictFloat
    line_height_sp: StrictFloat
    letter_spacing_em: StrictFloat = 0.0
    tabular_numerals: StrictBool = False


class TypographySpec(BaseModel):
    """Complete typography specification produced by TypographyEngine."""

    model_config = ConfigDict(extra="forbid")

    font_family_primary: StrictStr
    font_scale_policy: StrictStr = "dynamic_sp_up_to_2.0x"
    overflow_policy: StrictStr = "ellipsize_with_accessible_label"
    tabular_numerals_required: StrictBool = False
    styles: List[TypographyStyleSpec] = Field(default_factory=list)


class MotionSpec(BaseModel):
    """Deterministic motion & reduced-motion specification."""

    model_config = ConfigDict(extra="forbid")

    physics: StrictStr
    stiffness: StrictFloat = 450.0
    damping_ratio: StrictFloat = 0.85
    reduced_motion_fallback: StrictStr = "instant_crossfade"


class ComponentSpec(BaseModel):
    """Typed design-system component contract."""

    model_config = ConfigDict(extra="forbid")

    component_id: StrictStr
    component_type: StrictStr  # atom | molecule | organism
    token_refs: Dict[str, StrictStr] = Field(default_factory=dict)
    variants: List[StrictStr] = Field(default_factory=lambda: ["default"])
    states: List[StrictStr] = Field(default_factory=lambda: ["default", "disabled"])
    min_touch_target_dp: StrictInt = Field(default=48, ge=48)
    platforms: List[TargetPlatform] = Field(default_factory=lambda: [TargetPlatform.ANDROID])
    version: StrictStr = "1.0.0"


class DTCGValidationResult(BaseModel):
    """Validation result for a 4-tier W3C DTCG token document."""

    model_config = ConfigDict(extra="forbid")

    valid: bool
    dtcg_version: str = "2025.10"
    resolved_count: int = 0
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class DesignSystemSpec(BaseModel):
    """Compiled 4-tier DTCG design system produced by E03."""

    model_config = ConfigDict(extra="forbid")

    spec_version: StrictStr = "1.0.0"
    project_name: StrictStr
    archetype: StrictStr
    dtcg_version: StrictStr = "2025.10"
    dtcg_tokens: Dict[str, Any]
    typography: TypographySpec
    motion: MotionSpec
    components: List[ComponentSpec] = Field(default_factory=list)
    contrast_adjustments: List[Dict[str, Any]] = Field(default_factory=list)
    validation: DTCGValidationResult
    source_pattern_ids: List[StrictStr] = Field(default_factory=list)


class ScreenStateSpec(BaseModel):
    """Explicit state contract for a composed screen."""

    model_config = ConfigDict(extra="forbid")

    state_id: StrictStr
    trigger: StrictStr
    behavior: StrictStr
    recovery_action: Optional[StrictStr] = None


class NavigationEdge(BaseModel):
    """Directed edge in NavigationTopology."""

    model_config = ConfigDict(extra="forbid")

    source_route: StrictStr
    target_route: StrictStr
    auth_required: StrictBool = False


class NavigationTopology(BaseModel):
    """Declarative navigation graph produced by E05."""

    model_config = ConfigDict(extra="forbid")

    entry_route: StrictStr
    container: StrictStr
    routes: List[StrictStr] = Field(default_factory=list)
    edges: List[NavigationEdge] = Field(default_factory=list)
    predictive_back: StrictBool = True


class ScreenComposition(BaseModel):
    """Single screen specification composed by E05."""

    model_config = ConfigDict(extra="forbid")

    screen_id: StrictStr
    route: StrictStr
    title: StrictStr
    purpose: StrictStr
    component_ids: List[StrictStr] = Field(default_factory=list)
    state_contracts: List[ScreenStateSpec] = Field(default_factory=list)


class UDCBundle(BaseModel):
    """Validated bundle of UDC v1.0 screen contracts + navigation topology."""

    model_config = ConfigDict(extra="forbid")

    bundle_id: StrictStr
    project_name: StrictStr
    navigation: NavigationTopology
    screens: List[ScreenComposition] = Field(default_factory=list)
    contracts: List[UniDesignContract] = Field(default_factory=list)
    assumptions: List[StrictStr] = Field(default_factory=list)
    metadata: EngineMetadata


class EvolutionProposal(BaseModel):
    """Controlled knowledge evolution proposal produced by E06."""

    model_config = ConfigDict(extra="forbid")

    proposal_id: StrictStr
    proposal_version: StrictStr = "1.0.0"
    proposal_type: ProposalType
    source_pattern_ids: List[StrictStr] = Field(default_factory=list)
    input_evidence_ids: List[StrictStr] = Field(default_factory=list)
    affected_domains: List[StrictStr] = Field(default_factory=list)
    affected_layers: List[LayerId] = Field(default_factory=list)
    proposed_change: StrictStr
    reason: StrictStr
    expected_benefit: StrictStr
    known_risks: List[StrictStr] = Field(default_factory=list)
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    approval_status: ApprovalStatus = ApprovalStatus.DRAFT
    created_at: StrictStr


class KnowledgePromotionDecision(BaseModel):
    """Explicit governance approval decision for memory promotion."""

    model_config = ConfigDict(extra="forbid")

    approved: StrictBool
    reviewer: StrictStr
    reason: StrictStr
    decided_at: StrictStr


class StagedRecord(BaseModel):
    """Record staged for provenance-gated UniMemory sync."""

    model_config = ConfigDict(extra="forbid")

    record_id: StrictStr
    pattern_id: StrictStr
    pattern_version: StrictStr
    deduplication_key: StrictStr
    trust_tier: TrustTier
    sync_state: SyncState = SyncState.STAGED


class PromotionResult(BaseModel):
    """Result of an approval-gated knowledge promotion attempt."""

    model_config = ConfigDict(extra="forbid")

    record_id: StrictStr
    sync_state: SyncState
    promoted: StrictBool
    reason: StrictStr
