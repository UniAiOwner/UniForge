"""Typed Pydantic v2 Contracts for UniUiDesigner P12 Autonomous Application Engineering (`UD-P12-01`)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr

from ui_designer.core.application_contract import ApplicationContract
from ui_designer.core.models import AuditSeverity
from ui_designer.design_intelligence.style_gate import ProjectStyleContract
from ui_designer.verification.models import BuildGateStatus, VisualComparisonStatus


class AutonomyLevel(str, Enum):
    """Explicit bounded autonomy levels."""

    LEVEL_0_ANALYSE = "LEVEL_0_ANALYSE"
    LEVEL_1_PLAN = "LEVEL_1_PLAN"
    LEVEL_2_GENERATE = "LEVEL_2_GENERATE"
    LEVEL_3_REFINE = "LEVEL_3_REFINE"
    LEVEL_4_CERTIFY = "LEVEL_4_CERTIFY"


class EngineeringExecutionState(str, Enum):
    """Explicit 17-state orchestrator execution FSM."""

    CREATED = "CREATED"
    INPUT_VALIDATION = "INPUT_VALIDATION"
    REQUIREMENTS_ANALYSIS = "REQUIREMENTS_ANALYSIS"
    ARCHITECTURE_PLANNING = "ARCHITECTURE_PLANNING"
    CONTRACT_VALIDATION = "CONTRACT_VALIDATION"
    GENERATION = "GENERATION"
    COMPILATION = "COMPILATION"
    TESTING = "TESTING"
    VISUAL_ANALYSIS = "VISUAL_ANALYSIS"
    REFINEMENT = "REFINEMENT"
    REGRESSION = "REGRESSION"
    CERTIFICATION = "CERTIFICATION"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_WARNINGS = "COMPLETED_WITH_WARNINGS"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class RequirementOrigin(str, Enum):
    """Ambiguity & provenance classification for requirements."""

    EXPLICIT = "EXPLICIT"
    INFERRED = "INFERRED"
    DEFAULT_ASSUMPTION = "DEFAULT_ASSUMPTION"
    MISSING = "MISSING"
    CONFLICTING = "CONFLICTING"
    UNSUPPORTED = "UNSUPPORTED"


class RequirementCoverageStatus(str, Enum):
    """Verification coverage status for each requirement."""

    IMPLEMENTED_AND_VERIFIED = "IMPLEMENTED_AND_VERIFIED"
    IMPLEMENTED_UNVERIFIED = "IMPLEMENTED_UNVERIFIED"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    BLOCKED = "BLOCKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class RiskDisposition(str, Enum):
    """Consolidated inherited & P12 risk classification."""

    RESOLVED = "RESOLVED"
    CARRIED_FORWARD = "CARRIED_FORWARD"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    BLOCKED = "BLOCKED"
    REGRESSION = "REGRESSION"


class ApplicationBrief(BaseModel):
    """Structured intake contract for natural-language or JSON/Contract application briefs."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    app_name: StrictStr = Field(min_length=1, max_length=80)
    package_name: StrictStr = Field(min_length=3, max_length=120)
    domain: StrictStr = Field(default="general", min_length=1, max_length=64)
    purpose: StrictStr = Field(min_length=5, max_length=1000)
    target_users: List[StrictStr] = Field(default_factory=lambda: ["operator"])
    screen_names: List[StrictStr] = Field(default_factory=list)
    navigation_flows: List[StrictStr] = Field(default_factory=list)
    data_entities: List[StrictStr] = Field(default_factory=list)
    offline_first: StrictBool = True
    requires_auth: StrictBool = False
    requires_camera: StrictBool = False
    flag_secure: StrictBool = False
    device_targets: List[Literal["compact", "medium", "expanded"]] = Field(
        default_factory=lambda: ["compact", "medium", "expanded"]
    )
    accessibility_min_contrast: StrictFloat = Field(default=4.5, ge=3.0, le=21.0)
    visual_direction: StrictStr = "modern_material3_clean"
    existing_contract: Optional[ApplicationContract] = None


class ApplicationRequirement(BaseModel):
    """Validated functional, screen, or NFR requirement with provenance."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    req_id: StrictStr
    category: Literal[
        "functional",
        "non_functional",
        "screen",
        "navigation",
        "data_entity",
        "integration",
        "security",
        "accessibility",
        "device_support",
    ]
    title: StrictStr
    description: StrictStr
    origin: RequirementOrigin
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    acceptance_criteria: List[StrictStr] = Field(default_factory=list)
    blocked_reason: Optional[StrictStr] = None


class RequirementTrace(BaseModel):
    """Links requirement -> screen -> work item -> artifact -> test."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    req_id: StrictStr
    screen_ids: List[StrictStr] = Field(default_factory=list)
    work_item_ids: List[StrictStr] = Field(default_factory=list)
    artifact_paths: List[StrictStr] = Field(default_factory=list)
    test_ids: List[StrictStr] = Field(default_factory=list)


