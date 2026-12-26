# `unimemory.graph_intelligence.engines`

Capability contracts, registry, deterministic baseline engine, isolated `python -I` subprocess worker runtime, and optional ML engine adapters for Uni-GIF.

## Files

- [`__init__.py`](__init__.py) — Exports contracts, registry, `DeterministicGraphEngine`, `IsolatedWorkerManager`, `PyKEENAdapter`, `NeoGFMAdapter`, and worker protocol types.
- [`contracts.py`](contracts.py) — `EngineTaskKind`, `EngineCapability`, `ExecutionPolicy`, `IntelligenceRequest`, `IntelligenceResult`, `PredictionCandidate`, `WorkerHealthStatus`.
- [`registry.py`](registry.py) — `EngineCapabilityRegistry`, `CompatibilityError`, `validate_request_compatibility`.
- [`deterministic.py`](deterministic.py) — `DeterministicGraphEngine` (zero-ML baseline for link prediction and node ranking).
- [`worker_protocol.py`](worker_protocol.py) & [`worker_main.py`](worker_main.py) — JSON-line `WorkerMethod`, `WorkerRequest`, `WorkerResponse`, `encode_message`, `decode_response` for subprocess IPC.
- [`worker_manager.py`](worker_manager.py) — `IsolatedWorkerManager` and `WorkerExecutionError`. Runs predictions in an isolated `python -I` subprocess with timeout/budget containment and optional deterministic fallback.
- [`pykeen_adapter.py`](pykeen_adapter.py) — `PyKEENAdapter` (`REQUIRED_PACKAGES = ("pykeen", "torch")`), `OptionalRuntimeProbe`, `EngineUnavailableError`.
- [`neogfm_adapter.py`](neogfm_adapter.py) — `NeoGFMAdapter` (`REQUIRED_PACKAGES = ("neogfm", "torch")`).

## Honest Limitations

- `PyKEENAdapter` and `NeoGFMAdapter` are optional adapters: if `pykeen`/`neogfm`/`torch` are absent (`importlib.util.find_spec` returns `None`), `probe_runtime()` reports `available=False` and `predict()` raises `EngineUnavailableError` unless routed through a fallback-enabled orchestrator.
