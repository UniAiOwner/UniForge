"""P6-WS12: Deliberation Engine trade-off & council decision adapter."""

from __future__ import annotations

from ui_designer.integrations.adapters._base import BasePillarAdapter, module_available, resolve_pillar_symbol
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode


class DeliberationAdapter(BasePillarAdapter):
    """Wraps deliberation.UniCortexFrontalLobe without bypassing UniGov approvals."""

    pillar_id = "deliberation"
    adapter_id = "deliberation-council-adapter"
    supported_operations = ("deliberate",)
    required_permissions = ("deliberation.evaluate",)

    def capability(self) -> IntegrationCapability:
        avail = module_available("councils")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=["Deliberation outputs are advisory proposals, not implementation authorizations."],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        topic = str(request.payload.get("topic", "")).strip()
        spec = str(request.payload.get("spec_or_code", "")).strip()
        if not topic or not spec:
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "topic and spec_or_code are required")

        try:
            UniCortexFrontalLobe = resolve_pillar_symbol("councils", "UniCortexFrontalLobe")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"Councils Deliberation unavailable: {exc}")

        lobe = UniCortexFrontalLobe()
        decision = lobe.deliberate(topic, spec)
        return self._ok(
            request,
            result={
                "topic": topic,
                "verdict": str(getattr(decision, "verdict", getattr(decision, "consensus", "RECORDED"))),
                "authorization_granted": False,
                "assumptions_preserved": True,
            },
            evidence_refs=[f"deliberation:{topic[:32]}"],
        )
