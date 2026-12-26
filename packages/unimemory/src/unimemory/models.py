"""
UniMemory Data Models
=====================
Strict Pydantic models for all 5 cognitive memory tiers.
"""

from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EpisodeStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"
    BLOCKED = "BLOCKED"
    SKIPPED = "SKIPPED"


class WorkingMemoryClass(str, Enum):
    EPHEMERAL = "EPHEMERAL"
    SESSION = "SESSION"
    MILESTONE = "MILESTONE"
    PINNED = "PINNED"


class WorkingMemoryItem(BaseModel):
    key: str
    value_json: str
    project_scope: str = "GLOBAL"
    priority: int = 1  # 1 = Normal, 2 = High, 3 = Critical
    memory_class: str = "SESSION"
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    expires_at: str | None = None


class EpisodicEntry(BaseModel):
    episode_id: str
    project: str
    goal: str
    steps_taken: list[str] = Field(default_factory=list)
    errors_encountered: list[str] = Field(default_factory=list)
    root_cause_lesson: str = ""
    status: str = "SUCCESS"  # SUCCESS, FAILED, PARTIAL, BLOCKED, SKIPPED
    failure_signature: str | None = None
    effectiveness_score: float = 0.0
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class ProceduralInvariant(BaseModel):
    rule_id: str
    project_scope: str = "GLOBAL"
    category: str
    title: str
    rule_text: str
    authority: str = "agent"
    provenance: str = "system"
    impact_level: str = "MEDIUM"  # LOW, MEDIUM, HIGH
    status: str = "ACTIVE"  # ACTIVE, PENDING_APPROVAL, RETIRED
    approved_by: str | None = None
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class SemanticFact(BaseModel):
    fact_id: str
    subject: str
    predicate: str
    object: str
    confidence: float = 1.0
    valid_from: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    valid_to: str | None = None
    is_current: bool = True
    tx_from: str | None = None
    tx_to: str | None = None
    provenance: str = "system"
    authority: str = "agent"


class SymbolItem(BaseModel):
    project: str
    symbol_name: str
    symbol_type: str  # class, function, interface, composable, entity
    file_path: str
    line_number: int
    doc_summary: str = ""
    symbol_hash: str = ""


class CognitiveBeacon(BaseModel):
    id: str
    mission_name: str
    parent_goal: str
    active_milestone: str
    in_scope_paths: list[str] = Field(default_factory=list)
    forbidden_domains: list[str] = Field(default_factory=list)
    status: str = "ACTIVE"  # ACTIVE, COMPLETED, REVOKED
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_ambient_header(self) -> str:
        """Compact < 35 token ambient header for turn injection."""
        return f"⬢ [BEACON: {self.mission_name} | ACTIVE: {self.active_milestone} | LOCKED]"


class BeaconDriftCheckResult(BaseModel):
    allowed: bool
    beacon_id: str | None = None
    violation_reason: str | None = None
    reason_code: str | None = None
    canonical_path: str | None = None
    strict_mode: bool = False


class RankedRecallCandidate(BaseModel):
    doc_id: str
    tier: str
    score: float
    raw_score: float = 0.0
    normalized_score: float = 0.0
    source_reason: str = ""
    summary: str = ""


class ProjectKnowledgeItem(BaseModel):
    knowledge_id: str
    project_scope: str
    entity_type: str
    canonical_name: str
    description: str
    source_id: str
    source_section: str = ""
    extraction_method: str = "deterministic"
    confidence: float = 1.0
    plan_status: str = "PROPOSED"
    implementation_status: str = "NOT_STARTED"
    verification_status: str = "NOT_VERIFIED"
    deployment_status: str = "NOT_DEPLOYED"
    revision: int = 1
    superseded_by: str | None = None
    is_current: bool = True
    valid_from: str = ""
    valid_to: str | None = None
    tx_from: str = ""
    tx_to: str | None = None


