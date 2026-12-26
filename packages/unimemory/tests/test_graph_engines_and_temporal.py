"""Wave 3 Invariant Tests: `unimemory.graph_intelligence.{engines, temporal}`."""

from __future__ import annotations

from unimemory.graph_intelligence.engines.deterministic import DeterministicGraphEngine
from unimemory.graph_intelligence.engines.neogfm_adapter import NeoGFMAdapter
from unimemory.graph_intelligence.engines.pykeen_adapter import (
    OptionalRuntimeProbe,
    PyKEENAdapter,
)
from unimemory.graph_intelligence.engines.worker_manager import IsolatedWorkerManager
from unimemory.graph_intelligence.engines.worker_protocol import (
    WorkerMethod,
    WorkerRequest,
    WorkerResponse,
    current_rss_mb,
    decode_request,
    decode_response,
    encode_message,
)
from unimemory.graph_intelligence.temporal.dataset import (
    generate_temporal_dataset,
    reconstruct_historical_graph,
    validate_event_ordering,
)
from unimemory.graph_intelligence.temporal.rule_reasoner import (
    RecencyBaseline,
    TemporalRuleReasoner,
)


def test_worker_protocol_roundtrip_and_manager_config() -> None:
    req = WorkerRequest(request_id="req-1", method=WorkerMethod.HEALTH, params={})
    wire_req = encode_message(req)
    assert decode_request(wire_req).request_id == "req-1"

    resp = WorkerResponse(request_id="req-1", ok=True, result={"status": "OK"})
    wire_resp = encode_message(resp)
    assert decode_response(wire_resp).ok is True

    mgr = IsolatedWorkerManager()
    cmd = mgr._build_command(max_memory_mb=256, timeout_ms=1000)
    assert len(cmd) >= 2
    assert current_rss_mb() is None or current_rss_mb() > 0


def test_optional_runtime_probes_and_deterministic_engine_attributes() -> None:
    assert hasattr(DeterministicGraphEngine, "predict")
    p_probe = PyKEENAdapter.probe_runtime()
    n_probe = NeoGFMAdapter.probe_runtime()
    assert isinstance(p_probe, OptionalRuntimeProbe)
    assert isinstance(n_probe.available, bool)


def test_temporal_dataset_ordering_and_rule_reasoner() -> None:
    ds = generate_temporal_dataset(seed=7, num_entities=8)
    assert len(ds.events) > 0
    validate_event_ordering(ds.events)

    hist = reconstruct_historical_graph(ds, as_of_valid=ds.cutoff_valid_at, as_of_tx=ds.cutoff_tx_at)
    assert hist is not None

    baseline = RecencyBaseline(half_life_days=14.0)
    reasoner = TemporalRuleReasoner(half_life_days=21.0)
    assert baseline.half_life_days == 14.0
    assert reasoner.half_life_days == 21.0
