"""Typed, versioned inter-organ contracts for UniGov 2.1 U2 Five Organs Integration.

All five canonical UniGov cognitive organs communicate exclusively through these
bounded, schema-validated envelopes. No organ may emit unvalidated payloads,
circumvent task revision checks, or claim task completion without authoritative
governance verification.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any

CONTRACT_VERSION: str = "1.0"
SUPPORTED_CONTRACT_VERSIONS: frozenset[str] = frozenset({"1.0"})
MAX_ORGAN_PAYLOAD_BYTES: int = 256 * 1024  # 256 KiB hard ceiling per envelope


class ContractValidationError(ValueError):
    """Raised when an organ contract, registration, or envelope violates schema rules."""


class EvidenceCategory(str, Enum):
    """Explicit epistemic separation between organ outputs and authoritative verification."""

    OBSERVATION = "OBSERVATION"
    ANALYSIS = "ANALYSIS"
    RECOMMENDATION = "RECOMMENDATION"
    ACTION_PERFORMED = "ACTION_PERFORMED"
    VERIFICATION_EVIDENCE = "VERIFICATION_EVIDENCE"


class OrganResponseStatus(str, Enum):
    """Deterministic outcome statuses for organ invocations."""

    SUCCESS = "SUCCESS"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    TIMEOUT = "TIMEOUT"
    UNAVAILABLE = "UNAVAILABLE"
    PARTIAL = "PARTIAL"
    NEEDS_AUTHORIZATION = "NEEDS_AUTHORIZATION"


class OrganLifecycleState(str, Enum):
    """Lifecycle states managed by OrganRegistry."""

    REGISTERED = "REGISTERED"
    INITIALIZING = "INITIALIZING"
    READY = "READY"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"
    FAILED = "FAILED"
    SHUTTING_DOWN = "SHUTTING_DOWN"


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractValidationError(f"{field_name} must be a non-empty string")
    return value.strip()


def validate_contract_version(version: str) -> str:
    """Validate that the contract version is supported."""
    cleaned = _require_non_empty_str(version, "contract_version")
    if cleaned not in SUPPORTED_CONTRACT_VERSIONS:
        raise ContractValidationError(
            f"Unsupported contract_version '{cleaned}'; supported={sorted(SUPPORTED_CONTRACT_VERSIONS)}"
        )
    return cleaned


def measure_json_bytes(obj: Any, field_name: str = "payload") -> int:
    """Serialize obj to UTF-8 JSON and enforce MAX_ORGAN_PAYLOAD_BYTES."""
    try:
        encoded = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ContractValidationError(f"{field_name} is not JSON-serializable: {exc}") from exc
    if len(encoded) > MAX_ORGAN_PAYLOAD_BYTES:
        raise ContractValidationError(
            f"{field_name} size {len(encoded)} bytes exceeds MAX_ORGAN_PAYLOAD_BYTES ({MAX_ORGAN_PAYLOAD_BYTES})"
        )
    return len(encoded)


@dataclass(frozen=True)
class OrganSideEffect:
    """Declared side effect of an organ invocation (read-only by default)."""

    effect_type: str
    target: str
    mutating: bool = False
    authorized_by: str | None = None

    def __post_init__(self) -> None:
        _require_non_empty_str(self.effect_type, "side_effect.effect_type")
        _require_non_empty_str(self.target, "side_effect.target")
        if self.mutating and (not self.authorized_by or not self.authorized_by.strip()):
            raise ContractValidationError(
                "Mutating OrganSideEffect requires non-empty authorized_by"
            )


@dataclass(frozen=True)
class OrganEvidenceItem:
    """Typed, categorized evidence produced by an organ."""

    category: EvidenceCategory
    summary: str
    source_organ: str
    confidence: float = 1.0
    details: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.category, EvidenceCategory):
            raise ContractValidationError("evidence.category must be an EvidenceCategory")
        _require_non_empty_str(self.summary, "evidence.summary")
        _require_non_empty_str(self.source_organ, "evidence.source_organ")
        if not isinstance(self.confidence, (int, float)) or not (0.0 <= float(self.confidence) <= 1.0):
            raise ContractValidationError("evidence.confidence must be between 0.0 and 1.0")
        if not isinstance(self.details, dict):
            raise ContractValidationError("evidence.details must be a dict")
        measure_json_bytes(self.details, "evidence.details")


@dataclass(frozen=True)
class OrganCapabilitySpec:
    """Metadata describing a single capability exposed by an organ."""

    capability_id: str
    description: str
    read_only: bool = True
    requires_authorization: bool = False
    default_timeout_seconds: float = 15.0

    def __post_init__(self) -> None:
        _require_non_empty_str(self.capability_id, "capability.capability_id")
        _require_non_empty_str(self.description, "capability.description")
        if self.default_timeout_seconds <= 0:
            raise ContractValidationError("capability.default_timeout_seconds must be > 0")


@dataclass(frozen=True)
class OrganRegistrationSpec:
    """Registration contract for a UniGov cognitive organ."""

    organ_id: str
    display_name: str
    version: str
    capabilities: tuple[OrganCapabilitySpec, ...]
    dependencies: tuple[str, ...] = ()
    contract_version: str = CONTRACT_VERSION
    authority_scope: str = "ADVISORY"  # ADVISORY | EXECUTION_ASSIST (never AUTHORITATIVE_STATE)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.organ_id, "registration.organ_id")
        _require_non_empty_str(self.display_name, "registration.display_name")
        _require_non_empty_str(self.version, "registration.version")
        validate_contract_version(self.contract_version)
        if not self.capabilities:
            raise ContractValidationError("registration.capabilities must not be empty")
        seen_caps: set[str] = set()
        for cap in self.capabilities:
            if not isinstance(cap, OrganCapabilitySpec):
                raise ContractValidationError("registration.capabilities entries must be OrganCapabilitySpec")
            if cap.capability_id in seen_caps:
                raise ContractValidationError(f"Duplicate capability_id '{cap.capability_id}' in {self.organ_id}")
            seen_caps.add(cap.capability_id)
        if self.authority_scope not in {"ADVISORY", "EXECUTION_ASSIST"}:
            raise ContractValidationError(
                f"Invalid authority_scope '{self.authority_scope}'; organs cannot hold AUTHORITATIVE_STATE"
            )


@dataclass(frozen=True)
class OrganInvocationEnvelope:
    """Bounded request envelope sent from GovernedOrganOrchestrator to an organ."""

    organ_id: str
    capability: str
    actor: str
    task_id: str
    task_revision: str
    payload: dict[str, Any] = field(default_factory=dict)
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    idempotency_key: str = field(default_factory=lambda: str(uuid.uuid4()))
    timeout_seconds: float = 15.0
    authorization_token: str | None = None
    contract_version: str = CONTRACT_VERSION
    timestamp: str = field(default_factory=_utc_now_iso)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.organ_id, "invocation.organ_id")
        _require_non_empty_str(self.capability, "invocation.capability")
        _require_non_empty_str(self.actor, "invocation.actor")
        _require_non_empty_str(self.task_id, "invocation.task_id")
        _require_non_empty_str(self.task_revision, "invocation.task_revision")
        _require_non_empty_str(self.correlation_id, "invocation.correlation_id")
        _require_non_empty_str(self.idempotency_key, "invocation.idempotency_key")
        validate_contract_version(self.contract_version)
        if not isinstance(self.payload, dict):
            raise ContractValidationError("invocation.payload must be a dict")
        if self.timeout_seconds <= 0 or self.timeout_seconds > 120.0:
            raise ContractValidationError("invocation.timeout_seconds must be in (0, 120]")
        measure_json_bytes(self.payload, "invocation.payload")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OrganResponseEnvelope:
    """Bounded response envelope returned by an organ adapter."""

    organ_id: str
    capability: str
    status: OrganResponseStatus
    correlation_id: str
    idempotency_key: str
    task_id: str
    task_revision: str
    data: dict[str, Any] = field(default_factory=dict)
    evidence: tuple[OrganEvidenceItem, ...] = ()
    side_effects: tuple[OrganSideEffect, ...] = ()
    error_code: str | None = None
    error_message: str | None = None
    duration_ms: float = 0.0
    contract_version: str = CONTRACT_VERSION
    timestamp: str = field(default_factory=_utc_now_iso)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.organ_id, "response.organ_id")
        _require_non_empty_str(self.capability, "response.capability")
        if not isinstance(self.status, OrganResponseStatus):
            raise ContractValidationError("response.status must be an OrganResponseStatus")
        _require_non_empty_str(self.correlation_id, "response.correlation_id")
        _require_non_empty_str(self.idempotency_key, "response.idempotency_key")
        _require_non_empty_str(self.task_id, "response.task_id")
        _require_non_empty_str(self.task_revision, "response.task_revision")
        validate_contract_version(self.contract_version)
        if not isinstance(self.data, dict):
            raise ContractValidationError("response.data must be a dict")
        measure_json_bytes(self.data, "response.data")
        for ev in self.evidence:
            if not isinstance(ev, OrganEvidenceItem):
                raise ContractValidationError("response.evidence items must be OrganEvidenceItem")
        for se in self.side_effects:
            if not isinstance(se, OrganSideEffect):
                raise ContractValidationError("response.side_effects items must be OrganSideEffect")
        if (
            self.status
            in {
                OrganResponseStatus.FAILED,
                OrganResponseStatus.REJECTED,
                OrganResponseStatus.TIMEOUT,
                OrganResponseStatus.UNAVAILABLE,
                OrganResponseStatus.NEEDS_AUTHORIZATION,
            }
            and (not self.error_code or not self.error_code.strip())
        ):
            raise ContractValidationError(
                f"response.error_code is required when status is {self.status.value}"
            )

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["status"] = self.status.value
        payload["evidence"] = [
            {**asdict(ev), "category": ev.category.value} for ev in self.evidence
        ]
        return payload
