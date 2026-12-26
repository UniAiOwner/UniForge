# `unimemory.graph_intelligence` (Uni-GIF)

UniMemory Graph Intelligence Fabric (`Uni-GIF`): a model-independent, read-only graph intelligence orchestration layer that consumes disposable graph projections, runs isolated specialist engines, evaluates predictions in shadow mode, and promotes candidates only through governed UPIS + UniGov Ed25519 approval.

## Sub-Packages

- [`projection/`](projection/README.md) — `GraphProjectionBuilder`, `GraphSnapshotStore`, `ApprovedAggregateProjectionBuilder`
- [`engines/`](engines/README.md) — `DeterministicGraphEngine`, `EngineCapabilityRegistry`, `IsolatedWorkerManager`, `PyKEENAdapter`, `NeoGFMAdapter`
- [`temporal/`](temporal/README.md) — Temporal event datasets, future-leakage verification, `TemporalRuleReasoner`, `GraphitiPatternAdapter`, `TGNTemporalAdapter`
- [`benchmarks/`](benchmarks/README.md) — Reproducible read-only benchmark runner, IR metrics, P4 baselines/comparison, and `BenchmarkArtifactStore`

## Top-Level Modules

- [`__init__.py`](__init__.py) — Public Uni-GIF exports.
- [`contracts.py`](contracts.py) — `GRAPH_SCHEMA_VERSION`, `ContractModel`, `GraphNode`, `GraphEdge`, `GraphProjection`, `GraphSnapshotManifest`, `ProjectionScope`, `ScopeKind`, `SnapshotStatus`, `TemporalSelector`, `EvidenceReference`, and deterministic digest/ID helpers (`stable_node_id`, `stable_edge_id`, `stable_snapshot_id`, `projection_content_digest`).
- [`router.py`](router.py) — `classify_intelligence_task`, `IntelligenceDomain`, `IntelligenceRouter`, `calibrate_candidate_scores`, `EngineOutputRecord`, `UnsupportedTaskError`.
- [`fusion.py`](fusion.py) — `fuse_engine_results` (`evidence_calibrated_weighted_mean`), `FusedCandidate`, `FusedIntelligenceResult`. Preserves raw `EngineOutputRecord` outputs alongside authority-weighted fused confidences.
- [`node_intelligence.py`](node_intelligence.py) — `NeighborhoodNodeBaseline`, `GraphPFNAdapter`, `NodeTaskDataset`, `NodeScorecard`, `NodePrediction`.
- [`document_intelligence.py`](document_intelligence.py) — `LightRAGPatternRetriever`, `LightRAGExternalProbe`, `DocumentRetrievalDataset`, `DocumentScorecard`.
- [`shadow.py`](shadow.py) — `ShadowPredictionStore`, `run_shadow_prediction`, `evaluate_shadow_outcomes`, `ShadowObservation`, `ShadowEvaluationReport`.
- [`promotion.py`](promotion.py) — `GovernedPromotionPipeline`, `PromotionRecord`, `PromotionGovernanceError`. Stages shadow candidates into `KnowledgeProposalManager` and promotes only with verified UniGov Ed25519 approval, issuing a `rollback_token`.
- [`certification.py`](certification.py) — `certify_engine_for_task_tier`, `build_release_certification_summary`, `CertificationCategory` (10 gates), `POCO_F1_MAX_RAM_MB = 1536.0`.

## Key Invariants & Limitations

- **Read-Only Projection Boundary**: Engines never receive writable handles to `brain_memory.db` or project DBs; they operate strictly on immutable `GraphProjection` snapshots.
- **No Raw-Score Addition**: `fuse_engine_results` calibrates per-engine scores and weights by evidence authority (`revoked -> 0.0`, `verified/trusted/human_approved -> 1.0`, `unspecified/unknown -> 0.7`, default `0.85`).
- **Optional ML Runtimes**: `GraphPFNAdapter`, `PyKEENAdapter`, `NeoGFMAdapter`, `TGNTemporalAdapter`, and `LightRAGExternalProbe` require external packages (`torch`, `pykeen`, `neogfm`, etc.) that are not mandatory dependencies; deterministic baselines are always available offline.
