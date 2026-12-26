"""Base organ adapter and JSON-safe conversion helpers for UniGov cognitive organs."""

from __future__ import annotations

import time
from dataclasses import asdict, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from unigov.organ_contracts import (
    OrganInvocationEnvelope,
    OrganRegistrationSpec,
    OrganResponseEnvelope,
    OrganResponseStatus,
)
from unigov.path_confinement import (
    PathConfinementError,
    get_root_identity,
    resolve_confined_path,
)


def _to_json_safe(value: Any) -> Any:
    """Convert dataclasses, Enums, Paths, and nested structures to JSON-safe types."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if is_dataclass(value) and not isinstance(value, type):
        return _to_json_safe(asdict(value))
    if isinstance(value, dict):
        return {str(k): _to_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_json_safe(v) for v in value]
    return str(value)


class BaseOrganAdapter:
    """Shared lifecycle, confinement, and error-envelope helper for all 5 organs."""

    def __init__(self, workspace_root: Path | str, spec: OrganRegistrationSpec) -> None:
        self._workspace_root = Path(workspace_root).resolve()
        self._root_identity = get_root_identity(self._workspace_root)
        self._spec = spec
        self._initialized = False

    @property
    def spec(self) -> OrganRegistrationSpec:
        return self._spec

    def initialize(self) -> None:
        self._initialized = True

    def shutdown(self) -> None:
        self._initialized = False

    def health_check(self) -> dict[str, Any]:
        return {
            "organ_id": self._spec.organ_id,
            "initialized": self._initialized,
            "workspace_root": str(self._workspace_root),
        }

    def _confine_target(self, raw_path: str | None, *, allow_internal: bool = False) -> Path:
        if not raw_path:
            return self._workspace_root
        return resolve_confined_path(
            raw_path,
            self._workspace_root,
            allow_internal=allow_internal,
            require_exists=False,
            reject_hardlinks=True,
            expected_root_identity=self._root_identity,
        )

    def _reject(
        self,
        envelope: OrganInvocationEnvelope,
        *,
        status: OrganResponseStatus,
        error_code: str,
        error_message: str,
        started_ns: int,
    ) -> OrganResponseEnvelope:
        return OrganResponseEnvelope(
            organ_id=self._spec.organ_id,
            capability=envelope.capability,
            status=status,
            correlation_id=envelope.correlation_id,
            idempotency_key=envelope.idempotency_key,
            task_id=envelope.task_id,
            task_revision=envelope.task_revision,
            data={},
            error_code=error_code,
            error_message=error_message,
            duration_ms=(time.monotonic_ns() - started_ns) / 1_000_000.0,
        )

    def invoke(self, envelope: OrganInvocationEnvelope) -> OrganResponseEnvelope:
        started_ns = time.monotonic_ns()
        supported = {c.capability_id for c in self._spec.capabilities}
        if envelope.capability not in supported:
            return self._reject(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="UNSUPPORTED_CAPABILITY",
                error_message=f"Capability '{envelope.capability}' is not supported by '{self._spec.organ_id}'",
                started_ns=started_ns,
            )
        try:
            return self._execute(envelope, started_ns)
        except PathConfinementError as exc:
            return self._reject(
                envelope,
                status=OrganResponseStatus.REJECTED,
                error_code="PATH_CONFINEMENT_VIOLATION",
                error_message=str(exc),
                started_ns=started_ns,
            )
        except Exception as exc:  # fail-closed organ boundary; returns FAILED envelope
            return self._reject(
                envelope,
                status=OrganResponseStatus.FAILED,
                error_code="ORGAN_EXECUTION_ERROR",
                error_message=f"{type(exc).__name__}: {exc}",
                started_ns=started_ns,
            )

    def _execute(
        self, envelope: OrganInvocationEnvelope, started_ns: int
    ) -> OrganResponseEnvelope:
        raise NotImplementedError
