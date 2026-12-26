"""UOD-03: AI-Native Reversible Action Lifecycle, Consent, Rollback & Audit."""

from __future__ import annotations

import copy
import hashlib
import json
import threading
from collections.abc import Callable
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
)

ActionLifecycleState = Literal[
    "INPUT_CAPTURED",
    "CONTEXT_ACQUIRED",
    "AI_SUGGESTED",
    "AWAITING_APPROVAL",
    "EXECUTING",
    "EXECUTED",
    "REVERTED",
    "REJECTED",
    "FAILED",
    "ROLLBACK_PENDING",
    "ROLLBACK_FAILED",
    "EXPIRED",
    "CANCELLED",
]

RollbackStrategyKind = Literal["immutable_snapshot", "compensating_tx", "non_reversible"]

_SENSITIVE_KEYS = {"password", "secret", "token", "access_token", "api_key", "clipboard_raw", "pin"}


def _state_digest(state: dict[str, Any]) -> str:
    encoded = json.dumps(state, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _redact_sensitive(payload: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for k, v in payload.items():
        if k.lower() in _SENSITIVE_KEYS:
            cleaned[k] = "[REDACTED]"
        elif isinstance(v, dict):
            cleaned[k] = _redact_sensitive(v)
        else:
            cleaned[k] = v
    return cleaned


class ActionApprovalContract(BaseModel):
    """Cryptographically bound user consent & scope contract."""

    model_config = ConfigDict(extra="forbid")

    action_id: StrictStr
    operation: StrictStr
    permission_scope: StrictStr
    payload_digest: StrictStr
    nonce: StrictStr = Field(min_length=8)
    expires_at_ms: StrictInt = Field(gt=0)
    consent_granted: StrictBool = False


class ActionAuditEntry(BaseModel):
    """Append-only, PII-redacted audit record for every governed action."""

    model_config = ConfigDict(extra="forbid")

    action_id: StrictStr
    action_type: StrictStr
    timestamp_ms: StrictInt
    approval_status: StrictStr
    permission_scope: StrictStr
    execution_status: ActionLifecycleState
    pre_state_digest: StrictStr
    post_state_digest: StrictStr = ""
    recovery_strategy: RollbackStrategyKind
    rollback_status: StrictStr = "NOT_NEEDED"
    failure_reason: StrictStr = ""


class ReversibleActionRecord(BaseModel):
    """In-flight or completed governed action record."""

    model_config = ConfigDict(extra="forbid")

    action_id: StrictStr
    operation: StrictStr
    required_scope: StrictStr
    payload: dict[str, Any]
    recovery_strategy: RollbackStrategyKind
    state: ActionLifecycleState = "AWAITING_APPROVAL"
    pre_state_snapshot: dict[str, Any] | None = None
    pre_state_digest: StrictStr = ""
    post_state_digest: StrictStr = ""


class ReversibleActionEngine:
    """Fail-closed consent, idempotent execution, genuine rollback, and audit engine."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._consumed_nonces: set[str] = set()
        self._executed_idempotency_keys: set[str] = set()
        self._records: dict[str, ReversibleActionRecord] = {}
        self._audit_log: list[ActionAuditEntry] = []

    @property
    def audit_log(self) -> list[ActionAuditEntry]:
        return list(self._audit_log)

    def create_approval(
        self,
        action_id: str,
        operation: str,
        permission_scope: str,
        payload: dict[str, Any],
        nonce: str,
        expires_at_ms: int,
        consent_granted: bool,
    ) -> ActionApprovalContract:
        return ActionApprovalContract(
            action_id=action_id,
            operation=operation,
            permission_scope=permission_scope,
            payload_digest=_state_digest(_redact_sensitive(payload)),
            nonce=nonce,
            expires_at_ms=expires_at_ms,
            consent_granted=consent_granted,
        )

    def _validate_approval(
        self,
        record: ReversibleActionRecord,
        approval: ActionApprovalContract | None,
        now_ms: int,
    ) -> None:
        if approval is None or not approval.consent_granted:
            raise PermissionError("Explicit user consent is required before execution.")
        if now_ms > approval.expires_at_ms:
            record.state = "EXPIRED"
            raise PermissionError("Approval token has expired.")
        if approval.nonce in self._consumed_nonces:
            raise PermissionError("Approval nonce replay detected.")
        if approval.action_id != record.action_id or approval.operation != record.operation:
            raise PermissionError("Approval does not match action_id or operation.")
        if approval.permission_scope != record.required_scope:
            raise PermissionError("Permission scope mismatch or escalation rejected.")
        if approval.payload_digest != _state_digest(_redact_sensitive(record.payload)):
            raise PermissionError("Action payload modified after user approval.")

    def execute(
        self,
        action_id: str,
        operation: str,
        required_scope: str,
        payload: dict[str, Any],
        target_state: dict[str, Any],
        mutator: Callable[[dict[str, Any]], dict[str, Any]],
        approval: ActionApprovalContract | None,
        now_ms: int,
        recovery_strategy: RollbackStrategyKind = "immutable_snapshot",
        idempotency_key: str | None = None,
        audit_writer: Callable[[ActionAuditEntry], None] | None = None,
    ) -> ReversibleActionRecord:
        with self._lock:
            if idempotency_key and idempotency_key in self._executed_idempotency_keys:
                raise ValueError(f"Duplicate execution blocked for idempotency_key={idempotency_key}")

            safe_payload = _redact_sensitive(payload)
            snapshot = copy.deepcopy(target_state) if recovery_strategy != "non_reversible" else None
            pre_digest = _state_digest(target_state)
            record = ReversibleActionRecord(
                action_id=action_id,
                operation=operation,
                required_scope=required_scope,
                payload=safe_payload,
                recovery_strategy=recovery_strategy,
                pre_state_snapshot=snapshot,
                pre_state_digest=pre_digest,
            )
            self._validate_approval(record, approval, now_ms)
            assert approval is not None
            self._consumed_nonces.add(approval.nonce)
            if idempotency_key:
                self._executed_idempotency_keys.add(idempotency_key)

            record.state = "EXECUTING"
            failure_reason = ""
            rollback_status = "NOT_NEEDED"
            try:
                updated = mutator(target_state)
                target_state.clear()
                target_state.update(updated)
                record.post_state_digest = _state_digest(target_state)
                record.state = "EXECUTED"
            except (RuntimeError, ValueError, TypeError, KeyError, OSError) as exc:
                failure_reason = str(exc)
                record.state = "ROLLBACK_PENDING"
                rollback_status = self._restore_snapshot(record, target_state)

            self._records[action_id] = record
            entry = ActionAuditEntry(
                action_id=action_id,
                action_type=operation,
                timestamp_ms=now_ms,
                approval_status="GRANTED",
                permission_scope=required_scope,
                execution_status=record.state,
                pre_state_digest=pre_digest,
                post_state_digest=record.post_state_digest,
                recovery_strategy=recovery_strategy,
                rollback_status=rollback_status,
                failure_reason=failure_reason,
            )
            if audit_writer is not None:
                audit_writer(entry)
            self._audit_log.append(entry)
            return record

    def _restore_snapshot(self, record: ReversibleActionRecord, target_state: dict[str, Any]) -> str:
        if record.recovery_strategy == "non_reversible" or record.pre_state_snapshot is None:
            record.state = "ROLLBACK_FAILED"
            return "UNAVAILABLE_NON_REVERSIBLE"
        restored = copy.deepcopy(record.pre_state_snapshot)
        if _state_digest(restored) != record.pre_state_digest:
            record.state = "ROLLBACK_FAILED"
            return "DIGEST_MISMATCH"
        target_state.clear()
        target_state.update(restored)
        record.post_state_digest = _state_digest(target_state)
        record.state = "REVERTED"
        return "RESTORED_VERIFIED"

    def undo(
        self,
        action_id: str,
        target_state: dict[str, Any],
        approval: ActionApprovalContract | None,
        now_ms: int,
        compensator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    ) -> ReversibleActionRecord:
        with self._lock:
            record = self._records.get(action_id)
            if record is None:
                raise KeyError(f"Unknown action_id: {action_id}")
            if approval is None or not approval.consent_granted or approval.action_id != action_id:
                raise PermissionError("Explicit authorized consent required for undo.")
            if now_ms > approval.expires_at_ms:
                raise PermissionError("Undo approval expired.")
            if record.recovery_strategy == "non_reversible":
                record.state = "ROLLBACK_FAILED"
                return record
            if record.recovery_strategy == "compensating_tx":
                if compensator is None:
                    record.state = "ROLLBACK_FAILED"
                    return record
                try:
                    comp_state = compensator(target_state)
                except (RuntimeError, ValueError, TypeError, KeyError, OSError):
                    record.state = "ROLLBACK_FAILED"
                    return record
                if _state_digest(comp_state) != record.pre_state_digest:
                    record.state = "ROLLBACK_FAILED"
                    return record
                target_state.clear()
                target_state.update(comp_state)
                record.post_state_digest = _state_digest(target_state)
                record.state = "REVERTED"
                return record
            self._restore_snapshot(record, target_state)
            return record
