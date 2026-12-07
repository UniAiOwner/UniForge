"""
UniMemory Data Models
=====================
Strict Pydantic models for all 5 cognitive memory tiers.
"""

from datetime import UTC, datetime
from enum import Enum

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


class MemoryRecallResult(BaseModel):
    query: str
    working_context: list[WorkingMemoryItem] = Field(default_factory=list)
    episodic_lessons: list[EpisodicEntry] = Field(default_factory=list)
    semantic_facts: list[SemanticFact] = Field(default_factory=list)
    codebase_symbols: list[SymbolItem] = Field(default_factory=list)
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
        if self.codebase_symbols:
            parts.append("\n💻 [CODEBASE SYMBOLS]")
            for s in self.codebase_symbols[:5]:
                parts.append(f"  • [{s.symbol_type.upper()}] {s.symbol_name} in {s.file_path}:{s.line_number}")
        return "\n".join(parts)
