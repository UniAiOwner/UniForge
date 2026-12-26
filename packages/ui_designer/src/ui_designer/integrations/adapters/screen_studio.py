"""P6-WS14: Thin Screen Studio adapter keeping static previews separate from live Android screenshots."""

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


class ScreenStudioAdapter(BasePillarAdapter):
    """Consumes unigov.screen_renderer without relocating or mutating it."""

    pillar_id = "screen_studio"
    adapter_id = "screen-studio-preview-adapter"
    supported_operations = ("extract_blueprint", "render_preview")
    required_permissions = ("preview.render",)

    def capability(self) -> IntegrationCapability:
        avail = module_available("unigov.screen_renderer")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=[
                "Static design preview only; never substitutes for live Android emulator/device screenshots."
            ],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        screen_path = request.payload.get("screen_path")
        if not screen_path or not Path(str(screen_path)).is_file():
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, f"Invalid screen_path: {screen_path}")

        try:
            extract_screen_blueprint = resolve_pillar_symbol("unigov.screen_renderer", "extract_screen_blueprint")
            render_screen_bundle = resolve_pillar_symbol("unigov.screen_renderer", "render_screen_bundle")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"Screen Studio unavailable: {exc}")

        if request.operation == "extract_blueprint":
            bp = extract_screen_blueprint(Path(str(screen_path)))
            return self._ok(
                request,
                result={
                    "screen_name": getattr(bp, "screen_name", Path(str(screen_path)).stem),
                    "is_live_android_screenshot": False,
                },
                evidence_refs=[f"screen_studio:blueprint:{Path(str(screen_path)).name}"],
            )

        out_path = request.payload.get("out_path")
        if not out_path:
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "out_path is required")
        bundle = render_screen_bundle(Path(str(screen_path)), Path(str(out_path)))
        return self._ok(
            request,
            result={"rendered": bool(bundle), "is_live_android_screenshot": False, "out_path": str(out_path)},
            evidence_refs=[f"screen_studio:preview:{Path(str(out_path)).name}"],
        )
