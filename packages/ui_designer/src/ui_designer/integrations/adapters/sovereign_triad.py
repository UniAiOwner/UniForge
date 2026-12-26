"""P6-WS11: Sovereign Triad independent security & code review adapter."""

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


class SovereignTriadAdapter(BasePillarAdapter):
    """Invokes SovereignTriadOrchestrator; findings remain independent and cannot self-approve."""

    pillar_id = "sovereign_triad"
    adapter_id = "sovereign-triad-adapter"
    supported_operations = ("audit_target", "verify_and_certify")
    required_permissions = ("triad.review",)

    def capability(self) -> IntegrationCapability:
        avail = module_available("councils")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=["Triad findings are independent and never grant UniGov approval."],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        target = request.payload.get("target_path")
        if not target or not Path(str(target)).exists():
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, f"Invalid target_path: {target}")

        try:
            SovereignTriadOrchestrator = resolve_pillar_symbol("councils", "SovereignTriadOrchestrator")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"Councils Triad unavailable: {exc}")

        orch = SovereignTriadOrchestrator()
        if request.operation == "audit_target":
            rep = orch.audit_target(str(target))
            findings = list(getattr(rep, "findings", []) or [])
            critical = [f for f in findings if str(getattr(f, "severity", "")).upper().endswith("CRITICAL")]
            return self._ok(
                request,
                result={
                    "target_path": str(target),
                    "finding_count": len(findings),
                    "critical_count": len(critical),
                    "self_approved": False,
                },
                evidence_refs=[f"triad:audit:{Path(str(target)).name}"],
            )

        cert_fn = getattr(orch, "verify_and_certify", orch.verify_workspace)
        cert = cert_fn(str(target))
        return self._ok(
            request,
            result={
                "target_path": str(target),
                "certified": bool(getattr(cert, "certified", getattr(cert, "overall_passed", False))),
                "self_approved": False,
            },
            evidence_refs=[f"triad:cert:{Path(str(target)).name}"],
        )
