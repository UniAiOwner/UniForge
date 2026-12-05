"""Execution backend contract. No insecure subprocess fallback is provided."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from uniexec2.models import ExecutionRequest


@dataclass(frozen=True, slots=True)
class BackendResult:
    stdout: str = ""
    stderr: str = ""
    value: object | None = None
    duration_ms: float = 0.0


class ExecutionBackend(Protocol):
    """A backend must enforce OS isolation and resource limits before use."""

    @property
    def security_profile(self) -> str: ...

    def execute(self, request: ExecutionRequest) -> BackendResult: ...