class ArchitectureDecision(BaseModel):
    """Traceable architectural decision record (ADR)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    decision_id: StrictStr
    context: StrictStr
    alternatives: List[StrictStr] = Field(default_factory=list)
    selected_option: StrictStr
    reason: StrictStr
    consequences: StrictStr
    related_requirements: List[StrictStr] = Field(default_factory=list)
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    reversible: StrictBool = True


class EngineeringDependency(BaseModel):
    """Directed dependency edge between work items."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    work_item_id: StrictStr
    depends_on_id: StrictStr


WorkItemStatus = Literal["PENDING", "RUNNING", "COMPLETED", "FAILED", "BLOCKED", "SKIPPED"]
CertificationVerdict = Literal[
    "P12_PASS",
    "P12_CONDITIONAL_PASS",
    "P12_PARTIALLY_COMPLETE",
    "P12_BLOCKED",
    "P12_FAIL",
]


class EngineeringWorkItem(BaseModel):
    """Bounded unit of work inside the orchestrator DAG."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    work_item_id: StrictStr
    stage: EngineeringExecutionState
    title: StrictStr
    dependencies: List[StrictStr] = Field(default_factory=list)
    required_inputs: List[StrictStr] = Field(default_factory=list)
    expected_outputs: List[StrictStr] = Field(default_factory=list)
    retry_limit: StrictInt = Field(default=1, ge=0, le=5)
    timeout_seconds: StrictInt = Field(default=120, ge=1, le=900)
    status: WorkItemStatus = "PENDING"
    error_message: Optional[StrictStr] = None


class ApplicationEngineeringPlan(BaseModel):
    """Executable, dependency-ordered architecture and engineering plan."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    plan_id: StrictStr
    app_name: StrictStr
    package_name: StrictStr
    requirements: List[ApplicationRequirement] = Field(default_factory=list)
    traces: List[RequirementTrace] = Field(default_factory=list)
    decisions: List[ArchitectureDecision] = Field(default_factory=list)
    work_items: List[EngineeringWorkItem] = Field(default_factory=list)
    topological_order: List[StrictStr] = Field(default_factory=list)
    application_contract: ApplicationContract
    screen_graph_valid: StrictBool = True
    screen_graph_errors: List[StrictStr] = Field(default_factory=list)
    adaptive_profiles_planned: List[StrictStr] = Field(default_factory=list)
    blocked_reasons: List[StrictStr] = Field(default_factory=list)


class GenerationRequest(BaseModel):
    """Request to generate an application into an isolated workspace."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    run_id: StrictStr
    workspace_dir: StrictStr
    contract: ApplicationContract
    input_checksum: StrictStr
    generator_version: StrictStr = "uniforge-p12-1.0"
    dry_run: StrictBool = False
    style_contract: Optional[ProjectStyleContract] = None


class GeneratedArtifact(BaseModel):
    """Single generated file with SHA-256 provenance."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    relative_path: StrictStr
    sha256: StrictStr
    byte_size: StrictInt = Field(ge=0)
    owner: Literal["generated", "user_preserved"] = "generated"


class GeneratedSourceManifest(BaseModel):
    """Complete manifest of generated workspace files for idempotent incremental updates."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    run_id: StrictStr
    workspace_dir: StrictStr
    input_checksum: StrictStr
    generator_version: StrictStr
    reused_without_rewrite: StrictBool = False
    artifacts: List[GeneratedArtifact] = Field(default_factory=list)
    preserved_user_files: List[StrictStr] = Field(default_factory=list)


class BuildExecutionResult(BaseModel):
    """Truthful Android Gradle build outcome."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    status: BuildGateStatus
    executed_real_gradle: StrictBool = False
    apk_path: Optional[StrictStr] = None
    apk_sha256: Optional[StrictStr] = None
    apk_byte_size: Optional[StrictInt] = None
    exit_code: Optional[StrictInt] = None
    details: StrictStr
    limitations: List[StrictStr] = Field(default_factory=list)