class MemoryRecallResult(BaseModel):
    query: str
    working_context: list[WorkingMemoryItem] = Field(default_factory=list)
    episodic_lessons: list[EpisodicEntry] = Field(default_factory=list)
    semantic_facts: list[SemanticFact] = Field(default_factory=list)
    codebase_symbols: list[SymbolItem] = Field(default_factory=list)
    procedural_invariants: list[ProceduralInvariant] = Field(default_factory=list)
    project_knowledge: list[ProjectKnowledgeItem] = Field(default_factory=list)
    ranked_candidates: list[RankedRecallCandidate] = Field(default_factory=list)
    retrieval_warnings: list[str] = Field(default_factory=list)
    retrieval_latency_ms: float = 0.0

    def to_readable_summary(self) -> str:
        parts = [f"=== MEMORY RECALL FOR: '{self.query}' (Latency: {self.retrieval_latency_ms:.2f}ms) ==="]
        if self.working_context:
            parts.append("\n📌 [WORKING CONTEXT]")
            for w in self.working_context:
                parts.append(f"  • {w.key}: {w.value_json}")
        if self.episodic_lessons:
            parts.append("\n📜 [EPISODIC LESSONS / LAW-STARK]")
            for ep in self.episodic_lessons:
                parts.append(f"  • [{ep.status}] {ep.project}: {ep.goal} -> Lesson: {ep.root_cause_lesson}")
        if self.semantic_facts:
            parts.append("\n🕸️ [SEMANTIC KNOWLEDGE GRAPH]")
            for f in self.semantic_facts:
                parts.append(f"  • {f.subject} --[{f.predicate}]--> {f.object} (conf: {f.confidence})")
        if self.procedural_invariants:
            parts.append("\n🛡️ [PROCEDURAL INVARIANTS]")
            for p in self.procedural_invariants:
                parts.append(f"  • [{p.impact_level}] {p.title}: {p.rule_text}")
        if self.project_knowledge:
            parts.append("\n🧭 [PROJECT INTELLIGENCE (UM-PIE)]")
            for pk in self.project_knowledge:
                parts.append(
                    f"  • [{pk.entity_type}] {pk.canonical_name} "
                    f"(Plan={pk.plan_status}, Impl={pk.implementation_status}, Ver={pk.verification_status}) "
                    f"src={pk.source_id}: {pk.description[:100]}"
                )
        if self.codebase_symbols:
            parts.append("\n💻 [CODEBASE SYMBOLS]")
            for s in self.codebase_symbols[:5]:
                parts.append(f"  • [{s.symbol_type.upper()}] {s.symbol_name} in {s.file_path}:{s.line_number}")
        return "\n".join(parts)


class ProjectContextItem(BaseModel):
    knowledge_id: str
    project_scope: str
    entity_type: str
    canonical_name: str
    description: str
    source_id: str
    source_path: str = ""
    source_section: str = ""
    line_start: int | None = None
    line_end: int | None = None
    plan_status: str = "PROPOSED"
    implementation_status: str = "NOT_STARTED"
    verification_status: str = "NOT_VERIFIED"
    deployment_status: str = "NOT_DEPLOYED"
    certainty: str = "EXPLICIT"
    revision: int = 1
    superseded_by: str | None = None
    is_current: bool = True
    valid_from: str = ""
    valid_to: str | None = None
    tx_from: str = ""
    tx_to: str | None = None
    retrieval_score: float = 0.0
    match_reasons: list[str] = Field(default_factory=list)


class DependencyPath(BaseModel):
    direction: str  # "UPSTREAM" | "DOWNSTREAM" | "RELATED"
    source: str
    predicate: str
    target: str
    hop_distance: int = 1
    path_nodes: list[str] = Field(default_factory=list)
    provenance: str = ""


class ProjectContext(BaseModel):
    project_id: str
    query: str
    scoring_version: str = "upis-det-rank-v1.0"
    as_of_valid_at: str | None = None
    as_of_tx_at: str | None = None
    selected_entities: list[ProjectContextItem] = Field(default_factory=list)
    relevant_claims: list[dict[str, Any]] = Field(default_factory=list)
    relevant_documents: list[dict[str, Any]] = Field(default_factory=list)
    module_relationships: list[dict[str, Any]] = Field(default_factory=list)
    dependency_paths: list[DependencyPath] = Field(default_factory=list)
    historical_context: list[dict[str, Any]] = Field(default_factory=list)
    implementation_state: dict[str, int] = Field(default_factory=dict)
    verification_state: dict[str, int] = Field(default_factory=dict)
    conflicts: list[dict[str, Any]] = Field(default_factory=list)
    unresolved_items: list[dict[str, Any]] = Field(default_factory=list)
    provenance: list[dict[str, Any]] = Field(default_factory=list)
    retrieval_warnings: list[str] = Field(default_factory=list)
    retrieval_latency_ms: float = 0.0


