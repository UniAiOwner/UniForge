"""P6-WS02: Canonical typed contracts for UniForge cross-pillar integration."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from ui_designer.integrations.errors import IntegrationErrorCode


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class PillarOperationalState(str, Enum):
    """Explicit separation between adapter implementation and live target operability."""

    IMPLEMENTED = "IMPLEMENTED"
    CONTRACT_TESTED = "CONTRACT_TESTED"
    LIVE_OPERATIONAL = "LIVE_OPERATIONAL"
    BLOCKED = "BLOCKED"
    UNAVAILABLE = "UNAVAILABLE"


class IntegrationCapability(BaseModel):
    """Describes an adapter's capability, permissions, health, and honest limitations."""

    model_config = ConfigDict(extra="forbid")

    pillar_id: str = Field(..., min_length=2)
    adapter_id: str = Field(..., min_length=2)
    contract_version: str = Field(default="1.0")
    available: bool
    operational: bool
    operational_state: PillarOperationalState
    supported_operations: List[str] = Field(default_factory=list)
    required_permissions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    health_status: str = Field(default="UNKNOWN")


class IntegrationRequest(BaseModel):
    """Typed cross-pillar request with correlation, idempotency, provenance, and policy."""

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(..., min_length=3)
    correlation_id: str = Field(..., min_length=3)
    idempotency_key: Optional[str] = None
    source_pillar: str = Field(default="ui_designer")
    target_pillar: str = Field(..., min_length=2)
    operation: str = Field(..., min_length=2)
    contract_version: str = Field(default="1.0")
    payload: Dict[str, Any] = Field(default_factory=dict)
    provenance: Dict[str, Any] = Field(default_factory=dict)
    policy_context: Dict[str, Any] = Field(default_factory=dict)


class IntegrationResponse(BaseModel):
    """Normalized typed response for every cross-pillar invocation."""

    model_config = ConfigDict(extra="forbid")

    success: bool
    target_pillar: str
    operation: str
    correlation_id: str
    request_id: str
    result: Dict[str, Any] = Field(default_factory=dict)
    result_ref: Optional[str] = None
    evidence_refs: List[str] = Field(default_factory=list)
    error_code: Optional[IntegrationErrorCode] = None
    error_detail: Optional[str] = None
    retryable: bool = False
    limitations: List[str] = Field(default_factory=list)
    timestamp: str = Field(default_factory=_utc_now)
    provenance: Dict[str, Any] = Field(default_factory=dict)


class WorkflowStageStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"
    SKIPPED = "SKIPPED"
    UNVERIFIED = "UNVERIFIED"


class WorkflowStageRecord(BaseModel):
    """Traceable execution record for a single workflow stage."""

    model_config = ConfigDict(extra="forbid")

    stage_id: str
    pillar_id: str
    operation: str
    status: WorkflowStageStatus
    required: bool = True
    skip_reason: Optional[str] = None
    request_id: Optional[str] = None
    evidence_refs: List[str] = Field(default_factory=list)
    error_code: Optional[IntegrationErrorCode] = None
    detail: str = ""
    timestamp: str = Field(default_factory=_utc_now)


class WorkflowExecutionReport(BaseModel):
    """End-to-end governed workflow trace preserving artifacts and partial evidence."""

    model_config = ConfigDict(extra="forbid")

    workflow_id: str
    correlation_id: str
    contract_id: str
    contract_version: str
    overall_status: str
    governed: bool = False
    approval_status: str = "NOT_REQUIRED"
    artifact_manifest_hash: Optional[str] = None
    generated_dir: Optional[str] = None
    stages: List[WorkflowStageRecord] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=_utc_now)


@runtime_checkable
class PillarAdapter(Protocol):
    """Protocol every ecosystem adapter must satisfy."""

    pillar_id: str
    adapter_id: str
    contract_version: str

    def capability(self) -> IntegrationCapability:
        """Inspect real target availability and operational readiness."""

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        """Execute a typed operation fail-closed."""
