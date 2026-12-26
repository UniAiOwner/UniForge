"""Graph Intelligence Engines (P3 Contracts, Registry & Deterministic Adapter)."""

from unimemory.graph_intelligence.engines.contracts import (
    EngineCapability,
    EngineTaskKind,
    ExecutionPolicy,
    IntelligenceRequest,
    IntelligenceResult,
    PredictionCandidate,
    WorkerHealthStatus,
)
from unimemory.graph_intelligence.engines.deterministic import DeterministicGraphEngine
from unimemory.graph_intelligence.engines.neogfm_adapter import NeoGFMAdapter
from unimemory.graph_intelligence.engines.pykeen_adapter import (
    EngineUnavailableError,
    OptionalRuntimeProbe,
    PyKEENAdapter,
)
from unimemory.graph_intelligence.engines.registry import (
    CompatibilityError,
    EngineCapabilityRegistry,
    validate_request_compatibility,
)
from unimemory.graph_intelligence.engines.worker_manager import (
    IsolatedWorkerManager,
    WorkerExecutionError,
)
from unimemory.graph_intelligence.engines.worker_protocol import (
    WorkerMethod,
    WorkerRequest,
    WorkerResponse,
)

__all__ = [
    "CompatibilityError",
    "DeterministicGraphEngine",
    "EngineCapability",
    "EngineCapabilityRegistry",
    "EngineTaskKind",
    "EngineUnavailableError",
    "ExecutionPolicy",
    "IntelligenceRequest",
    "IntelligenceResult",
    "IsolatedWorkerManager",
    "NeoGFMAdapter",
    "OptionalRuntimeProbe",
    "PredictionCandidate",
    "PyKEENAdapter",
    "WorkerExecutionError",
    "WorkerHealthStatus",
    "WorkerMethod",
    "WorkerRequest",
    "WorkerResponse",
    "validate_request_compatibility",
]
