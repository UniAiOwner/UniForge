"""P6-WS07: UniVerify formal/static invariant adapter."""

from __future__ import annotations

from pathlib import Path

from ui_designer.integrations.adapters._base import BasePillarAdapter, module_available, resolve_pillar_symbol
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode


class UniVerifyAdapter(BasePillarAdapter):
    """Translates UI/UDC/compiler claims into univerify.Gatekeeper checks."""

    pillar_id = "univerify"
    adapter_id = "univerify-invariant-adapter"
    supported_operations = ("verify_code", "verify_file", "verify_bounds")
    required_permissions = ("verify.read", "verify.execute")

    def capability(self) -> IntegrationCapability:
        avail = module_available("univerify")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=["Formal Z3/Gatekeeper covers Python/bounds invariants; Kotlin runtime remains UNVERIFIED."],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        try:
            Gatekeeper = resolve_pillar_symbol("univerify", "Gatekeeper")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"UniVerify unavailable: {exc}")

        gk = Gatekeeper()
        op = request.operation
        if op == "verify_bounds":
            try:
                buf = int(request.payload["buffer_size"])
                mn = int(request.payload["min_index"])
                mx = int(request.payload["max_index"])
            except (KeyError, TypeError, ValueError) as exc:
                return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, f"Invalid bounds payload: {exc}")
            res = gk.verify_bounds_safety(buf, mn, mx)
            passed = bool(getattr(res, "is_passed", False))
            if not passed:
                return self._error(
                    request,
                    IntegrationErrorCode.VERIFICATION_FAILED,
                    f"UniVerify bounds invariant failed: {getattr(res, 'blockers', res)}",
                    result={"passed": False, "verdict": getattr(res, "overall_verdict", "REJECTED")},
                )
            return self._ok(
                request,
                result={"passed": True, "invariant_id": "UV-BOUNDS-001", "verdict": getattr(res, "overall_verdict", "RATIFIED")},
                evidence_refs=["univerify:UV-BOUNDS-001"],
            )

        if op == "verify_file":
            fp = request.payload.get("file_path")
            if not fp or not Path(str(fp)).is_file():
                return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, f"Invalid file_path: {fp}")
            res = gk.verify_file(str(fp))
        else:
            code = request.payload.get("code_text")
            if not isinstance(code, str) or not code.strip():
                return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "code_text is required")
            res = gk.verify_code(code, filename=str(request.payload.get("filename", "ui_check.py")))

        passed = bool(getattr(res, "is_passed", False))
        if not passed:
            return self._error(
                request,
                IntegrationErrorCode.VERIFICATION_FAILED,
                f"UniVerify invariant failed: {getattr(res, 'blockers', getattr(res, 'overall_verdict', 'failed'))}",
                result={"passed": False},
            )
        return self._ok(request, result={"passed": True, "invariant_id": "UV-CODE-001"}, evidence_refs=["univerify:UV-CODE-001"])
