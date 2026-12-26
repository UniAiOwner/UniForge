# `unimemory` Source Package

Core implementation of the UniMemory 5-tier cognitive substrate, hybrid FTS5/PPR retriever, Beacon control plane, UM-PIE/UPIS project intelligence, and Uni-GIF graph intelligence. See [../../README.md](../../README.md) for package-level architecture and CLI commands.

## Public Entrypoint ([`__init__.py`](__init__.py) & [`engine.py`](engine.py))

`UniMemoryEngine` (inheriting `ProjectIntelligenceEngineMixin` from [`engine_pi_mixin.py`](engine_pi_mixin.py)) is the primary facade. It initializes or opens SQLite (`init_db` / `get_db_connection`), wires all 5 memory managers, `UnifiedRetriever`, `ProjectIntelligenceEngine`, and `BeaconManager`, and runs `recover_incomplete_runs()` on writable opens.

## Core Modules

| File | Responsibility |
| :--- | :--- |
| [`config.py`](config.py) | Default DB path (`BRAIN_MEMORY_DB`), `BM25_THRESHOLD`, `MAX_WORKING_ITEMS`, `WORKING_MEMORY_TTL_HOURS` |
| [`db.py`](db.py) | `ConnectionMode`, `get_db_connection`, `init_db`, `db_transaction`, FTS5 `upsert_fts_entry` / `delete_fts_entry` |
| [`migrator.py`](migrator.py) | Ordered, checksummed SQLite schema migrations |
| [`models.py`](models.py) | Pydantic contracts (`WorkingMemoryItem`, `EpisodicEntry`, `SemanticFact`, `SymbolItem`, `MemoryRecallResult`, `CognitiveBeacon`, `UpisEventEnvelope`, etc.) |
| [`exceptions.py`](exceptions.py) | Typed error hierarchy (`UniMemoryError`, `BeaconSecurityError`, `WorkingMemoryCapacityError`, `ProceduralAuthorizationError`, `RetrievalError`, database errors) |
| [`working.py`](working.py) | `WorkingMemoryManager` — Tier 1 scoped working context with capacity eviction and TTL |
| [`episodic.py`](episodic.py) | `EpisodicMemoryManager` — Tier 2 execution episodes and failure lessons |
| [`semantic.py`](semantic.py) | `SemanticGraphManager` — Tier 3 bitemporal knowledge graph, `MULTI`/`FUNCTIONAL` predicate policies, and LRU-cached HippoRAG 2 PPR |
| [`semantic_neighborhood.py`](semantic_neighborhood.py) | `query_local_neighborhood`, `query_typed_local_neighborhood`, `compute_hipporag_pagerank_scores` |
| [`semantic_sync.py`](semantic_sync.py) | `export_semantic_jsonl`, `import_semantic_jsonl` |
| [`codebase_vfs.py`](codebase_vfs.py) | `CodebaseVFSManager` — Tier 4 indexed code symbols |
| [`procedural.py`](procedural.py) | `ProceduralMemoryManager` — Tier 5 governed operational invariants |
| [`retriever.py`](retriever.py) | `UnifiedRetriever` — Hybrid BM25 + graph + PPR + working context recall |
| [`beacon.py`](beacon.py) | `BeaconManager` — Single-active-beacon mission anchor and drift validation |
| [`engine_maintenance.py`](engine_maintenance.py) | `apply_retention_and_decay_pass`, `compute_doctor_report`, `consolidate_recurring_episodes_records`, `rebuild_fts_index_records` |
| [`cli.py`](cli.py) | Typer CLI (`unimemory`) |

## Sub-Packages

- [`project_intelligence/`](project_intelligence/README.md) — UM-PIE & UPIS project-scoped knowledge, reconciliation, impact simulation, traceability, and signed governance
- [`graph_intelligence/`](graph_intelligence/README.md) — Uni-GIF read-only projections, isolated engines, router/fusion, shadow mode, governed promotion, temporal reasoning, benchmarks, and certification
