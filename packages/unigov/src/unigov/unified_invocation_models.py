"""UF-MA-07 Invocation Contract Models, Capability Registry, and Helpers."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from unigov.path_confinement import PathConfinementError, resolve_confined_path

INVOCATION_CONTRACT_VERSION = "1.0"
MAX_JSON_INPUT_BYTES = 131072


class InvocationOrigin(str, Enum):
    CLI = "CLI"
    JSON = "JSON"
    MCP = "MCP"


class PrincipalType(str, Enum):
    HUMAN_AUTHENTICATED = "HUMAN_AUTHENTICATED"
    SERVICE_AUTHENTICATED = "SERVICE_AUTHENTICATED"
    AGENT = "AGENT"
    UNAUTHENTICATED = "UNAUTHENTICATED"


class InvocationStatus(str, Enum):
    RECEIVED = "RECEIVED"
    VALIDATED = "VALIDATED"
    AUTHORIZATION_PENDING = "AUTHORIZATION_PENDING"
    DENIED = "DENIED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"


class InvocationIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_id: str = "anonymous"
    claimed_principal_type: PrincipalType = PrincipalType.UNAUTHENTICATED


class InvocationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = INVOCATION_CONTRACT_VERSION
    invocation_id: str = Field(default_factory=lambda: f"inv-{uuid.uuid4().hex[:14]}")
    task_id: str | None = None
    turn_id: str | None = None
    origin: InvocationOrigin
    identity: InvocationIdentity = Field(default_factory=InvocationIdentity)
    capability_id: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    context_query: str | None = None
    idempotency_key: str | None = None
    timeout_seconds: float = 30.0
    cancelled: bool = False
    approval_request_id: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)


class InvocationError(BaseModel):
    code: str
    message: str
    retryable: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class InvocationResult(BaseModel):
    contract_version: str = INVOCATION_CONTRACT_VERSION
    invocation_id: str
    turn_id: str | None = None
    origin: InvocationOrigin
    capability_id: str
    status: InvocationStatus
    exit_code: int
    output: dict[str, Any] = Field(default_factory=dict)
    error: InvocationError | None = None
    governance_outcome: dict[str, Any] = Field(default_factory=dict)
    verification_outcome: dict[str, Any] = Field(default_factory=dict)
    context_diagnostics: dict[str, Any] = Field(default_factory=dict)
    result_digest: str = ""
    redacted: bool = True
    idempotent_replay: bool = False
    execution_mode_used: str = "NONE"
    sandbox_evidence: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str = ""
    bus_events: list[dict[str, Any]] = Field(default_factory=list)
    watch_observations: list[dict[str, Any]] = Field(default_factory=list)
    watch_anomalies: list[str] = Field(default_factory=list)


class CapabilitySpec(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    capability_id: str
    version: str = "1.0"
    description: str = ""
    risk_level: str = "LOW"  # LOW | MEDIUM | HIGH | CRITICAL
    requires_human_approval: bool = False
    allow_unauthenticated: bool = False
    required_params: list[str] = Field(default_factory=list)
    timeout_seconds: float = 30.0
    supports_cancellation: bool = True
    execution_mode: str = "HOST"  # HOST | SANDBOX_REQUIRED | SANDBOX_GRADLE
    handler: Callable[[InvocationRequest, dict[str, Any]], dict[str, Any]] | None = None
    sandbox_source_builder: Callable[[InvocationRequest], str] | None = None
    gradle_args_builder: Callable[[InvocationRequest], list[str]] | None = None


class CapabilityRegistry:
    """Explicit capability-discovery and dispatch registry (never auto-grants privilege)."""

    def __init__(self) -> None:
        self._caps: dict[str, CapabilitySpec] = {}

    def register(self, spec: CapabilitySpec) -> None:
        self._caps[spec.capability_id] = spec

    def get(self, capability_id: str) -> CapabilitySpec | None:
        return self._caps.get(capability_id)

    def list_capabilities(self) -> list[dict[str, Any]]:
        return [
            {
                "capability_id": c.capability_id,
                "version": c.version,
                "risk_level": c.risk_level,
                "requires_human_approval": c.requires_human_approval,
                "required_params": list(c.required_params),
            }
            for c in sorted(self._caps.values(), key=lambda x: x.capability_id)
        ]


_PATH_KEYS = {"file_path", "path", "target_path", "workspace_path", "destination", "src_path", "dst_path"}


def _check_path_params(obj: Any, workspace_root: Path) -> str | None:
    if isinstance(obj, dict):
        for key, val in obj.items():
            if key in _PATH_KEYS and val is not None:
                try:
                    resolve_confined_path(val, workspace_root)
                except PathConfinementError as exc:
                    return f"Path confinement rejected in '{key}': {exc}"
            nested_err = _check_path_params(val, workspace_root)
            if nested_err is not None:
                return nested_err
    elif isinstance(obj, list):
        for item in obj:
            nested_err = _check_path_params(item, workspace_root)
            if nested_err is not None:
                return nested_err
    return None


def _digest_dict(data: dict[str, Any]) -> str:
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


