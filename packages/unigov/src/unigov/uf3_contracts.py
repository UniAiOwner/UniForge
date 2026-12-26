"""UniForge 3.0 Core Governance Contracts & Fail-Closed Task Lifecycle FSM (`unigov.uf3_contracts`).

Zero cross-pillar imports: relies exclusively on Python stdlib and Pydantic so
UniGov's strict DAG and static coupling gate (<= 4 cross-pillar imports) is
never impacted.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, FrozenSet, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field, field_validator


class TaskState(str, Enum):
    """Canonical 17-state UniForge 3.0 task lifecycle FSM."""

    CREATED = "CREATED"
    UNDERSTANDING = "UNDERSTANDING"
    ANALYSIS = "ANALYSIS"
    PLANNING = "PLANNING"
    AWAITING_AUTHORIZATION = "AWAITING_AUTHORIZATION"
    AUTHORIZED = "AUTHORIZED"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    AWAITING_ACCEPTANCE = "AWAITING_ACCEPTANCE"
    COMPLETED = "COMPLETED"

    # Exception, blocking, recovery, and terminal states
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
    ROLLED_BACK = "ROLLED_BACK"
    EXPIRED = "EXPIRED"


TERMINAL_STATES: FrozenSet[TaskState] = frozenset(
    {
        TaskState.COMPLETED,
        TaskState.REJECTED,
        TaskState.CANCELLED,
        TaskState.ROLLED_BACK,
        TaskState.EXPIRED,
    }
)

# Fail-closed transition table: any edge not explicitly listed is forbidden.
ALLOWED_TRANSITIONS: Dict[TaskState, FrozenSet[TaskState]] = {
    TaskState.CREATED: frozenset(
        {
            TaskState.UNDERSTANDING,
            TaskState.BLOCKED,
            TaskState.CANCELLED,
            TaskState.EXPIRED,
        }
    ),
    TaskState.UNDERSTANDING: frozenset(
        {
            TaskState.ANALYSIS,
            TaskState.BLOCKED,
            TaskState.FAILED,
            TaskState.CANCELLED,
            TaskState.EXPIRED,
        }
    ),
    TaskState.ANALYSIS: frozenset(
        {
            TaskState.PLANNING,
            TaskState.BLOCKED,
            TaskState.FAILED,
            TaskState.CANCELLED,
            TaskState.EXPIRED,
        }
    ),
    TaskState.PLANNING: frozenset(
        {
            TaskState.AWAITING_AUTHORIZATION,
            TaskState.BLOCKED,
            TaskState.FAILED,
            TaskState.CANCELLED,
            TaskState.EXPIRED,
        }
    ),
    TaskState.AWAITING_AUTHORIZATION: frozenset(
        {
            TaskState.AUTHORIZED,
            TaskState.REJECTED,
            TaskState.BLOCKED,
            TaskState.CANCELLED,
            TaskState.EXPIRED,
        }
    ),
    TaskState.AUTHORIZED: frozenset(
        {
            TaskState.EXECUTING,
            TaskState.BLOCKED,
            TaskState.CANCELLED,
            TaskState.EXPIRED,
        }
    ),
    TaskState.EXECUTING: frozenset(
        {
            TaskState.VERIFYING,
            TaskState.BLOCKED,
            TaskState.FAILED,
            TaskState.RECOVERY_REQUIRED,
            TaskState.CANCELLED,
            TaskState.EXPIRED,
        }
    ),
    # Critical invariant: VERIFYING can NEVER transition directly to COMPLETED.
    # Technical verification must pass into AWAITING_ACCEPTANCE for human sign-off.
    TaskState.VERIFYING: frozenset(
        {
            TaskState.AWAITING_ACCEPTANCE,
            TaskState.FAILED,
            TaskState.RECOVERY_REQUIRED,
            TaskState.BLOCKED,
            TaskState.CANCELLED,
        }
    ),
    TaskState.AWAITING_ACCEPTANCE: frozenset(
        {
            TaskState.COMPLETED,
            TaskState.REJECTED,
            TaskState.RECOVERY_REQUIRED,
            TaskState.ROLLED_BACK,
            TaskState.CANCELLED,
            TaskState.EXPIRED,
        }
    ),
    TaskState.BLOCKED: frozenset(
        {
            TaskState.UNDERSTANDING,
            TaskState.ANALYSIS,
            TaskState.PLANNING,
            TaskState.AWAITING_AUTHORIZATION,
            TaskState.AUTHORIZED,
            TaskState.EXECUTING,
            TaskState.VERIFYING,
            TaskState.CANCELLED,
            TaskState.EXPIRED,
        }
    ),
    TaskState.FAILED: frozenset(
        {
            TaskState.RECOVERY_REQUIRED,
            TaskState.ROLLED_BACK,
            TaskState.PLANNING,
            TaskState.EXECUTING,
            TaskState.CANCELLED,
        }
    ),
    TaskState.RECOVERY_REQUIRED: frozenset(
        {
            TaskState.ROLLED_BACK,
            TaskState.PLANNING,
            TaskState.EXECUTING,
            TaskState.FAILED,
            TaskState.CANCELLED,
        }
    ),
    TaskState.COMPLETED: frozenset(),
    TaskState.REJECTED: frozenset(),
    TaskState.CANCELLED: frozenset(),
    TaskState.ROLLED_BACK: frozenset(),
    TaskState.EXPIRED: frozenset(),
}


class IllegalLifecycleTransitionError(ValueError):
    """Raised when a TaskLifecycleMachine transition violates fail-closed FSM rules."""


class TransitionRecord(BaseModel):
    """Immutable audit record of a single lifecycle transition."""

    from_state: TaskState
    to_state: TaskState
    actor: str
    reason: str = ""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TaskLifecycleMachine:
    """Fail-closed state machine governing UniForge 3.0 task execution and acceptance."""

    def __init__(self, initial_state: TaskState = TaskState.CREATED) -> None:
        self._state: TaskState = initial_state
        self._history: List[TransitionRecord] = []

    @property
    def state(self) -> TaskState:
        return self._state

    @property
    def history(self) -> Tuple[TransitionRecord, ...]:
        return tuple(self._history)

    @property
    def is_terminal(self) -> bool:
        return self._state in TERMINAL_STATES

    def _guard_reason(
        self,
        to_state: TaskState,
        *,
        verification_passed: Optional[bool] = None,
        authorization_granted: Optional[bool] = None,
        acceptance_granted: Optional[bool] = None,
    ) -> Optional[str]:
        if to_state not in ALLOWED_TRANSITIONS.get(self._state, frozenset()):
            return (
                f"Illegal transition {self._state.value} -> {to_state.value}: "
                "edge not permitted by TaskState FSM."
            )

        if self._state == TaskState.AWAITING_AUTHORIZATION and to_state == TaskState.AUTHORIZED:
            if authorization_granted is not True:
                return "Authorization gate requires authorization_granted=True."

        if self._state == TaskState.VERIFYING and to_state == TaskState.AWAITING_ACCEPTANCE:
            if verification_passed is not True:
                return (
                    "Verification gate failed closed: cannot enter AWAITING_ACCEPTANCE "
                    "without verification_passed=True."
                )

        if self._state == TaskState.AWAITING_ACCEPTANCE and to_state == TaskState.COMPLETED:
            if acceptance_granted is not True:
                return (
                    "Human acceptance is distinct from technical verification: "
                    "cannot transition to COMPLETED without acceptance_granted=True."
                )

        return None

    def can_transition(
        self,
        to_state: TaskState,
        *,
        verification_passed: Optional[bool] = None,
        authorization_granted: Optional[bool] = None,
        acceptance_granted: Optional[bool] = None,
    ) -> bool:
        return (
            self._guard_reason(
                to_state,
                verification_passed=verification_passed,
                authorization_granted=authorization_granted,
                acceptance_granted=acceptance_granted,
            )
            is None
        )

    def transition(
        self,
        to_state: TaskState,
        *,
        actor: str = "system",
        reason: str = "",
        verification_passed: Optional[bool] = None,
        authorization_granted: Optional[bool] = None,
        acceptance_granted: Optional[bool] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TaskState:
        err = self._guard_reason(
            to_state,
            verification_passed=verification_passed,
            authorization_granted=authorization_granted,
            acceptance_granted=acceptance_granted,
        )
        if err is not None:
            raise IllegalLifecycleTransitionError(err)

        record = TransitionRecord(
            from_state=self._state,
            to_state=to_state,
            actor=actor.strip() or "system",
            reason=reason,
            metadata=dict(metadata or {}),
        )
        self._state = to_state
        self._history.append(record)
        return self._state


def _require_non_empty(value: str, field_name: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must be a non-empty string.")
    return stripped


class TaskContract(BaseModel):
    """Canonical contract defining a governed unit of work."""

    task_id: str
    title: str
    objective: str
    owner: str
    revision_id: str
    state: TaskState = TaskState.CREATED
    acceptance_criteria: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)
    target_paths: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: Optional[datetime] = None

    @field_validator("task_id", "title", "objective", "owner", "revision_id")
    @classmethod
    def _validate_required_strings(cls, value: str, info: Any) -> str:
        return _require_non_empty(value, info.field_name)


class PlanContract(BaseModel):
    """Canonical execution plan bound to a TaskContract and revision."""

    plan_id: str
    task_id: str
    revision_id: str
    steps: List[str] = Field(..., min_length=1)
    target_files: List[str] = Field(default_factory=list)
    verification_commands: List[str] = Field(default_factory=list)
    rollback_plan: str
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    requires_human_authorization: bool = True
    approved_by: Optional[str] = None

    @field_validator("plan_id", "task_id", "revision_id", "rollback_plan")
    @classmethod
    def _validate_plan_strings(cls, value: str, info: Any) -> str:
        return _require_non_empty(value, info.field_name)


class EvidenceContract(BaseModel):
    """Canonical evidence payload exchanged across verification and governance."""

    evidence_id: str
    task_id: str
    revision_id: str
    kind: Literal["OBSERVATION", "INFERENCE", "ASSERTION", "INDEPENDENTLY_VERIFIED"]
    source: str
    summary: str
    artifact_digest: Optional[str] = None
    collected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    ttl_seconds: int = Field(default=3600, gt=0)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("evidence_id", "task_id", "revision_id", "source", "summary")
    @classmethod
    def _validate_evidence_strings(cls, value: str, info: Any) -> str:
        return _require_non_empty(value, info.field_name)


class IntegrationContractId(str, Enum):
    """Six canonical cross-pillar integration contracts (IC-01..IC-06)."""

    IC_01 = "IC-01"
    IC_02 = "IC-02"
    IC_03 = "IC-03"
    IC_04 = "IC-04"
    IC_05 = "IC-05"
    IC_06 = "IC-06"


class IntegrationContract(BaseModel):
    """Formal boundary specification between UniForge 3.0 pillars."""

    contract_id: IntegrationContractId
    name: str
    source_pillar: str
    target_pillar: str
    invariant: str
    fail_closed: bool = True
    advisory_only: bool = False
    required_fields: List[str] = Field(default_factory=list)


CANONICAL_INTEGRATION_CONTRACTS: Dict[IntegrationContractId, IntegrationContract] = {
    IntegrationContractId.IC_01: IntegrationContract(
        contract_id=IntegrationContractId.IC_01,
        name="Task Intake & Understanding",
        source_pillar="unigov",
        target_pillar="unimemory",
        invariant="Every task must bind a non-empty revision_id and objective before analysis.",
        fail_closed=True,
        advisory_only=False,
        required_fields=["task_id", "objective", "revision_id"],
    ),
    IntegrationContractId.IC_02: IntegrationContract(
        contract_id=IntegrationContractId.IC_02,
        name="Deliberation Advisory Record",
        source_pillar="councils",
        target_pillar="unigov",
        invariant="Council outputs preserve alternatives, trade-offs, dissent, and remain advisory_only=True.",
        fail_closed=True,
        advisory_only=True,
        required_fields=["decision_id", "task_id", "advisory_only", "evidence_citations"],
    ),
    IntegrationContractId.IC_03: IntegrationContract(
        contract_id=IntegrationContractId.IC_03,
        name="Authorization & Execution Boundary",
        source_pillar="unigov",
        target_pillar="uniexec",
        invariant="Execution is forbidden until PlanContract passes AWAITING_AUTHORIZATION -> AUTHORIZED.",
        fail_closed=True,
        advisory_only=False,
        required_fields=["task_id", "plan_id", "revision_id", "approved_by"],
    ),
    IntegrationContractId.IC_04: IntegrationContract(
        contract_id=IntegrationContractId.IC_04,
        name="Independent Verification & Evidence Gate",
        source_pillar="uniexec",
        target_pillar="univerify",
        invariant="Assertions alone cannot pass; fresh evidence bound to revision_id is mandatory.",
        fail_closed=True,
        advisory_only=False,
        required_fields=["evidence_id", "kind", "revision_id", "collected_at"],
    ),
    IntegrationContractId.IC_05: IntegrationContract(
        contract_id=IntegrationContractId.IC_05,
        name="Human Acceptance & Completion",
        source_pillar="univerify",
        target_pillar="unigov",
        invariant="Technical verification transitions to AWAITING_ACCEPTANCE; COMPLETED requires explicit human acceptance.",
        fail_closed=True,
        advisory_only=False,
        required_fields=["task_id", "verification_passed", "acceptance_granted"],
    ),
    IntegrationContractId.IC_06: IntegrationContract(
        contract_id=IntegrationContractId.IC_06,
        name="Recovery, Rollback & Audit Trail",
        source_pillar="unigov",
        target_pillar="unibus",
        invariant="Failures or rejected acceptances must transition through RECOVERY_REQUIRED or ROLLED_BACK with audit history.",
        fail_closed=True,
        advisory_only=False,
        required_fields=["task_id", "from_state", "to_state", "reason"],
    ),
}


def get_integration_contract(contract_id: IntegrationContractId | str) -> IntegrationContract:
    """Resolve a canonical integration contract by enum or string ID (IC-01..IC-06)."""
    cid = IntegrationContractId(contract_id)
    return CANONICAL_INTEGRATION_CONTRACTS[cid]


def validate_integration_payload(
    contract_id: IntegrationContractId | str,
    payload: Dict[str, Any],
) -> Tuple[bool, List[str]]:
    """Fail-closed validation of a cross-pillar payload against IC-01..IC-06."""
    contract = get_integration_contract(contract_id)
    errors: List[str] = []
    for field_name in contract.required_fields:
        val = payload.get(field_name)
        if val is None or (isinstance(val, str) and not val.strip()):
            errors.append(f"{contract.contract_id.value}: missing required field '{field_name}'.")
    if contract.advisory_only and payload.get("advisory_only") is not True:
        errors.append(f"{contract.contract_id.value}: advisory_only must be True.")
    return (len(errors) == 0), errors
