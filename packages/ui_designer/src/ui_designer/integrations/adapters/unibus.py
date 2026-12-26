"""P6-WS09: UniBus event adapter with bounded, secret-free, idempotent payloads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from ui_designer.integrations.adapters._base import BasePillarAdapter, module_available, resolve_pillar_symbol
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode

_MAX_PAYLOAD_BYTES = 16384
_FORBIDDEN_KEYS = frozenset(
    {"secret", "token", "password", "private_key", "raw_source", "credentials", "api_key", "authorization"}
)


def _has_forbidden_key(obj: Any) -> bool:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in _FORBIDDEN_KEYS or _has_forbidden_key(v):
                return True
    elif isinstance(obj, list):
        return any(_has_forbidden_key(item) for item in obj)
    return False


class UniBusAdapter(BasePillarAdapter):
    """Publishes versioned UI lifecycle events via unibus.UniBus."""

    pillar_id = "unibus"
    adapter_id = "unibus-event-adapter"
    supported_operations = ("publish_event",)
    required_permissions = ("bus.publish",)

    def capability(self) -> IntegrationCapability:
        avail = module_available("unibus")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=["Payloads are bounded (16 KB) and scrubbed of sensitive keys."],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        topic = str(request.payload.get("topic", "")).strip()
        event_data: Dict[str, Any] = dict(request.payload.get("data") or {})
        if not topic or not topic.startswith("ui."):
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "Event topic must start with 'ui.'")

        if _has_forbidden_key(event_data):
            return self._error(
                request,
                IntegrationErrorCode.POLICY_REJECTED,
                "Event payload contains forbidden sensitive fields.",
            )

        encoded = json.dumps(event_data, sort_keys=True)
        if len(encoded.encode("utf-8")) > _MAX_PAYLOAD_BYTES:
            return self._error(
                request,
                IntegrationErrorCode.CONTRACT_INVALID,
                f"Event payload exceeds {_MAX_PAYLOAD_BYTES} bytes bound.",
            )

        try:
            EventPriority = resolve_pillar_symbol("unibus", "EventPriority")
            UniBus = resolve_pillar_symbol("unibus", "UniBus")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"UniBus unavailable: {exc}")

        db_path = request.payload.get("db_path")
        bus = UniBus(db_path=Path(str(db_path))) if db_path else UniBus()
        eid = request.idempotency_key or request.request_id
        prio_name = str(request.payload.get("priority", "NORMAL")).upper()
        prio = getattr(EventPriority, prio_name, EventPriority.NORMAL)
        rec = bus.publish_event(
            topic,
            {
                "schema_version": self.contract_version,
                "correlation_id": request.correlation_id,
                "source_pillar": request.source_pillar,
                "data": event_data,
            },
            priority=prio,
            event_id=eid,
        )
        return self._ok(
            request,
            result={"event_id": getattr(rec, "event_id", eid), "topic": topic, "published": True},
            result_ref=f"unibus:event:{eid}",
            evidence_refs=[f"unibus:event:{eid}"],
        )
