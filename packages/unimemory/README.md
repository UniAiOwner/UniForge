# UniMemory

**Sovereign Cognitive Memory Substrate for UniCortex and UniForge**

UniMemory is an offline-first memory, project-intelligence, and graph-intelligence substrate built around a deterministic SQLite foundation. It preserves working context, episodic lessons, bitemporal semantic facts, code symbols, and procedural rules, while adding source-grounded project knowledge (`UM-PIE`), governed knowledge evolution (`UPIS`), and read-only Graph Intelligence Fabric (`Uni-GIF` / `unimemory.graph_intelligence`).

**Package metadata**: [pyproject.toml](pyproject.toml) · **Source overview**: [src/unimemory/README.md](src/unimemory/README.md) · **Test suite**: [tests/](tests/)

---

## Architecture at a Glance

```mermaid
flowchart TD
    A["UniCortex / UniForge"] --> B["UniMemoryEngine"]
    B --> C["5-Tier Core Memory"]
    B --> D["UM-PIE & UPIS"]
    C --> E["SQLite + WAL + FTS5"]
    D --> F["Project-Scoped Stores"]
    C --> G["BM25 + Graph + PPR"]
    G --> H["Uni-GIF Projections"]
    H --> I["Shadow + UPIS Gate"]
```

### 1. Core Memory Substrate ([`src/unimemory/`](src/unimemory/README.md))

| Tier / Component | Module | Responsibility |
| :--- | :--- | :--- |
| **Tier 1: Working** | [working.py](src/unimemory/working.py) | Scoped `(project_scope, key)` active context with `SESSION`/`TASK` bounds, TTL, and capacity eviction |
| **Tier 2: Episodic** | [episodic.py](src/unimemory/episodic.py) | Task histories, outcomes, and failure lessons |
| **Tier 3: Semantic** | [semantic.py](src/unimemory/semantic.py) | Bitemporal (valid-time + transaction-time) entity-predicate-object facts, alias resolution, bounded k-hop neighborhoods, and deterministic HippoRAG 2 Personalized PageRank (PPR) |
| **Tier 4: Codebase VFS** | [codebase_vfs.py](src/unimemory/codebase_vfs.py) | Indexed source symbols and code navigation |
| **Tier 5: Procedural** | [procedural.py](src/unimemory/procedural.py) | Governed invariants and approved operational rules |
| **Beacon Control Plane** | [beacon.py](src/unimemory/beacon.py) | Single-active-beacon mission anchor, allowed paths, and anti-drift checks |
| **Unified Retriever** | [retriever.py](src/unimemory/retriever.py) | Combines SQLite FTS5/BM25, bitemporal graph traversal, HippoRAG 2 PPR, per-tier normalization, and cross-tier deduplication |

### 2. Project Intelligence & Governance ([`src/unimemory/project_intelligence/`](src/unimemory/project_intelligence/README.md))

- **UM-PIE (UniMemory Project Intelligence Engine)**: Deterministic ingestion of plans, ADRs, reports, and source files (`extractor.py`, `sync_pipeline.py`), authority-aware reconciliation (`reconciler.py`, `authority.py`), project context retrieval (`context_retriever.py`), 10-dimension change-impact analysis & cycle simulation (`impact.py`, `impact_simulation.py`), and requirement-to-code/test traceability (`traceability.py`).
- **UPIS (UniMemory Project Intelligence System)**: Immutable source-version history, entity resolution without silent merges (`resolution.py`), durable `KnowledgeProposalManager` (`proposals.py`), signed event envelopes & key lifecycle (`event_security.py`, `event_signing.py`, `event_verification.py`), and consent-gated `GlobalIntelligenceLayer` (`global_intelligence.py`).

### 3. Graph Intelligence Fabric (`Uni-GIF`, [`src/unimemory/graph_intelligence/`](src/unimemory/graph_intelligence/README.md))

- **Read-Only Projections ([`projection/`](src/unimemory/graph_intelligence/projection/README.md))**: `GraphProjectionBuilder`, `GraphSnapshotStore`, and `ApprovedAggregateProjectionBuilder` materialize disposable, content-digested snapshots without mutating authoritative SQLite tables.
- **Engines & Isolation ([`engines/`](src/unimemory/graph_intelligence/engines/README.md))**: `DeterministicGraphEngine`, `EngineCapabilityRegistry`, `IsolatedWorkerManager` (`python -I` subprocess containment), and optional ML adapters (`PyKEENAdapter`, `NeoGFMAdapter`) with zero mandatory ML dependencies.
- **Routing, Fusion, Shadow & Promotion**: `IntelligenceRouter` (`router.py`), evidence-preserving `fuse_engine_results` (`fusion.py`), `ShadowPredictionStore` (`shadow.py`), `GovernedPromotionPipeline` (`promotion.py`) gated on UPIS + UniGov Ed25519 approval, and 10-category `certify_engine_for_task_tier` (`certification.py`) with a `1536.0 MB` (`POCO_F1_MAX_RAM_MB`) budget ceiling.
- **Temporal & Benchmarks**: Future-leak-free temporal reconstruction and `TemporalRuleReasoner` ([`temporal/`](src/unimemory/graph_intelligence/temporal/README.md)), plus reproducible benchmark harnesses ([`benchmarks/`](src/unimemory/graph_intelligence/benchmarks/README.md)).

---

## Storage, Invariants & Honest Limitations

- **Core database**: SQLite at `~/.unicortex/brain_memory.db` (or `UNICORTEX_BRAIN_MEMORY_DB`), configured with WAL mode, explicit `ConnectionMode.READ_ONLY` vs read-write (`init_db`), and checksummed schema migrations ([migrator.py](src/unimemory/migrator.py)).
- **Predicate Cardinality**: Unknown semantic predicates default to `MULTI` (preserving earlier facts); explicitly configured `FUNCTIONAL` predicates use single-current-value replacement.
- **Project Isolation**: Project-scoped `UniMemoryEngine(..., project_scope=..., expected_database_path=...)` validates that `expected_database_path` matches the resolved `db_path` and raises `ValueError` on mismatch.
- **Optional ML Adapters**: `PyKEENAdapter` (`pykeen` + `torch`), `NeoGFMAdapter` (`neogfm` + `torch`), `GraphPFNAdapter`, `TGNTemporalAdapter`, and `LightRAGExternalProbe` probe runtime availability via `importlib.util.find_spec`; when unprovisioned, they fail closed (`EngineUnavailableError`) or fall back deterministically to `DeterministicGraphEngine` / `TemporalRuleReasoner` / `NeighborhoodNodeBaseline` / `LightRAGPatternRetriever`.

---

## Quick Start & Verification

```bash
python -m pip install -e packages/unimemory
```

```bash
unimemory recall "architecture decisions" --top-k 5
unimemory store "UniMemory" "PART_OF" "UniForge"
unimemory episode "UniForge" "Baseline audit" "Record exact commit and test evidence"
unimemory sync "/path/to/project"
unimemory sync-knowledge "/path/to/project" --scope "UniForge"
unimemory doctor
unimemory status
```

Run tests and lint from the repository root:

```bash
ruff check packages/unimemory
pytest packages/unimemory/tests -v --tb=short
```

Planning and historical audit documents live in [PLANNING/](PLANNING/).