class ImpactRelationship(BaseModel):
    source_entity: str
    target_entity: str
    relationship_type: str
    classification: str  # "DIRECT" | "INDIRECT"
    direction: str  # "UPSTREAM" | "DOWNSTREAM"
    dependency_path: list[str] = Field(default_factory=list)
    depth: int = 1
    provenance: str = ""
    evidence_source: str = ""
    certainty: str = "EXPLICIT"
    relevant_invariant_or_req: str | None = None
    explanation: str = ""


class ImpactDimensionAssessment(BaseModel):
    dimension: str
    status: str  # "AFFECTED" | "NOT_AFFECTED" | "UNKNOWN" | "INCOMPLETE"
    evidence_count: int = 0
    affected_entities: list[str] = Field(default_factory=list)
    severity_contribution: str = "I0"
    notes: str = ""


class ChangeImpactReport(BaseModel):
    report_id: str
    project_id: str
    analysis_id: str
    input_type: str
    input_reference: str
    input_revision: str = ""
    analyzed_at: str
    engine_version: str = "upis-impact-v1.0"
    graph_snapshot_id: str = ""
    direct_impacts: list[ImpactRelationship] = Field(default_factory=list)
    indirect_impacts: list[ImpactRelationship] = Field(default_factory=list)
    impacted_requirements: list[str] = Field(default_factory=list)
    impacted_modules: list[str] = Field(default_factory=list)
    impacted_interfaces: list[str] = Field(default_factory=list)
    impacted_invariants: list[str] = Field(default_factory=list)
    impacted_implementation_files: list[str] = Field(default_factory=list)
    impacted_symbols: list[str] = Field(default_factory=list)
    impacted_tests: list[str] = Field(default_factory=list)
    impacted_verification_evidence: list[str] = Field(default_factory=list)
    dependency_paths: list[DependencyPath] = Field(default_factory=list)
    severity: str = "I5"  # "I0".."I5"
    severity_reasons: list[str] = Field(default_factory=list)
    impact_dimensions: list[ImpactDimensionAssessment] = Field(default_factory=list)
    missing_relationships: list[dict[str, Any]] = Field(default_factory=list)
    unresolved_items: list[dict[str, Any]] = Field(default_factory=list)
    evidence_quality: str = "EXPLICIT"
    provenance: list[dict[str, Any]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    analysis_completeness: str = "COMPLETE"  # "COMPLETE" | "INCOMPLETE" | "INVALID_INPUT"
    metrics: dict[str, Any] = Field(default_factory=dict)

    def to_readable_summary(self) -> str:
        lines = [
            f"UPIS Change Impact Report [{self.severity}] ({self.analysis_completeness}) — project={self.project_id}",
            f"Input: {self.input_type}:{self.input_reference}",
            f"Direct={len(self.direct_impacts)}, Indirect={len(self.indirect_impacts)}, Modules={len(self.impacted_modules)}, Invariants={len(self.impacted_invariants)}",
            f"Reasons: {'; '.join(self.severity_reasons)}",
        ]
        if self.limitations:
            lines.append(f"Limitations: {'; '.join(self.limitations)}")
        return "\n".join(lines)


class SimulationCycleFinding(BaseModel):
    cycle_id: str
    status: str  # "NEWLY_INTRODUCED" | "PRE_EXISTING" | "SUSPECTED_INCOMPLETE_EVIDENCE"
    cycle_path: list[str] = Field(default_factory=list)
    explanation: str = ""


class SimulationReport(BaseModel):
    simulation_id: str
    project_id: str
    simulation_mode: str = "DRY_RUN"
    persistent_mutation: bool = False
    proposed_changes: dict[str, Any] = Field(default_factory=dict)
    graph_snapshot_id: str = ""
    boundary_violations: list[dict[str, Any]] = Field(default_factory=list)
    detected_cycles: list[SimulationCycleFinding] = Field(default_factory=list)
    invariant_violations: list[dict[str, Any]] = Field(default_factory=list)
    downstream_impacts: list[ImpactRelationship] = Field(default_factory=list)
    missing_evidence: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    result_classification: str = "INDETERMINATE"  # "COMPATIBLE"|"COMPATIBLE_WITH_WARNINGS"|"INCOMPATIBLE"|"INDETERMINATE"
    explanation: str = ""


class TraceabilityLinkItem(BaseModel):
    requirement_id: str
    canonical_name: str
    revision: int = 1
    plan_status: str = "PROPOSED"
    implementation_status: str = "NOT_STARTED"
    verification_status: str = "NOT_VERIFIED"
    traceability_state: str
    architecture_elements: list[str] = Field(default_factory=list)
    modules: list[str] = Field(default_factory=list)
    interfaces_and_symbols: list[str] = Field(default_factory=list)
    implementation_files: list[str] = Field(default_factory=list)
    tests: list[str] = Field(default_factory=list)
    verification_timestamps: list[str] = Field(default_factory=list)
    missing_links: list[str] = Field(default_factory=list)
    superseded_references: list[str] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)
    evidence_quality: str = "EXPLICIT"
    recommended_next_action: str = ""


