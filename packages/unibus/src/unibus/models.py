"""
UniBus Data Models & Schemas (Pydantic v2).
"""

import json
import logging
from enum import Enum
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class EventPriority(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    NORMAL = "NORMAL"
    LOW = "LOW"

    @property
    def rank(self) -> int:
        ranks = {
            "CRITICAL": 1,
            "HIGH": 2,
            "NORMAL": 3,
            "LOW": 4,
        }
        return ranks.get(self.value, 3)


class EventStatus(str, Enum):
    PENDING = "PENDING"
    CLAIMED = "CLAIMED"
    RESOLVED = "RESOLVED"
    EXPIRED = "EXPIRED"
    DEAD_LETTER = "DEAD_LETTER"


class DecisionStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    SUPERSEDED = "SUPERSEDED"
    REVOKED = "REVOKED"


class AgentStatus(str, Enum):
    ACTIVE = "ACTIVE"
    IDLE = "IDLE"
    TERMINATED = "TERMINATED"
    STALE = "STALE"


def get_current_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_utc_iso(ts: str) -> datetime:
    """Parse an ISO-8601 timestamp string, normalizing naive datetimes to UTC."""
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class ConstraintRecord(BaseModel):
    constraint_key: str = Field(..., description="Unique constraint identifier (e.g. MAX_TOKEN_LIMIT)")
    domain: str = Field("GENERAL", description="Architectural domain (SECURITY, DATABASE, UI, etc.)")
    value_json: str = Field(..., description="JSON serialized constraint value")
    unit: Optional[str] = Field(None, description="Physical/operational unit (seconds, bytes, count, etc.)")
    rationale: Optional[str] = Field(None, description="Reason or invariant behind the constraint")
    imposing_agent: str = Field("system", description="Agent that established this constraint")
    version: int = Field(1, description="Constraint version number")
    updated_at: str = Field(default_factory=get_current_utc_iso)

    def get_parsed_value(self) -> Any:
        try:
            return json.loads(self.value_json)
        except json.JSONDecodeError as exc:
            logger.debug("Failed to parse constraint value_json for %s: %s", self.constraint_key, exc)
            return self.value_json


class DecisionRecord(BaseModel):
    decision_id: str = Field(..., description="Unique ADR ID (e.g. adr_001)")
    title: str = Field(..., description="Brief architectural decision title")
    status: DecisionStatus = Field(DecisionStatus.ACCEPTED, description="Lifecycle status")
    decision_text: str = Field("", description="Detailed architectural choice made")
    rationale: str = Field("", description="Justification and trade-offs considered")
    consequences: str = Field("", description="Expected impact, downstream effects")
    author_agent: str = Field("system", description="Agent that authored the decision")
    superseded_by: Optional[str] = Field(None, description="New decision_id that replaces this")
    timestamp: str = Field(default_factory=get_current_utc_iso)


class WorkLeaseRecord(BaseModel):
    resource_id: str = Field(..., description="Unique resource being locked (e.g. file:src/auth.py)")
    owner_agent: str = Field(..., description="Agent claiming exclusive access")
    acquired_at: str = Field(default_factory=get_current_utc_iso)
    expires_at: str = Field(..., description="ISO expiration timestamp")
    ttl_seconds: int = Field(60, description="Lease duration in seconds")
    scope: str = Field("global", description="Lease isolation scope")
    metadata_json: str = Field("{}", description="Optional JSON metadata")

    def is_expired(self) -> bool:
        try:
            exp_dt = parse_utc_iso(self.expires_at)
            now_dt = datetime.now(timezone.utc)
            return now_dt > exp_dt
        except (ValueError, TypeError) as exc:
            logger.warning("Invalid expires_at timestamp on lease %s: %s", self.resource_id, exc)
            return True


class EventRecord(BaseModel):
    event_id: str = Field(..., description="Unique event identifier (e.g. evt_abc123)")
    topic: str = Field(..., description="Event topic (e.g. security.alert, build.completed)")
    priority: EventPriority = Field(EventPriority.NORMAL, description="Event urgency")
    payload_json: str = Field("{}", description="Serialized event data")
    status: EventStatus = Field(EventStatus.PENDING, description="Lifecycle state")
    claimed_by: Optional[str] = Field(None, description="Agent currently processing this event")
    claimed_at: Optional[str] = Field(None, description="Timestamp when event was claimed")
    nack_count: int = Field(0, description="Number of times event was nacked or recovered")
    max_retries: int = Field(3, description="Maximum retries before transitioning to DEAD_LETTER")
    created_at: str = Field(default_factory=get_current_utc_iso)
    resolved_at: Optional[str] = Field(None, description="Timestamp when event was resolved")

    def get_payload(self) -> Dict[str, Any]:
        try:
            return json.loads(self.payload_json)
        except json.JSONDecodeError as exc:
            logger.debug("Failed to parse payload_json for event %s: %s", self.event_id, exc)
            return {"raw": self.payload_json}


class AgentHeartbeatRecord(BaseModel):
    agent_name: str = Field(..., description="Unique agent identifier or prime name")
    status: AgentStatus = Field(AgentStatus.ACTIVE, description="Current operational state")
    current_task: Optional[str] = Field(None, description="Active task being executed")
    last_seen: str = Field(default_factory=get_current_utc_iso)
    metadata_json: str = Field("{}", description="Additional status telemetry")

    def is_stale(self, threshold_seconds: int = 60) -> bool:
        try:
            seen_dt = parse_utc_iso(self.last_seen)
            now_dt = datetime.now(timezone.utc)
            return (now_dt - seen_dt).total_seconds() > threshold_seconds
        except (ValueError, TypeError) as exc:
            logger.warning("Invalid last_seen timestamp on agent %s: %s", self.agent_name, exc)
            return True


class MeshEnvelope(BaseModel):
    """Causal, loop-bounded 2-way/multi-way message envelope for UniForge Mesh Protocol."""

    trace_id: str = Field(..., description="Root causal trace identifier across reactive hops")
    causation_id: Optional[str] = Field(None, description="Upstream event/envelope ID that caused this message")
    hop_count: int = Field(0, ge=0, description="Current reactive hop depth")
    max_hops: int = Field(3, ge=1, le=10, description="Hard loop-breaker ceiling for reactive chains")
    idempotency_key: str = Field(..., description="Deterministic dedup key preventing duplicate reactions")
    source_pillar: str = Field(..., description="Origin pillar name (e.g. uniwatch, ui_designer, unireview)")
    target_pillar: str = Field("*", description="Target pillar name or '*' for broadcast")
    topic: str = Field(..., description="Mesh topic (e.g. mesh.watch.file_changed, mesh.proposal.created)")
    intent_why: str = Field(..., description="Human-readable rationale explaining why this message was emitted")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Structured JSON payload")
    created_at: str = Field(default_factory=get_current_utc_iso)

    def can_propagate(self) -> bool:
        return self.hop_count <= self.max_hops

    def next_hop(
        self,
        *,
        source_pillar: str,
        target_pillar: str = "*",
        topic: str,
        intent_why: str,
        idempotency_key: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> "MeshEnvelope":
        return MeshEnvelope(
            trace_id=self.trace_id,
            causation_id=self.idempotency_key,
            hop_count=self.hop_count + 1,
            max_hops=self.max_hops,
            idempotency_key=idempotency_key,
            source_pillar=source_pillar,
            target_pillar=target_pillar,
            topic=topic,
            intent_why=intent_why,
            payload=payload if payload is not None else {},
        )


class BlackboardEntry(BaseModel):
    """Live shared working-context record so every pillar knows what others are doing and why."""

    entry_id: str = Field(..., description="Unique blackboard entry identifier (e.g. mission:pillar)")
    mission_id: str = Field(..., description="Active mission or trace identifier")
    pillar: str = Field(..., description="Owning pillar name")
    status: str = Field("WORKING", description="WORKING, BLOCKED, CHALLENGED, CONVERGED, DONE")
    intent_why: str = Field(..., description="Why this pillar is performing this work")
    hypothesis: str = Field("", description="Current working hypothesis or finding summary")
    affected_paths_json: str = Field("[]", description="JSON array of affected file paths")
    blocking_reason: Optional[str] = Field(None, description="Blocker or challenge reason if any")
    trace_id: Optional[str] = Field(None, description="Associated causal trace ID")
    ttl_seconds: int = Field(300, ge=1)
    expires_at: str = Field(..., description="ISO UTC expiration timestamp")
    updated_at: str = Field(default_factory=get_current_utc_iso)

    def get_affected_paths(self) -> list[str]:
        try:
            parsed = json.loads(self.affected_paths_json)
            return [str(p) for p in parsed] if isinstance(parsed, list) else []
        except json.JSONDecodeError as exc:
            logger.debug("Failed to parse affected_paths_json for %s: %s", self.entry_id, exc)
            return []

    def is_expired(self) -> bool:
        try:
            return datetime.now(timezone.utc) > parse_utc_iso(self.expires_at)
        except (ValueError, TypeError) as exc:
            logger.warning("Invalid expires_at on blackboard entry %s: %s", self.entry_id, exc)
            return True


class ViewClock(BaseModel):
    """Fidge/FastTrack-inspired vector clock for happens-before & write-race detection."""

    counts: Dict[str, int] = Field(default_factory=dict)

    def advance(self, agent_id: str) -> int:
        nxt = self.counts.get(agent_id, 0) + 1
        self.counts[agent_id] = nxt
        return nxt

    def contains(self, agent_id: str, seq: int) -> bool:
        return self.counts.get(agent_id, 0) >= seq

    def join(self, other: "ViewClock") -> "ViewClock":
        merged = dict(self.counts)
        for k, v in other.counts.items():
            if v > merged.get(k, 0):
                merged[k] = v
        return ViewClock(counts=merged)

    @staticmethod
    def has_write_race(
        *,
        prior_agent: str,
        prior_seq: int,
        prior_writes: bool,
        current_writes: bool,
        current_view: "ViewClock",
    ) -> bool:
        if not (prior_writes or current_writes):
            return False
        return not current_view.contains(prior_agent, prior_seq)
