"""Data models, status transitions, and secret-redaction helpers for AgentTurnLedger."""

from __future__ import annotations

import hashlib
import json
import re
from enum import Enum
from typing import Any, Dict

from univerify.redaction import redact_secrets as _canonical_redact_secrets

TURN_LEDGER_SCHEMA_VERSION = 1
GENESIS_HASH = "0" * 64
MAX_EVENT_PAYLOAD_BYTES = 65536

_SENSITIVE_KEY_RE = re.compile(
    r"(password|passphrase|private_key|secret|token|api_key|auth_token|credential_pem)",
    re.IGNORECASE,
)


class TurnLedgerError(ValueError):
    """Raised on invalid turn transitions, path confinement violations, or corrupt ledger data."""


class TurnStatus(str, Enum):
    RUNNING = "RUNNING"
    AUTHORIZATION_PENDING = "AUTHORIZATION_PENDING"
    INTERRUPTED = "INTERRUPTED"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class EventType(str, Enum):
    DECISION = "DECISION"
    TOOL_CALL = "TOOL_CALL"
    FILE_CHANGE = "FILE_CHANGE"
    TEST_RUN = "TEST_RUN"
    GOVERNANCE_REF = "GOVERNANCE_REF"
    STATUS_CHANGE = "STATUS_CHANGE"
    RECOVERY = "RECOVERY"


VALID_TRANSITIONS: Dict[TurnStatus, frozenset[TurnStatus]] = {
    TurnStatus.RUNNING: frozenset(
        {
            TurnStatus.AUTHORIZATION_PENDING,
            TurnStatus.INTERRUPTED,
            TurnStatus.RECOVERY_REQUIRED,
            TurnStatus.COMPLETED,
            TurnStatus.FAILED,
        }
    ),
    TurnStatus.AUTHORIZATION_PENDING: frozenset(
        {
            TurnStatus.RUNNING,
            TurnStatus.INTERRUPTED,
            TurnStatus.RECOVERY_REQUIRED,
            TurnStatus.COMPLETED,
            TurnStatus.FAILED,
        }
    ),
    TurnStatus.INTERRUPTED: frozenset(
        {
            TurnStatus.RUNNING,
            TurnStatus.RECOVERY_REQUIRED,
            TurnStatus.FAILED,
        }
    ),
    TurnStatus.RECOVERY_REQUIRED: frozenset(
        {
            TurnStatus.RUNNING,
            TurnStatus.FAILED,
        }
    ),
    TurnStatus.COMPLETED: frozenset(),
    TurnStatus.FAILED: frozenset(),
}


def redact_secrets(obj: Any) -> Any:
    """Recursively redact sensitive keys and secret-bearing string patterns before persistence."""
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            key_str = str(k)
            if _SENSITIVE_KEY_RE.search(key_str):
                cleaned[key_str] = "[REDACTED]"
            else:
                cleaned[key_str] = redact_secrets(v)
        return cleaned
    if isinstance(obj, list):
        return [redact_secrets(item) for item in obj]
    if isinstance(obj, tuple):
        return [redact_secrets(item) for item in obj]
    if isinstance(obj, str):
        return _canonical_redact_secrets(obj)
    return obj


def canonical_json(payload: Dict[str, Any]) -> str:
    """Serialize payload dictionary to deterministic canonical JSON."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_event_hash(
    prev_hash: str,
    event_id: str,
    turn_id: str,
    event_type: str,
    payload_json: str,
) -> str:
    """Compute SHA-256 hash chain digest for a ledger event."""
    raw = f"{prev_hash}|{event_id}|{turn_id}|{event_type}|{payload_json}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


__all__ = [
    "EventType",
    "GENESIS_HASH",
    "MAX_EVENT_PAYLOAD_BYTES",
    "TURN_LEDGER_SCHEMA_VERSION",
    "TurnLedgerError",
    "TurnStatus",
    "VALID_TRANSITIONS",
    "canonical_json",
    "compute_event_hash",
    "redact_secrets",
]