class TraceabilityReport(BaseModel):
    report_id: str
    project_id: str
    analyzed_at: str
    engine_version: str = "upis-trace-v1.0"
    total_requirements: int = 0
    state_counts: dict[str, int] = Field(default_factory=dict)
    items: list[TraceabilityLinkItem] = Field(default_factory=list)
    orphan_implementations: list[dict[str, Any]] = Field(default_factory=list)
    orphan_tests: list[dict[str, Any]] = Field(default_factory=list)
    superseded_active_references: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class UpisEventEnvelope(BaseModel):
    event_id: str
    event_type: str
    schema_version: str = "1.0"
    source_module: str
    source_instance: str
    project_id: str
    aggregate_id: str = ""
    occurred_at: str
    emitted_at: str
    sequence_number: int | None = None
    correlation_id: str = ""
    causation_id: str = ""
    idempotency_key: str
    payload: dict[str, Any] = Field(default_factory=dict)
    payload_hash: str = ""
    key_id: str = ""
    signature_algorithm: str = "none"
    signature: str = ""
    provenance: dict[str, Any] = Field(default_factory=dict)


class EventProcessingResult(BaseModel):
    event_id: str
    event_type: str
    project_id: str
    status: str  # PROCESSED|DUPLICATE|REJECTED|INVALID_SIGNATURE|INVALID_SCHEMA|UNAUTHORIZED_PROJECT|PROCESSING_FAILED|RETRY_PENDING
    state_history: list[str] = Field(default_factory=list)
    authenticated: bool = False
    validated: bool = False
    duplicate: bool = False
    retry_count: int = 0
    retryable: bool = False
    proposal_id: str = ""
    error_code: str = ""
    error_message: str = ""
    processed_at: str = ""


class GlobalSharingPolicy(BaseModel):
    project_id: str
    authorized: bool = False
    authorized_by: str = ""
    authorized_at: str = ""
    withdrawn_at: str = ""
    retention_policy: str = "REVOKE_UNPUBLISHED_AND_DECREMENT"
    governance_provenance_present: bool = False
    governance_approval_request_id: str = ""


class GlobalPatternContribution(BaseModel):
    contribution_id: str
    pattern_key: str
    category: str
    title: str
    description: str
    lifecycle_status: str  # CANDIDATE|CLASSIFIED|SANITIZED|VALIDATED|APPROVED|AGGREGATED|INDEXED|REJECTED|WITHDRAWN
    contributor_digest: str
    approved_by: str = ""
    sanitization_passed: bool = False
    rejection_reasons: list[str] = Field(default_factory=list)
    created_at: str = ""


class GlobalPatternRecord(BaseModel):
    pattern_key: str
    category: str
    title: str
    description: str
    contributor_count: int
    min_required_contributors: int = 3
    status: str = "APPROVED"
    updated_at: str = ""
