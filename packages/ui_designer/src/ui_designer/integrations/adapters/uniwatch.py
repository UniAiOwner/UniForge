"""P6-WS10: UniWatch read-only drift & invariant monitoring adapter."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ui_designer.integrations.adapters._base import BasePillarAdapter, module_available, resolve_pillar_symbol
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode


class UniWatchAdapter(BasePillarAdapter):
    """Wraps uniwatch.audit_file without mutating any production artifacts."""

    pillar_id = "uniwatch"
    adapter_id = "uniwatch-drift-adapter"
    supported_operations = ("audit_file", "check_drift")
    required_permissions = ("watch.read",)

    def capability(self) -> IntegrationCapability:
        avail = module_available("uniwatch")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=["Monitoring is read-only; drift alerts never mutate artifacts automatically."],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        fp = request.payload.get("file_path")
        if not fp or not Path(str(fp)).is_file():
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, f"Target file does not exist: {fp}")
        target = Path(str(fp)).resolve()
        source_hash = hashlib.sha256(target.read_bytes()).hexdigest()[:16]

        if request.operation == "check_drift":
            expected_hash = str(request.payload.get("expected_hash", "")).strip()
            drifted = bool(expected_hash and expected_hash != source_hash)
            return self._ok(
                request,
                result={
                    "file_path": str(target),
                    "source_hash": source_hash,
                    "expected_hash": expected_hash or None,
                    "drifted": drifted,
                    "mutated": False,
                },
                evidence_refs=[f"uniwatch:hash:{source_hash}"],
            )

        try:
            audit_file = resolve_pillar_symbol("uniwatch", "audit_file")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"UniWatch unavailable: {exc}")

        res = audit_file(target)
        passed = bool(getattr(res, "passed", True))
        return self._ok(
            request,
            result={
                "file_path": str(target),
                "source_hash": source_hash,
                "passed": passed,
                "mutated": False,
                "details": str(getattr(res, "summary", res)),
            },
            evidence_refs=[f"uniwatch:audit:{source_hash}"],
        )
