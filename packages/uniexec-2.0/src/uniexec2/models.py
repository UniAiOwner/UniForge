"""Typed, immutable contracts shared by the UniExec 2.0 core."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ExecutionStatus(StrEnum):
    SUCCESS = "SUCCESS"
    BLOCKED = "BLOCKED"
    ERROR = "ERROR"
    TIMEOUT = "TIMEOUT"


@dataclass(frozen=True, slots=True)
class ExecutionRequest:
    """A request to execute untrusted source under an explicit identity and scope."""

    source: str
    actor_id: str
    task_id: str
    requested_capabilities: frozenset[str] = frozenset()
    timeout_seconds: float = 5.0
    max_source_bytes: int = 256_000
    metadata: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    status: ExecutionStatus
    task_id: str
    decision_id: str | None = None
    stdout: str = ""
    stderr: str = ""
    value: Any = None
    error_code: str | None = None
    error_message: str | None = None
    duration_ms: float = 0.0


@dataclass(frozen=True, slots=True)
class AuditRecord:
    event_id: str
    task_id: str
    actor_id: str
    event_type: str
    policy_version: str
    decision_id: str | None
    outcome: str
    details: Mapping[str, str] = field(default_factory=dict)