class TestExecutionResult(BaseModel):
    """Outcome of requirement-linked tests."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    passed: StrictInt = Field(ge=0)
    failed: StrictInt = Field(ge=0)
    skipped: StrictInt = Field(ge=0)
    exit_code: StrictInt
    test_ids_executed: List[StrictStr] = Field(default_factory=list)
    failure_summary: List[StrictStr] = Field(default_factory=list)


class RequirementCoverageReport(BaseModel):
    """Traceable coverage mapping across every requirement."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    total_requirements: StrictInt = Field(ge=0)
    verified_count: StrictInt = Field(ge=0)
    unverified_count: StrictInt = Field(ge=0)
    blocked_count: StrictInt = Field(ge=0)
    coverage_by_req: Dict[StrictStr, RequirementCoverageStatus] = Field(default_factory=dict)


class RefinementDecision(BaseModel):
    """Bounded refinement action recorded during the P11 visual feedback loop."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    iteration: StrictInt = Field(ge=1)
    proposal_id: StrictStr
    target_key: StrictStr
    action: Literal["applied", "rolled_back", "skipped_unapproved", "stopped_converged"]
    score_before: StrictFloat
    score_after: StrictFloat
    reason: StrictStr


class VisualFeedbackResult(BaseModel):
    """P11 closed-loop visual evaluation & refinement outcome."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    screens_evaluated: StrictInt = Field(ge=0)
    initial_suite_score: StrictFloat = Field(ge=0.0, le=100.0)
    final_suite_score: StrictFloat = Field(ge=0.0, le=100.0)
    iterations_executed: StrictInt = Field(ge=0)
    refinements: List[RefinementDecision] = Field(default_factory=list)
    regression_status: VisualComparisonStatus = VisualComparisonStatus.VISUAL_UNVERIFIED
    limitations: List[StrictStr] = Field(default_factory=list)


class EngineeringRisk(BaseModel):
    """Consolidated risk register entry (inherited P10/P11 + new P12)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    risk_id: StrictStr
    severity: AuditSeverity
    disposition: RiskDisposition
    description: StrictStr
    evidence: StrictStr
    closure_condition: StrictStr
    blocking_p12: StrictBool = False


class EngineeringEvent(BaseModel):
    """Redacted, auditable lifecycle event."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    seq: StrictInt = Field(ge=1)
    timestamp: StrictStr
    state: EngineeringExecutionState
    event_type: StrictStr
    details: StrictStr


class EngineeringCheckpoint(BaseModel):
    """Persisted checkpoint enabling safe resume after interruption."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    run_id: StrictStr
    brief_checksum: StrictStr
    current_state: EngineeringExecutionState
    completed_work_items: List[StrictStr] = Field(default_factory=list)
    failed_work_items: List[StrictStr] = Field(default_factory=list)
    cancelled: StrictBool = False
    updated_at: StrictStr


class EngineeringCertification(BaseModel):
    """Honest P12 certification record."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    run_id: StrictStr
    app_name: StrictStr
    verdict: CertificationVerdict
    autonomy_level: AutonomyLevel
    requirement_coverage: RequirementCoverageReport
    build_result: Optional[BuildExecutionResult] = None
    test_result: Optional[TestExecutionResult] = None
    visual_feedback: Optional[VisualFeedbackResult] = None
    risks: List[EngineeringRisk] = Field(default_factory=list)
    limitations: List[StrictStr] = Field(default_factory=list)


class ReleaseReadinessReport(BaseModel):
    """Release-readiness summary with explicit approval-gate boundaries."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    run_id: StrictStr
    ready_for_local_artifact_handoff: StrictBool
    requires_human_approval_for_release: StrictBool = True
    blocking_items: List[StrictStr] = Field(default_factory=list)
    provenance_checksums: Dict[StrictStr, StrictStr] = Field(default_factory=dict)


class EngineeringRun(BaseModel):
    """Complete inspectable state & provenance bundle of an autonomous engineering run."""

    model_config = ConfigDict(extra="forbid")

    schema_version: StrictStr = "1.0"
    run_id: StrictStr
    autonomy_level: AutonomyLevel
    state: EngineeringExecutionState
    brief: ApplicationBrief
    brief_checksum: StrictStr
    workspace_dir: StrictStr
    plan: Optional[ApplicationEngineeringPlan] = None
    source_manifest: Optional[GeneratedSourceManifest] = None
    build_result: Optional[BuildExecutionResult] = None
    test_result: Optional[TestExecutionResult] = None
    visual_feedback: Optional[VisualFeedbackResult] = None
    certification: Optional[EngineeringCertification] = None
    release_readiness: Optional[ReleaseReadinessReport] = None
    events: List[EngineeringEvent] = Field(default_factory=list)
    checkpoint: Optional[EngineeringCheckpoint] = None
    provenance: Dict[StrictStr, Any] = Field(default_factory=dict)
