"""P6-WS02: Adapter & capability registry separating implementation from operability."""

from __future__ import annotations

from typing import Dict, List

from ui_designer.integrations.contracts import (
    IntegrationCapability,
    PillarAdapter,
    PillarOperationalState,
)


class IntegrationRegistry:
    """Thread-safe in-memory registry for ecosystem pillar adapters."""

    def __init__(self) -> None:
        self._adapters: Dict[str, PillarAdapter] = {}

    def register(self, adapter: PillarAdapter, *, replace: bool = False) -> None:
        pid = adapter.pillar_id.strip()
        if not pid:
            raise ValueError("Adapter pillar_id cannot be empty")
        if pid in self._adapters and not replace:
            raise ValueError(f"Adapter already registered for pillar '{pid}'")
        self._adapters[pid] = adapter

    def get(self, pillar_id: str) -> PillarAdapter | None:
        return self._adapters.get(pillar_id)

    def list_pillars(self) -> List[str]:
        return sorted(self._adapters.keys())

    def inspect_all(self) -> List[IntegrationCapability]:
        return [self._adapters[pid].capability() for pid in self.list_pillars()]

    def inspect(self, pillar_id: str) -> IntegrationCapability:
        adapter = self._adapters.get(pillar_id)
        if adapter is None:
            return IntegrationCapability(
                pillar_id=pillar_id,
                adapter_id="unregistered",
                available=False,
                operational=False,
                operational_state=PillarOperationalState.UNAVAILABLE,
                limitations=[f"No adapter registered for pillar '{pillar_id}'."],
                health_status="MISSING",
            )
        return adapter.capability()

    def health_summary(self) -> Dict[str, object]:
        caps = self.inspect_all()
        return {
            "total_registered": len(caps),
            "live_operational": sum(1 for c in caps if c.operational),
            "available_targets": sum(1 for c in caps if c.available),
            "pillars": {c.pillar_id: c.model_dump() for c in caps},
        }
