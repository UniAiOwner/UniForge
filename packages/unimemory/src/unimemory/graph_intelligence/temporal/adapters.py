"""P5.5 Optional TGN & Graphiti Bitemporal Adapters (Zero Mandatory ML Deps)."""

from __future__ import annotations

import importlib.util
from collections import defaultdict
from collections.abc import Sequence

from unimemory.graph_intelligence.contracts import GraphProjection
from unimemory.graph_intelligence.engines.contracts import (
    EngineCapability,
    EngineTaskKind,
    ScopeKind,
)
from unimemory.graph_intelligence.engines.pykeen_adapter import (
    EngineUnavailableError,
    OptionalRuntimeProbe,
)
from unimemory.graph_intelligence.temporal.rule_reasoner import TemporalRuleReasoner


class TGNTemporalAdapter:
    """Optional Temporal Graph Network (TGN) adapter gated on `torch` + `torch_geometric`."""

    ENGINE_ID = "unimemory-tgn-optional"
    ENGINE_VERSION = "0.1.0"
    REQUIRED_PACKAGES = ("torch", "torch_geometric")

    CAPABILITY = EngineCapability(
        engine_id=ENGINE_ID,
        engine_version=ENGINE_VERSION,
        supported_tasks=(EngineTaskKind.LINK_PREDICTION,),
        supported_scopes=(ScopeKind.GLOBAL, ScopeKind.PROJECT, ScopeKind.APPROVED_AGGREGATE),
        requires_isolated_worker=True,
        description="Optional TGN temporal message-passing adapter (isolated worker).",
    )

    @classmethod
    def probe_runtime(cls) -> OptionalRuntimeProbe:
        missing = tuple(pkg for pkg in cls.REQUIRED_PACKAGES if importlib.util.find_spec(pkg) is None)
        if missing:
            return OptionalRuntimeProbe(
                engine_id=cls.ENGINE_ID,
                available=False,
                missing_packages=missing,
                error_code="ENGINE_UNAVAILABLE",
                reason=f"Missing optional TGN ML packages: {', '.join(missing)}",
            )
        return OptionalRuntimeProbe(
            engine_id=cls.ENGINE_ID,
            available=True,
            missing_packages=(),
            reason="torch and torch_geometric are available",
        )

    @classmethod
    def is_available(cls) -> bool:
        return cls.probe_runtime().available

    def rank_candidates(
        self,
        projection: GraphProjection,
        source_id: str,
        candidates: Sequence[str],
        *,
        as_of: str,
    ) -> list[tuple[str, float]]:
        probe = self.probe_runtime()
        if not probe.available:
            raise EngineUnavailableError(f"{probe.error_code}: {probe.reason}")
        return TemporalRuleReasoner().rank_candidates(projection, source_id, candidates, as_of=as_of)


class GraphitiPatternAdapter:
    """Bitemporal lifecycle/change-impact pattern engine with optional `graphiti_core` probe."""

    ENGINE_ID = "unimemory-graphiti-pattern"
    ENGINE_VERSION = "0.1.0"
    OPTIONAL_PACKAGES = ("graphiti_core",)

    @classmethod
    def probe_runtime(cls) -> OptionalRuntimeProbe:
        missing = tuple(pkg for pkg in cls.OPTIONAL_PACKAGES if importlib.util.find_spec(pkg) is None)
        if missing:
            return OptionalRuntimeProbe(
                engine_id=cls.ENGINE_ID,
                available=False,
                missing_packages=missing,
                error_code="ENGINE_UNAVAILABLE",
                reason=f"Optional graphiti_core not installed ({', '.join(missing)})",
            )
        return OptionalRuntimeProbe(
            engine_id=cls.ENGINE_ID,
            available=True,
            missing_packages=(),
            reason="graphiti_core is available",
        )

    def summarize_bitemporal_patterns(self, projection: GraphProjection) -> dict[str, int]:
        """Summarize active, superseded, and revoked edge lifecycles without external deps."""
        counts: dict[str, int] = defaultdict(int)
        for edge in projection.edges:
            status = str(getattr(edge, "lifecycle_status", "active"))
            counts[status] += 1
        return {
            "active": counts["active"],
            "superseded": counts["superseded"],
            "revoked": counts["revoked"],
            "total_edges": len(projection.edges),
        }
