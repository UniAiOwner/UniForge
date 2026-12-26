"""P4.5 Optional PyKEEN Isolated Adapter (Zero Mandatory ML Dependencies)."""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass

from unimemory.graph_intelligence.contracts import GraphProjection
from unimemory.graph_intelligence.engines.contracts import (
    EngineCapability,
    EngineTaskKind,
    IntelligenceRequest,
    IntelligenceResult,
    ScopeKind,
)
from unimemory.graph_intelligence.engines.worker_manager import IsolatedWorkerManager


class EngineUnavailableError(RuntimeError):
    """Raised when an optional ML engine runtime is not provisioned."""

    error_code = "ENGINE_UNAVAILABLE"


@dataclass(frozen=True)
class OptionalRuntimeProbe:
    engine_id: str
    available: bool
    missing_packages: tuple[str, ...]
    error_code: str | None = None
    reason: str = ""


class PyKEENAdapter:
    """Optional PyKEEN link-prediction adapter gated on `pykeen` + `torch`."""

    ENGINE_ID = "unimemory-pykeen-optional"
    ENGINE_VERSION = "0.1.0"
    REQUIRED_PACKAGES = ("pykeen", "torch")

    CAPABILITY = EngineCapability(
        engine_id=ENGINE_ID,
        engine_version=ENGINE_VERSION,
        supported_tasks=(EngineTaskKind.LINK_PREDICTION,),
        supported_scopes=(ScopeKind.GLOBAL, ScopeKind.PROJECT, ScopeKind.APPROVED_AGGREGATE),
        requires_isolated_worker=True,
        description="Optional PyKEEN TransE/RotatE adapter running in an isolated worker.",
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
                reason=f"Missing optional ML packages: {', '.join(missing)}",
            )
        return OptionalRuntimeProbe(
            engine_id=cls.ENGINE_ID,
            available=True,
            missing_packages=(),
            reason="pykeen and torch are available",
        )

    @classmethod
    def is_available(cls) -> bool:
        return cls.probe_runtime().available

    def predict(
        self,
        request: IntelligenceRequest,
        projection: GraphProjection,
        *,
        worker_manager: IsolatedWorkerManager | None = None,
    ) -> IntelligenceResult:
        probe = self.probe_runtime()
        if not probe.available:
            raise EngineUnavailableError(f"{probe.error_code}: {probe.reason}")
        mgr = worker_manager or IsolatedWorkerManager()
        return mgr.predict(request, projection)
