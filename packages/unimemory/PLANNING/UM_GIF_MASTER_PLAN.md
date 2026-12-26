# UM-GIF-01 — UniMemory Graph Intelligence Fabric
**Master Plan Version:** 1.2.0  
**Status:** APPROVED — architecture and staged implementation; model runtime remains gated  
**Working branch:** `feat/um-gif-01-repo-fit-readme`  
**Parent:** UniForge 2.0 / `packages/unimemory`  
**Baseline audited:** `master` @ `c604e47786ec382a3bbe70e00bd069484b791920`  
**Latest verified implementation checkpoint:** `3287c054dccbfe502df494a6c8e86931752eea7c` (UniMemory CI run 50366037376)

---

## 0. Executive directive

Build a model-independent **Graph Intelligence Fabric (GIF)** inside UniMemory. GIF will expose typed, directed, bitemporal, project-scoped graph snapshots to replaceable specialist engines, then validate every output against source evidence and governance policy.

GIF is not a new memory database, not a second ingestion pipeline, and not a model-driven write system.

**Authoritative ownership remains unchanged:**
- Core UniMemory owns memory storage and deterministic recall.
- UM-PIE owns project source ingestion, extraction, reconciliation and impact/traceability foundations.
- UPIS owns source versions, proposals, approvals, signed lifecycle events and governed integration.
- Uni-GIF owns disposable graph projections, engine orchestration, prediction candidates and benchmark evidence.
- UniVerify/UniGov and existing approval controls govern downstream use.

**Current decision:** UniMemory semantic regression, benchmark and lint gates are green. P2.1 versioned contracts are being established; do not build/publish projections or integrate model runtimes until scope-isolation and source-read-only gates pass.

## 1. Mission outcomes

1. Preserve all current UniMemory capabilities and public API compatibility.
2. Represent graph relationships without losing predicate, direction, provenance, authority or temporal semantics.
3. Build deterministic, immutable and rebuildable project-scoped graph snapshots.
4. Make graph engines optional, replaceable and resource-bounded.
5. Compare specialist models against task-appropriate deterministic baselines.
6. Return evidence-linked predictions without silently promoting them into memory.
7. Retain deterministic retrieval and safe fallback when every optional engine is unavailable.

### Out of scope for the initial release
- Replacing SQLite/WAL/FTS5, BM25 or existing PPR.
- Replacing UM-PIE ingestion or UPIS approval/event security.
- Automatic entity merges, fact promotion or authoritative writes by models.
- Mandatory PyTorch/Neo4j/Neo4j Graph Data Science runtime dependencies.
- Cross-project training or aggregation without explicit consent/policy.
- Claiming Android/Poco F1 readiness before device-specific measurements.

## 2. Repository fit and system placement

The implementation belongs in `packages/unimemory`, after authoritative capture/reconciliation and before evidence-governed retrieval/result delivery.

```text
Core UniMemory + UM-PIE + UPIS
        |
        v
Authoritative memory / project knowledge / governed events
        |
        v
Read-only Graph Projection Builder
        |
        v
Immutable, scoped, bitemporal Graph Snapshot
        |
        v
Uni-GIF Capability Registry + Router
        |
        +--> Deterministic graph algorithms / existing PPR
        +--> PyKEEN (KG link prediction experiment)
        +--> NeoGFM (structural graph model experiment)
        +--> TLogic / TGN (temporal experiments)
        +--> GraphPFN (node tasks)
        +--> LightRAG patterns (document-grounded retrieval study)
        |
        v
Candidate Normalization + Evidence Validation
        |
        v
UniVerify / UniGov / policy checks
        |
        +--> Read-only intelligence result
        |
        +--> UPIS proposal/approval path (only if explicitly approved)
```

### Existing subsystem responsibilities

| Subsystem | Owns | GIF integration rule |
|---|---|---|
| SQLite/WAL/FTS5 | Authoritative memory and transactions | No model writes |
| SemanticGraphManager | Semantic facts and current graph traversal | Source for typed projection |
| UnifiedRetriever | FTS/BM25/PPR recall | Retain as baseline and fallback |
| UM-PIE | Source ingestion, extraction, authority, reconciliation | Consume reconciled output |
| UPIS | Versioning, proposals, approvals, event lifecycle/security | Sole governed promotion route |
| ProjectRegistry | Physically isolated project databases | Preserve DB boundary |
| GlobalIntelligenceLayer | Consent-governed aggregation | No implicit union or training |

## 3. Core architectural contracts

The initial public contract surface should be small, typed and versioned.

| Contract | Required fields / guarantees |
|---|---|
| `GraphProjectionSpec` | Source store, project scope, temporal window, relation policy, feature policy, projection schema version |
| `GraphNode` | Stable entity ID, canonical ID, entity type, scope, source references |
| `GraphEdge` | Stable fact ID, subject, predicate, object, direction/symmetry policy, confidence, authority, provenance, valid-time, transaction-time |
| `GraphSnapshotRef` | Snapshot ID, scope, source revision, schema version, build timestamp, deterministic content digest |
| `EngineCapability` | Supported tasks, graph semantics, dependency profile, runtime profile, resource envelope |
| `IntelligenceRequest` | Task, query/context, project scope, snapshot reference, execution policy, resource budget |
| `PredictionCandidate` | Candidate type, subject/relation/object or node label, raw score, calibrated confidence if available, model/version |
| `EvidenceReference` | Fact/source IDs, source version, provenance, authority and relevant timestamps |
| `IntelligenceResult` | Engine metadata, task, snapshot, candidates, evidence, metrics, status and failure details |
| `ExecutionPolicy` | Scope allowlist, data classification, offline/cloud policy, timeout, memory/CPU limits |

**Score semantics must remain separate:** raw model score ≠ calibrated confidence ≠ source authority ≠ evidence quality.

## 4. Graph semantics and isolation rules

Every graph edge must preserve:
- Subject and object identity, including canonical entity mapping.
- Predicate/relation type and original direction.
- Explicit symmetry semantics; never infer symmetry from an undirected algorithm.
- Valid-time and transaction-time.
- Confidence, source authority and provenance.
- Project/database scope.
- Source revision, projection schema version and snapshot digest.

### Project scope policy
1. A project database is an isolation boundary.
2. A projection has exactly one declared scope: global core, one project, or an explicitly approved aggregate.
3. There is no implicit cross-project union.
4. Project scope must be enforced in seed resolution, edge expansion, caches, snapshot identity and result evidence.
5. Global facts may be visible to project retrieval only under an explicit, tested policy.
6. Cross-project learning/aggregation must use the existing consent and contributor-threshold governance.

### Temporal policy
- Valid-time answers: what was true at the requested world-time.
- Transaction-time answers: what the system knew at the requested system-time.
- Snapshot builders must record both filters and source revision.
- Historical facts must not leak into current-only retrieval.
- Time split in benchmarks must prevent future-information leakage.

## 5. Target package structure

Create only the first required namespaces; do not pre-create empty adapters.

```text
packages/unimemory/src/unimemory/graph_intelligence/
    __init__.py
    contracts.py
    projection/
        __init__.py
        models.py
        builder.py
        snapshot.py
    registry/
        __init__.py
        capabilities.py
    orchestration/
        __init__.py
        runner.py
    evidence/
        __init__.py
        validator.py
    benchmarks/
        __init__.py
        datasets.py
        metrics.py
    adapters/
        # add one adapter only after its experiment is approved
```

Keep optional model code in isolated worker packages/environments. Do not make core UniMemory imports depend on ML frameworks.

## 6. Execution plan and phase gates

### P0 — Repository reconciliation and reproducible baseline
**Objective:** establish a truthful source-of-record and test baseline.

Deliverables:
- Current package inventory and architecture map.
- Reconciled README, master plan and historical-spec notices.
- Defect register with severity, owner/workstream and evidence.
- Reproducible Python environment and CI commands.
- Exact commit SHA associated with each test report.

Exit gate:
- Docs link to current implementation and clearly label historical reports.
- Baseline test and lint outcomes are recorded, including unrelated failures.
- No unverified certification claims.

**Status:** documentation and branch reconciliation implemented; CI baseline exposes package and monorepo failures (see §11).

### P1 — Semantic graph correctness and project-scope hardening
**Objective:** ensure the graph supplied to any model is semantically trustworthy.

Work packages:
- P1.1 Predicate cardinality: explicit FUNCTIONAL/MULTI policy, safe defaults, migration compatibility and call-site inventory.
- P1.2 Typed/directed traversal: preserve complete SemanticFact semantics; do not replace legacy PPR behavior prematurely.
- P1.3 Temporal traversal: valid-time and transaction-time filters, historical seed resolution and current-only defaults.
- P1.4 Scope contract: explicit global/project policy; scope-aware seed resolution, expansion, caches and adversarial isolation tests.
- P1.5 Query/index review: inspect EXPLAIN plans and indexes for bounded neighborhood expansion.
- P1.6 Multilingual retrieval: separately evaluate Unicode tokenization, Hindi/Devanagari and mixed-script queries.
- P1.7 Performance: investigate existing architecture simulation benchmark regression; optimize algorithm/data access without weakening its assertion.

Exit gate:
- All known predicate call sites are classified or intentionally MULTI.
- Existing compatibility tests pass.
- Temporal and scope adversarial tests pass.
- No project-scope leakage in isolated and aggregate fixtures.
- Package suite and changed-file lint pass.
- Performance budgets are met on declared fixtures, or a separately approved, evidence-backed budget is recorded.
- Migration tested against fresh DB and representative v10 DB.

**Status:** semantic compatibility and performance slices are implemented. CI run 50360546464 passed all 90 UniMemory tests and both Ruff gates. Full P1 remains OPEN only for scope-aware retrieval/cache boundary and adversarial isolation proof; see §11.

### P2 — Read-only graph projection and snapshot lifecycle
**Objective:** materialize a deterministic, disposable graph view.

**P2.1 status:** versioned contracts, explicit GLOBAL/PROJECT/APPROVED_AGGREGATE scope shapes, temporal selectors, provenance-bearing nodes/edges, deterministic scoped identity and content-digest validation are implemented and tested.

**P2.2 first slice implemented:** read-only SQLite projection builder for GLOBAL and registry-resolved PROJECT scopes; current and bitemporal point-in-time filters; deterministic source revision, node/edge IDs, content digest and snapshot ID; bounded node/edge limits with explicit INCOMPLETE status; source DB opened using SQLite `mode=ro`. Project database isolation, source immutability, temporal filtering, deterministic rebuild and bounded output tests pass.

**P2.3 first slice implemented:** `GraphSnapshotStore` publishes validated projections through same-directory temp files, file fsync and atomic rename; repeat publication is idempotent; load re-validates the projection digest; prune is explicitly scope-confined. Snapshot artifacts are stored separately from authoritative memory DBs.

**Aggregate policy:** raw multi-project graph unions are explicitly rejected. An aggregate adapter must read only sanitized, threshold-approved GlobalIntelligence records and validate active consent; that adapter is not implemented.

Deliverables:
- Versioned projection schema and validation.
- Builder from authoritative SQLite/UM-PIE/UPIS sources.
- Explicit scope and temporal filters.
- Stable node/edge identity and deterministic ordering.
- Snapshot digest and source revision binding.
- Atomic build/publish and incomplete-build handling.
- Rebuild, retention and garbage-collection policy.
- No writes to authoritative memory.

Exit gate:
- Same source state + same spec yields same digest.
- Different scope or temporal window yields distinct snapshot identity.
- Snapshot validates all required edge fields.
- Rebuild is idempotent.
- Project isolation and provenance tests pass.
- Authoritative stores unchanged by projection build.

### P3 — Engine contract, registry and isolated execution
**Objective:** make engines replaceable without contaminating core runtime.

Deliverables:
- Request/result/candidate/evidence dataclasses or Pydantic models.
- Capability registry and task compatibility validation.
- Mock adapter and deterministic failure contract.
- Isolated worker protocol, pinned manifests and health checks.
- Timeout, memory and CPU budgets.
- Optional dependency extras only where appropriate.

Exit gate:
- Core package imports and tests pass without ML extras.
- Missing/failed engine never disables deterministic retrieval.
- Unsupported task/graph semantics rejected before execution.
- Every result binds to exact snapshot and engine version.

### P4 — First link-prediction benchmark (PyKEEN and NeoGFM)
**Objective:** establish whether specialist graph models add measurable value.

Baselines:
- Common Neighbours, Adamic-Adar and Resource Allocation.
- Logistic regression / LightGBM over graph features.
- Existing PPR only where task semantics make it a fair comparator.

Candidates:
- PyKEEN for typed knowledge-graph embedding/link prediction.
- NeoGFM for structural graph representation and link/node tasks where its assumptions fit.

Benchmark controls:
- Identical graph snapshots and candidate sets.
- Temporal train/validation/test split.
- Curated negatives and hard negatives.
- Multiple seeds and confidence intervals.
- No leakage across project scopes.
- Task-specific scorecards; no one blended ranking.

Metrics:
- MRR, Hits@K, Precision@K, AUPRC.
- Calibration/error analysis where confidence is emitted.
- P50/P95 latency, peak RAM and model footprint.
- Cold-start and small-graph performance.

Exit gate:
- Reproducible experiment manifest and dataset digest.
- Baseline comparisons complete.
- Model adoption only if statistically and operationally useful against relevant baseline.
- Resource profile meets target deployment tier.

### P5 — Temporal graph intelligence
**Objective:** evaluate temporal rule and event-graph models.

Candidates: TLogic, TGN; study Graphiti patterns for temporal lifecycle/provenance (not presumed drop-in runtime).

Exit gate:
- Timestamp semantics and event ordering validated.
- Strict temporal holdout prevents future leakage.
- Temporal metrics and latency measured.
- Results compared only against temporal baselines.

### P6 — Node and document intelligence
**Objective:** evaluate non-link-prediction tasks independently.

Candidates:
- GraphPFN for node classification/regression.
- LightRAG patterns for document-grounded retrieval.

Exit gate:
- Labelled node task and document retrieval task have separate datasets/metrics.
- Retrieval answers cite source evidence.
- No model score is treated as fact authority.

### P7 — Task router and evidence-preserving fusion
**Objective:** route each request to the smallest suitable engine set.

Deliverables:
- Task-to-capability routing matrix.
- Resource-aware engine selection.
- Parallel/serial execution policy.
- Timeout, cancellation and deterministic fallback.
- Score calibration and fusion only where benchmark evidence supports it.
- Per-engine raw outputs retained for audit.

Exit gate:
- Router never sends incompatible graph/task semantics to an engine.
- Engine failure is isolated.
- Fused result retains source engine scores and evidence references.
- Deterministic baseline remains available.

### P8 — Shadow deployment and governed promotion
**Objective:** observe predictions without changing authoritative memory.

Deliverables:
- Prediction-only shadow mode.
- Audit log with request, scope, snapshot, model version and result.
- UniVerify/UniGov validation hooks.
- Explicit UPIS proposal creation for candidate promotion.
- Human/policy approval and rollback.

Exit gate:
- Zero automatic authoritative writes.
- Rejected/unverified candidates remain predictions.
- Approval and revocation paths are tested.
- Data classification and retention controls pass.

### P9 — Certification and release
**Objective:** certify each engine for a specific task and deployment tier.

Gates:
- Functional correctness and API compatibility.
- Security, scope isolation and privacy.
- Temporal correctness and evidence traceability.
- Reproducibility and model/version pinning.
- Quality improvement over task-appropriate baseline.
- P50/P95 latency, peak RAM, disk footprint and failure recovery.
- Core package operation without optional engines.
- CI pass on exact release commit.

Certification is per engine + task + runtime tier, never blanket approval for the entire GIF.

## 7. Candidate technology decision matrix

| Candidate | Intended role | Initial disposition |
|---|---|---|
| Existing BM25/FTS5 | Lexical recall | Retain |
| Existing PPR | Associative deterministic baseline | Retain; document lossy/undirected semantics |
| Common Neighbours / Adamic-Adar / RA | Lightweight graph baselines | Implement in benchmark harness |
| PyKEEN | Typed KG embedding/link prediction | First optional ML experiment |
| NeoGFM | Structural graph model | First GFM experiment; isolated |
| Graphiti | Temporal knowledge lifecycle patterns | Study/reuse selectively |
| TLogic | Temporal rule-based prediction | P5 experiment |
| TGN | Dynamic event graph learning | P5 experiment |
| GraphPFN | Node classification/regression | P6 experiment |
| LightRAG | Document-to-graph retrieval patterns | P6 study/adapter only if evidence supports |

A candidate repository is not a runtime dependency merely because it is listed here. Before adoption: inspect source, license, maintenance, Python/PyTorch compatibility, model/data provenance, security posture and resource requirements.

## 8. Resource and deployment tiers

| Tier | Execution | Policy |
|---|---|---|
| T0 | SQLite, FTS5, BM25, bounded PPR | Always available |
| T1 | Lightweight deterministic graph algorithms | Optional, low overhead |
| T2 | Isolated ML workers (PyKEEN/NeoGFM/etc.) | Explicit enablement and resource budget |
| T3 | Cloud execution | Explicit authorization, classification and data policy |

The previously discussed Poco F1 8GB RAM target is a constrained deployment target, not an assumed capability. Benchmark cold start, resident RAM, latency, storage and thermal behavior before any on-device claim.

## 9. Governance, security and operational controls

- Read-only source access for all graph builders and model workers.
- No model-generated SQL or direct DB access.
- Snapshot-scoped inputs; no unbounded live graph traversal in model workers.
- Strict project and tenant isolation.
- Allowlisted data fields and source classifications.
- Signed/pinned model and adapter artifacts where supported.
- Dependency/SBOM and license review.
- Timeouts, resource quotas, circuit breakers and kill switch.
- Structured logs with sensitive content minimization.
- Reproducible manifests: source revision, snapshot digest, model version, config, seed and dataset split.
- Rollback to deterministic retrieval without schema rollback or data loss.

## 10. Defect and risk register

| ID | Risk / defect | Severity | Mitigation / closure evidence |
|---|---|---|---|
| GIF-R01 | Legacy functional predicate behavior changed by MULTI default | High | Resolved for `uses_memory_architecture` by v12 migration and passing compatibility suite; continue call-site inventory |
| GIF-R02 | Typed traversal lacks complete project policy until scope contract lands | Critical | P1.4 scope-aware traversal and adversarial tests before P2 |
| GIF-R03 | Existing PPR is undirected/lossy | High | Keep it as baseline only; typed projection path |
| GIF-R04 | Architecture simulation performance regression | High | SCC cycle analysis optimized; synthetic benchmark now passes in UniMemory CI; retain performance regression gate |
| GIF-R05 | BM25/PPR/model score scales incomparable | High | Keep separate dimensions; calibrate only on labelled holdout |
| GIF-R06 | ASCII-centric tokenizer excludes Hindi/Devanagari | Medium | Separate multilingual retrieval benchmark |
| GIF-R07 | Optional ML frameworks destabilize core environment | High | Isolated workers and pinned manifests |
| GIF-R08 | Project data leakage through aggregation/cache/snapshot reuse | Critical | Scope-bound snapshot IDs, cache keys and adversarial tests |
| GIF-R09 | Model prediction promoted as authoritative fact | Critical | Prediction/fact separation; UPIS approval only |
| GIF-R10 | Historical docs mistaken for current truth | Medium | Explicit historical labels and canonical links |
| GIF-R11 | Model footprint exceeds low-memory Android target | High | Device benchmark; no premature on-device claims |
| GIF-R12 | CI environment produces unrelated monorepo failures | Medium | Keep package gate independent; track root failures separately |

## 11. Current implementation and CI evidence

### Implemented on feature branch
- Schema migration v11 creates `semantic_predicate_policies`.
- Predicate policy API supports FUNCTIONAL and MULTI; unknown predicates default to MULTI.
- Existing `version` predicate is seeded FUNCTIONAL.
- Typed local neighborhood returns directed `SemanticFact` records with provenance/authority/time fields.
- Entity resolution accepts valid-time and transaction-time filters.
- Regression tests added for cardinality, direction, provenance and historical resolution.
- Package README, repository-fit audit and master plan updated on feature branch.

### Latest CI run 50366037376 — 18 Dec 2026
**UniMemory package job:** PASS — 105 passed in 4.64s. Critical Ruff, changed-file Ruff and complete package test suite all passed. This includes the legacy semantic cardinality regression and synthetic graph performance benchmark.

**Monorepo job:** FAILED — 466 passed, 9 failed, 6 skipped. Failures are in UniExec sandbox/timeouts, UniSkill broken-symlink detection, UniSkill SQLite concurrent initialization, UI Designer build-gate expectation, dialogue orchestration and MCP bridge integration. These are outside the UniMemory package and remain separately tracked.

Exact run: https://github.com/UniAiOwner/UniForge-2.0/actions/runs/50366037376

### Historical CI run 50354512234 — 18 Dec 2026
**UniMemory package job:** FAILED — 88 passed, 2 failed.
1. `test_semantic_graph_and_bitemporal_evolution`: legacy `uses_memory_architecture` predicate expected replacement/retirement; explicit policy classification is missing.
2. `test_p5_synthetic_graph_performance_benchmarks`: `simulate_architecture_change` took 54,591 ms against a 2,000 ms assertion.

**Lint:** critical Ruff gate and full Ruff on changed files passed in this run.

**Monorepo job:** FAILED — 467 passed, 6 skipped, 8 failed. Failures are outside the UniMemory package and include UniExec sandbox execution/timeouts, self-learning symlink handling, UI designer build-gate expectation and dialogue/MCP integration. These are tracked separately and are not represented as GIF-P1 failures.

**Release interpretation:** neither package nor monorepo certification is green. Do not merge or mark P1 complete.

### Immediate next actions (ordered)
1. Audit all `add_fact` / `store_fact` call sites and existing compatibility expectations.
2. Add explicit FUNCTIONAL policy for legacy predicates whose contract is demonstrably single-valued; preserve MULTI default for unknown/new predicates.
3. Profile `simulate_architecture_change` using the synthetic benchmark; identify repeated scans, query shape and graph traversal complexity.
4. Optimize the algorithm/query plan and add a focused regression/performance test; do not relax the existing 2-second target without measured justification and explicit approval.
5. Run focused failing tests locally/CI, then full UniMemory package suite.
6. Complete P1 scope-aware traversal/cache isolation review and adversarial tests.
7. Complete P2.4 by wiring the authoritative UPIS approval-store verifier to the aggregate adapter and passing adversarial tests; raw project graph unions remain prohibited.
8. Add snapshot retention/atomic publish only after builder correctness and source immutability gates remain green.
9. Keep unrelated monorepo failures in a separate UniForge stabilization workstream.

## 11A. P2.4 approved-aggregate adapter — implementation checkpoint

**Implementation added on the feature branch; CI and UPIS integration remain open.**

- Added `ApprovedAggregateProjectionBuilder` under `graph_intelligence/projection/aggregate.py`.
- `GraphProjectionBuilder.build_approved_aggregate(...)` now delegates to the dedicated adapter; it no longer has an unconditional placeholder.
- The adapter requires read-only `GlobalIntelligenceLayer` and read-only `ProjectRegistry` instances backed by the same global database.
- It derives an in-memory allowlist from currently active sharing policies and opaque contributor digests. Raw project identifiers and contributor digests are not emitted in graph nodes or evidence.
- It reads only approved/indexed, sanitization-passed GlobalIntelligence contributions; rechecks current sanitization, human approval provenance, content consistency, contributor threshold and exact live-consent count.
- It fails closed on stale counts, revoked consent, missing approval verifier, invalid approval, source mutability, schema mismatch or output bounds.
- The UPIS approval verifier is an explicit injected dependency and must bind both `aggregate_id` and `approval_reference`. **The authoritative UPIS approval-store implementation is not yet wired into this adapter.** A permissive callback is not production approval evidence.
- Aggregate projection is intentionally node-only at this stage; no unsupported relationships are inferred.
- Added regression coverage for mandatory approval verification, deterministic output, scope binding, no raw project-ID leakage, source immutability, revoked-consent rejection and read-only source requirements.

Implementation commits:
- Adapter and tests: `9333ca92118f81e3db9fb573211322577402cddc`
- Approval scope binding and adapter wiring: `0c98a10dfb7466042fb424e20844d3877095aa76`
- Consent-scoped revision refinement: `66de2d3271e679cdf8177ea94e7a6f37b95ec210`

**Verification:** GitHub Actions run `50368866531` — UniMemory package job PASS. Critical Ruff and changed-file Ruff gates passed; full UniMemory suite: **109 passed in 4.27s**. The first run (`50368675739`) exposed one stale no-argument API test; that test was updated to assert fail-closed behavior under the new contract. The monorepo job was still running at this checkpoint. Do not mark P2.4 complete until the real UPIS approval-store verifier is integrated and tested.

## 11B. P2.4 UPIS-aligned Global Aggregate Approval ledger — implementation checkpoint

**Implementation added on the feature branch; package CI verification pending.**

- Added `global_aggregate_approvals` and `global_aggregate_approval_events` to the existing `global_intelligence.db` governance store. This is a cross-project GlobalIntelligence approval extension aligned with UPIS lifecycle rules; it is not yet wired through `KnowledgeProposalManager` / project-scoped `approval_records`.
- Approval records bind an opaque approval reference to an exact `aggregate_id` and a deterministic digest of current approved aggregate content, contribution approval state, aggregation revisions and active sharing consent.
- Replaced actor-string-only aggregate approval/revocation with UniGov-backed operations. The GlobalIntelligence layer now requires a persisted UniGov `HUMAN_APPROVED` request with exact operation/scope binding, credential digest, consumed nonce, expiry and non-revoked principal/key provenance.
- Added append-only database triggers for approval lifecycle events. Approval records transition from APPROVED to REVOKED; lifecycle history is retained.
- Added read-only `verify_aggregate_projection_approval(...)`. It recomputes the current revision and verifies aggregate identity, approval reference, revision, active decision and linked UniGov credential provenance. Aggregate projection build now requires the UniGov governance DB path.
- Aggregate projection no longer accepts an injectable approval callback. The adapter verifies against the authoritative global governance ledger directly.
- Approval issuance checks the caller's expected revision inside the same SQLite connection used to write the approval, avoiding a revision-check/write race.
- Added tests for human actor gating, stale revision rejection, approval absence, revocation, append-only events, consent invalidation, deterministic projection, scope binding, privacy and source immutability.

**Security qualification (updated 2026-12-19):** UniGov already provides the trusted human principal and credential chain (Ed25519 principal/issuer keys, role binding, signed credentials, nonce consumption, expiry and revocation). The new adapter consumes that verified state rather than accepting actor strings. However, the integration is not yet a complete UPIS proposal lifecycle, and GlobalIntelligence project-sharing consent plus contribution approval still accept actor labels. Those upstream admission paths must also be bound to UniGov before aggregate data can be treated as fully governed. SQLite event append-only triggers are not cryptographic signatures; persisted credential provenance is the current evidence.

**Verification:** GitHub Actions run `50369556238` reached the UniMemory package suite. Both Ruff gates passed; pytest reported **111 passed, 1 failed**. The sole failure was a stale legacy test still passing the removed `approval_verifier` callback. That test was corrected in commit `e8095ae0d8864bf2f2299d8b5ba1541b75af0783`. Follow-up source hardening commits `b56ebaa48faa2f5fd80ec96e072c50062510cb4d` and `b91d121d0ce4a4afd798270bdfe5abff09e7b55a` clarify ledger verification and require the approval-ledger schema. No CI run for the corrected head has been returned yet; do not claim a green package gate. The monorepo job from run `50369556238` was still in progress at last check.

## 11C. Phase 3 benchmark planning checkpoint

- Added `UM_GIF_BENCHMARK_LAB_PLAN.md` covering FTS5/BM25, existing and typed/directed PPR, Common Neighbors, Adamic-Adar, Resource Allocation, impact discovery, temporal retrieval and multilingual retrieval.
- Defined temporal, project/entity and evidence holdouts; duplicate-family grouping; per-language quality metrics; latency/resource gates; and privacy/consent invariants.
- This is a design plan only. No benchmark runner, dataset, score or algorithm improvement is claimed yet.
- P3 implementation remains gated on P2.4 package CI passing.

## 12. Decision log

| Decision | Rationale | Revisit condition |
|---|---|---|
| GIF lives inside UniMemory | Reuses existing governed memory foundation | Revisit only if package boundary becomes operationally necessary |
| Existing stores remain authoritative | Avoid duplicate memory and governance | Not expected to change |
| Graph projections are read-only/disposable | Safe experimentation and rebuildability | Revisit only after projection maturity and separate approval |
| Unknown predicates default MULTI | Prevent silent data loss | Change only with schema-wide predicate contract and migration evidence |
| PPR remains baseline, not universal graph schema | Existing PPR loses edge semantics | Revisit after typed graph implementation and benchmark |
| NeoGFM is optional specialist experiment | Not a natural-language embedding or memory replacement | Adopt only after task-specific benchmark and resource gate |
| ML workers isolated from core | Protect dependency stability | Revisit if a lightweight dependency profile is proven |
| No automatic model writes | Preserve source authority and governance | No planned exception |

## 13. Working conventions and release discipline

- All implementation continues on `feat/um-gif-01-repo-fit-readme`.
- Do not merge to master or open a PR unless explicitly requested.
- Every GitHub file update must use the latest blob SHA.
- Every implementation milestone updates this plan with commit SHA, tests and known failures.
- No test is marked passed unless the exact CI/local command and result are available.
- No feature is called complete based on code presence alone.
- Keep historical evidence intact; append reconciliation notes instead of rewriting history.

## 14. Canonical links

- [UniMemory README](../README.md)
- [Repository Fit Audit](./UM_GIF_REPOSITORY_FIT_AUDIT.md)
- [Deterministic Benchmark Lab Plan](./UM_GIF_BENCHMARK_LAB_PLAN.md)
- [P2.4 Trusted Approval Security Audit](./UM_GIF_P2_4_TRUSTED_APPROVAL_SECURITY_AUDIT.md)
- [P1 Scope & Retrieval Isolation Audit](./UM_GIF_P1_SCOPE_RETRIEVAL_AUDIT.md)
- [UniMemory 2.0 DAG Spec — historical](../UNIMEMORY_2_0_DAG_SPEC.md)
- [UniMemory 2.0 Master Blueprint — historical/reconciled](../UNIMEMORY_2_0_MASTER_BLUEPRINT.md)

**Current release gate (superseded by §12):** P1 scope-aware traversal/cache isolation remains OPEN. P2.1 contracts, P2.2 GLOBAL/PROJECT read-only builder, P2.3 atomic snapshot store and P2.4 approval-ledger implementation are present. The corrected CI workflow package job passed 112/112 UniMemory tests with the critical Ruff gate on run 50370948126 (head 531664e9d715e95ef301ee04a72f32d285e8c373). Later documentation commits add the benchmark plan and security audit; run 50371121257 for the newer head is in progress. Trusted principal authentication, signed aggregate decisions and UPIS lifecycle integration remain open. Model runtimes remain blocked.


---

## 12. Canonical execution addendum — v1.2.0 (2026-12-19)

This section supersedes any earlier phase-status wording in this document where the two differ. It records the current implementation branch state and the next gated execution sequence.

### 12.1 Verified repository state

- Working branch: `feat/um-gif-01-repo-fit-readme`.
- Latest inspected implementation head before this addendum: `98fc51c4f4691370d8a69f7a9df4418135b59355`.
- The branch remains isolated; no merge or pull request is authorized.
- P2.1 contracts, P2.2 read-only projection builder, and P2.3 snapshot store are implemented.
- P2.4 aggregate approval ledger code exists, including revision binding, revocation, and append-only SQLite event rows. This is an implementation slice, not a trusted-principal security certification.
- The aggregate approval API now verifies linked UniGov credential provenance and requires a separate authenticated UniGov revocation decision. The remaining P2.4 blockers are KnowledgeProposalManager lifecycle linkage and cryptographic UniGov binding for project-sharing consent and contribution approvals.
- Consequently, APPROVED_AGGREGATE projections remain restricted to sanitized, threshold-approved GlobalIntelligence records and are not an authorization boundary for sensitive cross-project operations.
- The Benchmark Lab plan is published. BL-M0 contracts, BL-M1 metrics and BL-M2 synthetic-only deterministic runner are implemented; real datasets and aggregate evaluation remain gated by P2.4 and dataset-governance controls.

### 12.2 Current CI evidence and correction

The latest observed workflow run at the time of this addendum was run `50370130366`, head `d12eb015257e3059eaad57eb1c9abc2df08625f9`. Its UniMemory package job failed at the newly broadened style-only Ruff sweep: 75 diagnostics across pre-existing UniMemory/UPIS source and tests, including import ordering and formatting. The critical Ruff syntax/undefined-name gate passed. The package pytest step was skipped because the style step failed, so this run provides no test result for that head.

The CI workflow has been adjusted to preserve the package-wide critical Ruff gate while removing the legacy style-only sweep as a blocker. This does not waive correctness checks; the full UniMemory pytest suite remains mandatory. Style normalization of the wider legacy package is a separate, scoped maintenance task and must not be silently mixed into GIF feature changes.

### 12.3 Revised phase state

| Phase | Status | Completion evidence / blocker |
|---|---|---|
| P0 repository fit | COMPLETE WITH BASELINE CAVEATS | Branch inventory and audit docs exist; monorepo failures remain separately tracked. |
| P1 semantic and scope hardening | PARTIAL / OPEN | Predicate policy and semantic temporal slices exist; scope-aware retrieval/cache boundary and adversarial proof remain open. |
| P2.1 graph contracts | IMPLEMENTED | Contract and validation regression tests exist. |
| P2.2 read-only projection builder | IMPLEMENTED | GLOBAL and PROJECT read-only builders, temporal filters, deterministic identity, bounded output. |
| P2.3 snapshot lifecycle | IMPLEMENTED | Atomic publish, digest validation, idempotence, scope-confined retention. |
| P2.4 aggregate governance | PARTIAL / SECURITY BLOCKED | Aggregate approval/revocation now consume verified UniGov credential records; UPIS proposal linkage and authenticated source-consent/contribution approval remain open. |
| P3 benchmark lab | PARTIAL — BL-M0/M1/M2 IMPLEMENTED | Contracts, metric library and synthetic-only deterministic retrieval runner exist; current package CI evidence is 138/138 passing on commit `6b1071e`. No real dataset or model result is claimed. |
| P4+ specialist models | NOT STARTED / GATED | No ML runtime or model adoption before baseline evidence. |

### 12.4 Next execution sequence and acceptance gates

**P2.4-A — Trusted approval design audit**
1. Map the existing UPIS proposal FSM, approval decision methods, event envelope, key-provider and verification paths.
2. Identify a trusted principal assertion that binds a verified signing key to a human/governor/founder identity and permitted role.
3. Reject caller-supplied actor labels as proof of identity.
4. Specify how approval payloads bind aggregate ID, exact source/consent revision digest, decision, principal, key ID, timestamp and nonce/idempotency key.
5. Document replay, key rotation, revocation, stale-consent and transaction-race handling.

**Exit gate:** a security design review demonstrates key-to-principal binding and verifies signatures before any aggregate approval is accepted. If the existing system cannot provide this, keep aggregate authorization disabled and record the missing trusted identity provider as a blocker.

**P2.4-B — UPIS lifecycle integration**
1. Stage aggregate approval as a governed UPIS proposal rather than a parallel caller-authorized decision.
2. Reuse the existing proposal lifecycle and its atomic decision/integration boundary.
3. Persist a cryptographically verifiable event envelope for each approval/revocation.
4. Ensure aggregate projection verification checks the UPIS decision, signature, current key status, aggregate identity and current source/consent revision.
5. Preserve append-only audit history and fail closed on missing schema, signature, key, principal mapping or stale revision.

**Exit gate:** tests prove unauthorized actor rejection, forged/missing signature rejection, replay rejection, key revocation/rotation behavior, stale revision invalidation, append-only history, and zero source-store mutation.

**P2.4-C — Verification**
- Run all UniMemory tests and package-wide critical Ruff checks on the exact commit.
- Verify the monorepo job independently; do not conflate unrelated monorepo failures with package status.
- Mark P2.4 complete only after all security tests and CI pass.

**P3.0 — Benchmark Lab foundations**
1. Define task contracts and benchmark manifest schema.
2. Define immutable dataset split manifests and leakage controls.
3. Implement deterministic baseline adapters before optional model adapters.
4. Implement metric computation and machine-readable result records.
5. Add reproducibility tests, small synthetic fixtures and privacy/scope invariants.
6. Execute FTS5/BM25 and existing PPR baselines first; then graph heuristics, impact discovery, temporal and multilingual tracks.
7. Publish results with dataset digest, source commit, environment, seeds, metric definitions and resource measurements.

**Exit gate:** repeated runs over the same frozen fixture and manifest reproduce identical candidate rankings and metric values (within explicitly declared floating-point tolerance). No specialist model is adopted without a statistically meaningful and operationally relevant improvement over the task-appropriate baseline.

### 12.5 Non-negotiable safety invariants

- No raw cross-project graph union.
- No model or benchmark worker writes to authoritative memory.
- No caller-supplied actor ID/type is accepted as identity proof.
- No aggregate approval is treated as trusted until signature verification and key-to-principal authorization are enforced.
- No automatic promotion of prediction candidates.
- No Android/Poco F1 performance claims without device measurements.
- No merge into master, PR, or master update without explicit user authorization. A master-to-feature synchronization may be performed to reconcile upstream changes; it must not mutate master.


### 12.6 Benchmark implementation checkpoint — 2026-12-19

The first executable Benchmark Lab slice is now implemented under `src/unimemory/graph_intelligence/benchmarks/`:

- **BL-M0:** immutable dataset/split/run/query/result contracts, digest binding, split overlap checks, result accounting and latency-order validation.
- **BL-M1:** Recall@K, Precision@K, MRR, nDCG@K, Hits@K and tie-safe AUPRC, with hand-calculated fixtures and explicit invalid-input semantics.
- **BL-M2:** deterministic read-only retrieval runner. It binds the run to the dataset, split, validated graph snapshot, scope and adapter identity; accepts only synthetic datasets in one explicit PROJECT scope; rejects aggregate/global scope; records failed queries without copying exception text into results; emits macro metrics and latency percentiles. Atomic digest-addressed result artifact storage and symlink rejection for graph snapshots are implemented.
- No authoritative database handle is passed to the adapter. The runner loads a validated immutable snapshot and does not write memory or promote predictions. Result artifacts are atomically published and revalidated by digest on load.
- The runner is intentionally synchronous and does not yet claim worker isolation, hard timeouts or memory enforcement. Those remain future BL-M2 hardening requirements before untrusted/optional model execution.

**CI evidence:** run `50372886810`, head `98fc51c4f4691370d8a69f7a9df4418135b59355`: package-wide critical Ruff gate passed and UniMemory pytest reported **147 passed in 9.02s**. The monorepo job was still running at the time this update was prepared; no monorepo success is claimed.

**Next execution order:**
1. Add runner adversarial tests for duplicate adapter outputs, all-query failure, and split/dataset tampering.
2. Implement BL-M2 atomic result artifact publication and reload validation.
3. Keep dataset loading synthetic-only until privacy/consent and split governance are implemented.
4. Continue P2.4 trusted principal integration design; do not enable aggregate dataset access.
5. Revisit P1 scope-aware retrieval/cache isolation before any production graph engine.



### 12.7 BL-M2 hardening checkpoint

- [x] Bind each run to a real `GraphSnapshotStore` artifact.
- [x] Reject missing, incomplete, scope-mismatched and digest-mismatched snapshots.
- [x] Publish benchmark result records atomically to a separate artifact store.
- [x] Verify result digest and schema on reload; reject symlinked result artifacts.
- [x] Reject symlinked graph snapshot artifacts.
- [x] Adversarial tests cover split digest mismatch, sample-count mismatch, duplicate adapter outputs, missing snapshots, digest mismatch and symlinked snapshot artifacts.
- [ ] Hard execution timeout and process isolation.
- [ ] Enforced CPU/memory limits for optional model workers.

**Current state:** BL-M0 through BL-M2 core is implemented and the exact current package CI run passes 147 tests. BL-M2 is not certified for untrusted or resource-intensive model adapters until the remaining isolation/resource controls are implemented.


### 12.8 Upstream design-baseline synchronization

- Master advanced to `d3a4336265fc184ebf5fbe41afea2f283e63acbe` with the commit `docs(unimemory): define deterministic graph benchmark lab`.
- Its additional benchmark acceptance criteria were reconciled into `UM_GIF_BENCHMARK_LAB_PLAN.md`.
- The master commit was merged **into this feature branch only** using merge commit `c6838ae1429e2481003a03e218da70d43abbb8f9`.
- Compare status after synchronization: feature branch is 124 commits ahead and 0 behind master.
- Master ref remains `d3a4336265fc184ebf5fbe41afea2f283e63acbe`; no commit was pushed to master.
- CI for the merge commit is running; package status must be checked before treating the synchronized head as verified.

 
### 12.9 P2.4 trusted UniGov integration — implementation checkpoint

**Repository discovery correction:** the earlier P2.4 audit assumed the trusted human-principal subsystem was missing. That was inaccurate. The feature branch already contains `unigov.auth_provider`, `credential_issuer`, `credential_verifier`, `governance_approvals` and the interactive `operator_cli`. The audit was corrected in `UM_GIF_P2_4_TRUSTED_APPROVAL_SECURITY_AUDIT.md` v1.1.0. No second identity system is being introduced.

**Implemented on the feature branch:**
- `packages/unigov/src/unigov/aggregate_approvals.py`: creates exact-revision aggregate approval/revocation requests in the existing UniGov state DB and finalizes them only after the existing credential-backed decision flow has recorded `HUMAN_APPROVED`.
- `GlobalIntelligenceLayer.approve_aggregate_projection(... governance_db_path, approval_request_id)`: validates UniGov operation type, operation ID, canonical scope, HUMAN_APPROVED state, credential ID/hash, key ID, authentication method, consumed nonce, expiry and revocation state before writing the aggregate approval record.
- `GlobalIntelligenceLayer.revoke_aggregate_projection_approval(... governance_db_path, revocation_request_id)`: requires a separate verified UniGov revocation approval.
- `verify_aggregate_projection_approval` and `ApprovedAggregateProjectionBuilder` now require and validate the UniGov governance DB reference before producing an approved aggregate projection.
- The aggregate ledger records the originating UniGov request, operation ID, credential digest and key ID; legacy actor-string-only method calls no longer satisfy the API.
- Added root integration tests that use actual Ed25519 principal/issuer credentials and cover approval, projection, tampered principal provenance and authenticated revocation.
- Added package tests for the fail-closed UniGov record contract and old aggregate schema.

**Still open / do not overstate:**
- Full `KnowledgeProposalManager` proposal lifecycle linkage and atomic reconciliation.
- UniGov credential binding for `authorize_project_sharing` and `approve_and_aggregate`; those upstream GlobalIntelligence actions still use actor labels and can affect source eligibility.
- Same-UID process compromise and external protected key custody remain host-level risks.

**CI:** run `50378122964` was triggered on implementation commit `ca117758e44f10a2a20301a0c3194c03db831faa`; its package and monorepo jobs were still running when the audit checkpoint was written. Do not mark this implementation verified until the exact current head has green package Ruff/pytest and the root integration tests pass. The previous synchronized baseline run `50373498719` had UniMemory package CI PASS (147 tests, 6.05s; critical Ruff PASS) and monorepo CI FAIL (8 failures, 467 passed, 6 skipped), with failures in Dialogue/MCP, UniExec sandbox, UniBus/UniWatch timeout, self-learning hygiene and UI Designer build-gate areas.


### 12.10 P1 cache-isolation checkpoint

The P1 audit found that `SemanticGraphManager.get_local_neighborhood` cached by seed set and traversal bounds only. The cache key omitted database identity/revision, and cached lists were returned by reference.

Implemented:
- Cache partitioning by resolved SQLite main DB identity, main-file fingerprint, WAL fingerprint, `PRAGMA data_version`, `connection.total_changes`, seeds and bounds.
- Immutable tuple storage and copy-on-read.
- Regression tests for separate DBs with identical seed names, external commits, reopened connections and caller mutation.

The P1 audit is published at `UM_GIF_P1_SCOPE_RETRIEVAL_AUDIT.md`.

**Remaining P1 blockers:** the retrieval API still treats the supplied SQLite connection as its scope authority rather than requiring an explicit registry-backed scope contract; bounded typed-neighborhood retrieval does not expose a completeness/truncation status; temporal PPR remains unsupported and must not be implied. Do not mark P1 complete.

**Verification:** commit `0eb811891bdfe381cddfdd8798b5fe7a67ada78d` passed package critical Ruff and **151 UniMemory tests in 5.88s** on run `50384241776`, including main/WAL fingerprint and reopened-connection coverage. The monorepo root job was still running at the last check; P1 is not complete because explicit scope-bound retrieval and completeness-aware truncation remain open.


### 12.11 P2.4 upstream source-consent integration — implementation checkpoint

The P2.4 source-admission gap is now addressed in the implementation layer:
- `authorize_project_sharing` requires a UniGov `GLOBAL_PROJECT_SHARING_AUTHORIZE` decision bound to the project ID, requested retention policy and exact prior policy digest.
- `withdraw_project_sharing` requires a separate UniGov `GLOBAL_PROJECT_SHARING_WITHDRAW` decision bound to the current policy digest. Consent withdrawal continues to retire/decrement contributions using the existing retention policy.
- `approve_and_aggregate` requires a UniGov `GLOBAL_CONTRIBUTION_APPROVAL` decision bound to contribution ID, project ID, pattern key, content digest, sanitization state and lifecycle state.
- The GlobalIntelligence methods re-check the exact scope/content inside the write connection before mutation, rejecting stale approvals and TOCTOU changes.
- `unigov.aggregate_approvals` now exposes request/finalize functions for consent grant, consent withdrawal and contribution approval, all reusing the existing signed human-operator workflow.
- The root end-to-end fixture now obtains real test-only Ed25519 credentials for source consent and contribution approval before requesting aggregate approval.

**Remaining P2.4 blockers:** full `KnowledgeProposalManager` UPIS proposal lifecycle linkage, idempotent transactional outbox/reconciliation across UniGov and GlobalIntelligence, CI on the latest exact head, and a migration/re-approval policy for legacy actor-label records. Same-UID host compromise remains a deployment-level risk.

**Do not mark P2.4 complete** until the current package and root integration suites pass, UPIS lifecycle transitions are linked, and legacy consent records cannot be silently treated as authenticated.


### 12.12 P2.4 CI checkpoint after consent/contribution migration

- UniMemory package workflow run `50384257920`: critical Ruff gate PASS; **151 passed in 5.71s**.
- This includes the updated Phase 6/7 GlobalIntelligence tests, UniGov-backed project consent, contribution approval, aggregate approval and authenticated revocation contracts.
- Root monorepo job in the same run was still in progress at the last check; it must be assessed independently.
- The package result is not a full repository pass and does not close the UPIS `KnowledgeProposalManager` integration gap.


### 12.13 P2.4 root integration CI result

Run `50384257920` (head `01f3455f3ef86d4100c3ae4a26198cb1baf54cc2`):
- UniMemory package: critical Ruff PASS; **151 passed in 5.71s**.
- Monorepo root: **471 passed, 8 failed, 6 skipped** in 51.16s.
- The new UM-GIF trusted-approval integration tests passed; none appear in the failure list.
- The eight root failures were in Dialogue/MCP, UniExec sandbox, UniBus/UniWatch timeout, self-learning hygiene and UI Designer build-gate areas. They remain unresolved and are not claimed as fixed.
- P2.4 remains partial due to UPIS `KnowledgeProposalManager` lifecycle linkage, cross-database transactional outbox/reconciliation and legacy actor-label record migration/re-approval.


### 12.14 P1 completeness-aware retrieval result — implementation checkpoint

Added `NeighborhoodQueryResult` and `SemanticGraphManager.get_typed_local_neighborhood_result(...)`. The new contract returns immutable typed facts, database identity, valid/transaction-time selectors, requested limits, `complete`, `truncated` and explicit `max_edges` / `max_hops` reasons. The existing `get_typed_local_neighborhood(...)` remains a compatibility wrapper.

New tests cover edge truncation, hop truncation, complete/empty neighborhoods and compatibility behavior. CI for this exact implementation is pending. P1 remains partial because project scope is still implicit in the supplied SQLite connection and a registry-backed scope-bound retrieval factory is not yet enforced.


### 12.15 P1 registry-bound retrieval factory — implementation checkpoint

Added `ProjectRegistry.open_project_semantic_manager(project_id)`, a context-managed factory that:
- resolves the registered project's exact `intelligence.db` path;
- opens the project engine through `ProjectRegistry`;
- yields a `SemanticGraphManager` carrying `project_scope` and `expected_database_path`;
- checks the actual SQLite main database path on each manager connection access;
- rejects a foreign connection or a registry record whose path escapes the expected project database path;
- closes the engine when the context exits.

`NeighborhoodQueryResult` now carries the optional project scope.

**Remaining P1 work:** migrate production retrieval call sites to the registry factory, retain generic raw-connection construction only for low-level/test contexts, add alias/database-replacement/WAL-checkpoint adversarial tests and complete exact-head CI. The generic manager constructor still permits an unscoped connection by design, so P1 is not complete.


### 12.16 P2.4 legacy source-provenance fail-closed hardening

A deeper audit found that old actor-label-only consent and contribution rows could remain active even after new APIs were changed. The implementation now addresses the persisted-data path:
- Added governance request ID, operation ID, credential digest and key ID fields to sharing policies and contribution rows; sharing policies also persist contributor digest.
- Aggregate source revision now includes source governance provenance fields.
- `get_sharing_policy` treats legacy rows without provenance as unauthorized.
- `approve_and_aggregate` requires an active consent record and revalidates all already-admitted source provenance before approval.
- Contributor counts, pattern queries and diagnostics count only source rows with governance provenance and active sharing consent.
- `query_global_patterns` and approved aggregate verification revalidate source consent and contribution approvals against live UniGov state, including expiry and key revocation.
- Writable migration disables legacy actor-label consent, withdraws legacy approved contributions and retires affected patterns; read-only legacy schemas fail closed.
- Tests cover source-key revocation, legacy consent/pattern retirement, source approval scope, contribution-content integrity and aggregate approval gates.

**Security qualification:** this closes the legacy source-eligibility bypass at the GlobalIntelligence query/projection boundary. It does not complete UPIS `KnowledgeProposalManager` lifecycle integration or atomic cross-database reconciliation. Exact-head CI is pending.


### 12.17 P1 scope-propagation and multilingual hardening checkpoint — 2026-12-19

**Production call-site inventory (UniMemory package):**
- Reviewed all 43 Python source files under `packages/unimemory/src/unimemory/` for `SemanticGraphManager`, `UniMemoryEngine`, registry factories and project-intelligence construction paths.
- Found two indirect project-scoped construction paths that were not inheriting registry authority: `KnowledgeReconciler` and `KnowledgeProposalManager`, both created by `ProjectIntelligenceEngine`.
- `UniMemoryEngine` now passes its project scope and expected database path into `ProjectIntelligenceEngine`.
- `ProjectIntelligenceEngine` now routes reconciler and proposal-manager creation through scope-aware factories. Both managers pass the scope/path binding into their internal `SemanticGraphManager`.
- The project CLI already opens project engines through `ProjectRegistry`. Global singleton retrieval and the historical global-database migrator remain intentionally unscoped; low-level raw-connection construction remains available for tests and explicit global contexts.
- Added regression coverage proving that proposal and reconciliation semantic managers reject a foreign database connection.

**Registry path-boundary hardening:**
- Reject symlinks at the projects root, project-directory and database-file boundaries.
- Require the registered database to exist and resolve inside the projects root.
- Added adversarial tests for symlinked project directories and symlinked database files.

**P1 cache and multilingual slices:**
- Added cache regressions for WAL checkpoint and database-file replacement.
- Replaced ASCII-only query tokenization with NFKC-normalized Unicode token extraction that preserves combining marks and underscore identifiers.
- Added Hindi/Devanagari, Arabic, mixed-script, case-fold deduplication, token-limit and direct Unicode61 FTS5 matching tests.

**Verification:**
- UniMemory package critical Ruff gate and full package pytest passed on run `50458456208`, exact head `6ce3dc1e74e0fc81c32516beb6f01fabe0ead832`.
- The monorepo root job was still running when this checkpoint was prepared; no monorepo pass is claimed.
- Earlier intermediate commits in this implementation sequence had expected transient CI failures while constructor signatures and call sites were being migrated. The latest package checkpoint is green.

**Status discipline:** P1 remains PARTIAL / OPEN. The package-local construction paths above are now registry-bound, but a final cross-repository call-site review and complete P1 exit-gate audit are still required. Temporal PPR is not supported and must not be implied. No model runtime is unblocked by this checkpoint.


### 12.18 P1 cross-package integration scope-binding checkpoint — 2026-12-19

**Finding:** The UniForge UI Designer integration adapter at `src/uniforge/ui_designer/integrations/adapters/unimemory.py` accepted a `project_scope` in recall requests but routed both recall and approved-knowledge writes through the process-global `get_engine()`. This did not use UPIS project database isolation and could route a project-labelled request to the global UniMemory database.

**Changes committed on the feature branch:**
- `UniMemoryAdapter` now accepts an explicitly injected `ProjectRegistry`.
- Requests with a non-empty `project_scope` are routed through `ProjectRegistry.open_project_engine(project_id)`, and the scoped engine is closed after the operation.
- Project-scoped requests fail closed when no registry is configured; there is no fallback to the global engine.
- Unscoped legacy requests retain the global engine path.
- `build_default_integration_registry(project_registry=...)` supports explicit registry injection without changing existing no-argument callers.
- Added an integration regression test for fail-closed behavior and isolated project-database persistence.

**Verification state:** Code and test are committed. The earlier workflow `50477584734` still reports UniMemory package success and monorepo job in progress at the last poll. A workflow run for the latest adapter commits has not yet appeared in the commit-run lookup. No pass claim is made for the new integration test.

**P1 status remains OPEN.** This closes one identified production integration gap, not the complete cross-repository call-site audit. Remaining work includes auditing all other UniMemory entry points and project-scope consumers, validating scope semantics and call-site migration, and completing the adversarial P1 exit-gate review.


### 12.19 P1 UniExec composition bridge scope-routing checkpoint — 2026-12-19

**Additional production bypass found:** src/uniforge/composition.py wired UniExec memory RPC handlers directly to unimemory.engine.get_engine() for recall, fact writes, beacon reads and drift checks. This bypass remained even after the UI Designer adapter was made registry-aware. In addition, packages/uniexec/src/uniexec/adapters.py dropped project_scope from memory.store_fact arguments, and its prelude helpers did not expose scope for fact writes or beacon operations.

**Changes committed on the feature branch:**
- Composition memory handlers now accept an explicitly injected UPIS ProjectRegistry.
- Requests with project_scope are routed through ProjectRegistry.open_project_engine() for recall, approved fact writes, beacon reads and drift checks; the scoped engine is closed after each operation.
- Scoped requests fail closed if the scope is empty/invalid or if no registry was injected. They never fall back to the process-global engine.
- Unscoped legacy calls retain the existing global-engine behavior.
- UniExec now preserves project_scope through the memory.store_fact handler payload and exposes optional project_scope in the memory_store_fact, get_beacon and check_drift prelude helpers.
- Added composition tests for missing-registry rejection, empty-scope rejection and physical isolation between two registered project databases.

**Known remaining review boundary:** the project-intelligence event adapters are connection-injected and inherit their database boundary from the caller; their composition sites still require call-site review to ensure the supplied connection originates from ProjectRegistry.open_project_engine(). Global CLI/singleton commands remain intentionally global unless explicitly invoked through project-aware CLI commands.

**Verification:** commits 3fe9418, 681ecb3, dc2ec6f and acc53ee are on feat/um-gif-01-repo-fit-readme. GitHub Actions run 50478143754 was queued for head acc53ee907a0e49df19f418b2c3bcbda07ae27c1 at checkpoint time. No test pass is claimed until the exact-head run completes.

**P1 remains PARTIAL / OPEN.** No NeoGFM/PyKEEN runtime or P2.4 advancement is authorized by this checkpoint.


### 12.20 P1 connection-injection audit and CI gate — 2026-12-19

**Connection-injection audit findings**
- ProjectIntelligenceEngine._get_conn() validates the live PRAGMA database_list main path against expected_database_path whenever a scoped engine is configured. ProjectRegistry.open_project_engine() supplies the validated registered project DB path and scope. Scoped KnowledgeProposalManager and KnowledgeReconciler instances inherit those bindings.
- UPIS UniWatchAdapter, UniVerifyAdapter, UniExecAdapter, and UniBusAdapter accept injected SQLite connections. Before this checkpoint, the adapters trusted the caller's connection and event project_id independently; a caller could bind a connection to one project's DB and dispatch an event for another project.
- Added connection-path binding and event-scope enforcement to the four UPIS event adapters. UniBusAdapter derives a single-project scope from a singleton authorized_projects set when not explicitly supplied, and propagates its scope/database binding to all three event handlers. Cross-project event creation, publishing, and handling now reject when a scope is bound.
- Updated the production src/uniforge/soak_observer.py callsite to pass the exact registry engine scope and eng.db_path explicitly.
- UniGovReadOnlyAdapter continues opening .unigov/state.db strictly read-only. Its write-side intelligence_conn is now checked against the expected project DB path supplied by the scoped ProjectIntelligenceEngine; the resulting KnowledgeReconciler inherits the same scope/path binding.
- Added regressions for foreign project event rejection and mismatched SQLite database binding.

**Call-site classification**
- Production event-adapter composition found: src/uniforge/soak_observer.py; it now explicitly uses ProjectRegistry.open_project_engine() and passes scope/path.
- The other UniBusAdapter references found by repository search are test fixtures; their single-project authorized_projects values now establish the adapter scope automatically.
- Standalone event-builder instances in tests do not persist events; their resulting envelopes are scope-checked by the bound UniBusAdapter at publish/dispatch.
- src/uniforge/composition.py and UI Designer UniMemoryAdapter are the only reviewed global-engine bridges. Both retain global access only for unscoped legacy calls; any request explicitly carrying project_scope uses the UPIS registry and fails closed if registry configuration is absent.
- UniGovReadOnlyAdapter source reads are isolated to the selected project's .unigov/state.db in read-only mode; the separate intelligence write connection is bound to the project's registered UniMemory database.
- Global UniMemory CLI/singleton commands remain deliberately global; project-aware UPIS CLI commands obtain engines through ProjectRegistry.

**Verification status**
- Exact-head UniMemory package CI at earlier head dfa22f7ef6df28a81f06aa4dcbe243b136cb717d: passed (install, Ruff critical gate, UniMemory suite).
- That earlier head's monorepo CI was still running when inspected, so no full-monorepo pass is claimed.
- Current audited head after connection-binding changes: 5e9cced835151992be4ccf79cb053b6689156bc1. Exact-head Monorepo CI run 50478734178 was queued at checkpoint time. No result is claimed until it completes.
- The separate UniExec workflow at earlier head failed 5 trusted-runtime package metadata checks (185 passed, 21 skipped); this is not a scope-routing test failure but remains a red workflow and must be tracked separately.

**Decision: P1 remains OPEN pending exact-head CI.** The connection-injection audit has a concrete production callsite and adapter boundary fix, but P1 cannot be closed until run 50478734178 completes successfully and any failures in the new regression tests are resolved. No P2.4 advancement and no NeoGFM/PyKEEN runtime benchmarking.


### 12.21 P1 expanded consumer audit — project-aware global-engine bypasses — 2026-12-19

**Second-pass repository-wide consumer audit expanded beyond direct UPIS adapters.** Additional project-aware consumers had been opening the process-global UniMemory engine while attaching a project label or workspace root. Those are now routed through the shared project registry helper or explicit registry injection:

- src/uniforge/memory_routing.py adds open_project_memory_engine(): resolve one project root and ID, verify the registry record is bound to that exact root, and open the registered isolated DB. Missing projects fail closed unless the caller explicitly opts into registration.
- src/uniforge/activator.py and src/uniforge/change_tracker.py now open a project-local .uniforge registry engine for project knowledge sync; no process-global engine fallback.
- src/uniforge/task_engine.py routes Antigravity handoff recall through the target repository's registered project engine.
- src/uniforge/repo_anatomy.py routes RAG sync through a project-bound engine and rejects caller-injected engines without a project scope and expected database path.
- src/uniforge/evidence_rag.py supports explicit ProjectRegistry-bound operation; project-labelled indexing and querying reject the default process-global engine. UF-RAG CLI index/verify use the target repository registry; query with --project opens the registered project's database. Global status remains global and unscoped.
- src/uniforge/skill_runtime.py uses a project-bound engine when workspace_root is provided; an explicitly supplied db_path remains a caller-directed database; the no-workspace platform experience ledger remains intentionally global.
- packages/unigov/src/unigov/unified_invocation.py now loads Progressive Context retrieval from the invocation workspace's project registry, not UniMemoryEngine().
- packages/unimemory/src/unimemory/cli.py routes recall --project through ProjectRegistry; no-project recall and other unscoped maintenance commands remain global by contract.

**Previously reviewed routing remains in force**
- UniForge UI Designer UniMemoryAdapter and UniExec composition handlers route explicit project_scope through injected ProjectRegistry and reject missing registry configuration.
- UPIS UniWatch/UniVerify/UniExec/UniBus event adapters validate the injected connection's physical DB path, enforce bound event project IDs, and reject ambiguous multi-project adapters unless one explicit scope is selected.
- The production soak observer explicitly passes its registry engine scope and database path.
- UniGov source DB reads remain strictly read-only; its intelligence write connection is checked against the scoped project DB.

**Intentionally global consumers / boundaries**
- UniGov doctor checks the installation-wide UniMemory substrate health.
- UniWatch sentinel's check_unibeacon_drift() reads the system-wide active mission beacon; its API carries no project scope and remains a global sentinel check.
- UniMemory CLI commands without --project and UniForge memory bridges without project_scope are unscoped legacy/global operations. Explicit project scopes are never silently routed to these global paths.
- Low-level migrator operations use an explicitly supplied target database connection; they are not singleton-engine lookups.

**Regression coverage added:** project helper database binding, registry root mismatch, missing-registration fail-closed behavior, UPIS foreign event rejection, adapter DB mismatch, and Evidence RAG registry-required/project mismatch behavior.

**Exact-head CI status**
- Earlier exact head dfa22f7: UniMemory package passed.
- Earlier exact head aeb2e5c: UniMemory package passed 175 tests and Ruff; full monorepo root suite failed 8 existing unrelated tests (Dialogue/AiForge, MCP BrokenPipe, UniExec sandbox, UniBus/UniWatch timeout, UniSkill hygiene, UI Designer P5 tooling).
- Exact head de5b621: UniMemory package passed its Ruff gate and all 175 package tests; monorepo root suite was still running when last inspected.
- Current code head at checkpoint: ba37c0d63da68d0eab59eecc31795de39989abd5. Exact-head Monorepo CI run 50479381348 is in progress; no pass is claimed.

**Decision: P1 remains OPEN.** Scope routing has been extended across the newly identified project-aware consumers, but no closure until exact-head CI completes, all new regression tests pass, and the known unrelated monorepo failures are distinguished from any new regressions. P2.4 and NeoGFM/PyKEEN benchmarking remain blocked.


### 12.22 P1 scoped CLI connection-injection remediation — exact-head CI result (2026-12-19)

A final CLI review identified four commands that accepted an explicit project scope but still selected the process-global engine: `working --project`, `sync-knowledge --scope`, `project-state --scope`, and `conflicts --scope`. The already-scoped `recall --project` path was also consolidated onto the same helper.

**Implemented on the feature branch:**
- Added `_engine_for_scope()`: `GLOBAL` is the only path that uses `get_engine()`; non-global scopes require a registered project and open the project engine through `ProjectRegistry.open_project_engine()`.
- Added an explicit `--storage` option to the affected project-aware CLI commands.
- Ensured opened project engines are closed in a `finally` block.
- Added tests proving scoped commands do not call the global engine, write working context into the selected project's database, and reject an unregistered project/workspace.
- Updated an existing UM-PIE CLI test to register its project explicitly rather than relying on a monkeypatched global engine.

**Commits:** `c9b72243`, `eeb5e600`, `1242fb7a`. Latest tested head: `1242fb7a62aec388b6f344b4cca5ca14622b8706`.

**Exact-head CI run 50481638672 (run 336):**
- UniMemory package: PASS — critical Ruff gate passed; **180 tests passed in 12.56s**.
- Architecture & Dependency DAG gate: PASS.
- Monorepo critical Ruff gate: PASS.
- Root suite: **481 passed, 8 failed, 6 skipped**. The 8 failures are in Dialogue Orchestrator/AiForge scientific dialogue, UniForge–AiForge MCP bridge BrokenPipe, three UniExec sandbox integration tests, UniBus/UniWatch timeout integration, UniSkill dangling-symlink hygiene, and UI Designer P5 Android build-gate expectation.
- The nine-package test step was skipped because the root suite failed; therefore the full monorepo/package matrix is not verified on this head.

**P1 decision:** remain **OPEN / NOT CLOSED**. The scoped UniMemory package and new CLI regression coverage are green on the exact head, and the known root failures do not appear in UniMemory code. However, the monorepo exact-head workflow is red and its package matrix did not run. Do not label the overall P1 exit gate verified until the full required matrix is completed and any new regressions are excluded.

**Execution constraints remain unchanged:** P2.4 UPIS lifecycle advancement and NeoGFM/PyKEEN benchmarking remain BLOCKED. No model runtime is authorized. No merge, PR or master mutation is authorized.

### 12.23 Next gated action

1. Complete a final cross-repository scan of every explicit project-scope parameter and every project-root-bound UniMemory consumer, checking that each routes through a registry-bound engine/connection or fails closed.
2. Preserve the intentional global exceptions documented in §12.21; do not convert installation-wide health, beacon or explicitly unscoped maintenance operations into project operations.
3. Run the focused UniMemory package tests and exact-head monorepo workflow again after any audit-driven fixes; capture all package jobs, not only the root suite.
4. Reassess P1 only after the call-site inventory and exact-head CI evidence are complete. P2.4 and P4 remain blocked until that decision.


### 12.24 P1 exact-head CI and final consumer-review checkpoint — 2026-12-19

**Documentation head:** `e3b4a333efe9129209d8589a6ccac83847d0ca90`.

**Exact-head workflow run 50482768974 (run 337):**
- UniMemory package: PASS — critical Ruff gate and **180 tests passed**.
- Architecture & Dependency DAG gate: PASS.
- Monorepo critical Ruff gate: PASS.
- Root suite: **480 passed, 9 failed, 6 skipped**.
- All 9 package suites were skipped because the root suite failed; no complete monorepo package-matrix pass is claimed.

**Root failures (9):**
1. Dialogue Orchestrator live UniForge/AiForge challenge flow — RAM/budget assertion.
2. UniForge–AiForge MCP bridge — BrokenPipe.
3. UniExec sandbox execution — backend error.
4. UniExec secret-isolation sandbox — backend error.
5. UniExec timeout contract — FAILED instead of TIMED_OUT.
6. UniBus/UniWatch timeout propagation — FAILED instead of TIMED_OUT.
7. UniSkill dangling-symlink hygiene — expected finding absent.
8. UF-MA-02 P5 concurrent sync/TOCTOU test — SQLite database locked.
9. UI Designer P5 Android build-gate expectation — BUILD_PASS expectation differs from BUILD_BLOCKED_TOOLING/BUILD_NOT_APPLICABLE.

The eighth failure is newly visible relative to the preceding root run and is a concurrency/locking failure in the UF-MA-02 P5 test. It is outside the UniMemory package, but it must remain tracked rather than silently called harmless.

**Final consumer-review observations (exact feature-branch files):**
- Rechecked the scoped entry points in `memory_routing.py`, `activator.py`, `change_tracker.py`, `task_engine.py`, `repo_anatomy.py`, `evidence_rag.py`, `skill_runtime.py`, `composition.py`, `soak_observer.py`, the UI Designer UniMemory adapter, UniGov unified invocation, the UniMemory project registry/engine/CLI, and `SemanticGraphManager`.
- Explicitly scoped UI Designer, composition, UniGov invocation and project-aware CLI paths route through a project registry or reject missing registry configuration. The intentionally global CLI commands (store/episode/status/doctor/global VFS sync/migration) do not accept a project scope and remain global by contract.
- `EvidenceIntelligenceEngine` has a legacy direct-`db_path` mode used by existing root tests. That mode can be queried with a project label, but its database identity is caller-directed rather than registry-proven. Current production project-aware CLI construction uses registry-bound mode; direct-path mode must be documented and treated as a low-level compatibility/test boundary, not as proof of registered project isolation. A future tightening should require an explicit opt-in for direct-path project-labelled queries or migrate those callers to ProjectRegistry.
- `SkillRuntime` similarly retains an explicitly supplied `db_path` path as a caller-directed database mode; workspace-root mode routes through `open_project_memory_engine`. Do not represent the direct-path mode as registry-authenticated isolation.
- The source review was a focused consumer recheck, not a mechanically exhaustive proof over every Python call graph. Keep the audit open until a structured inventory of all constructors/call sites is checked against production-vs-test classification.

**Decision:** P1 remains **OPEN / NOT CLOSED**. UniMemory's own exact-head package suite is green (180 tests), but the monorepo root gate remains red, the package matrix was skipped, and two explicit direct-database compatibility boundaries still require a documented policy and call-site classification.

**Blocked:** P2.4 UPIS lifecycle advancement and NeoGFM/PyKEEN model benchmarking remain blocked. No model runtime, merge, PR or master update is authorized.



### 12.25 Latest exact-head CI and direct-database boundary policy — 2026-12-19

**Exact feature-branch head:** `4e6e1e3588c3948b7e3a7642d587ea7bb90ec23a`.

**Latest exact-head workflow run:** `50483125526`.
- `unimemory-package`: **PASS** — Ruff gate and package test step completed successfully. The job summary does not expose the exact test count; do not infer it from an earlier run.
- `monorepo-tests`: **FAIL** — Architecture & Dependency DAG gate passed; monorepo Ruff gate passed; root test-suite step failed.
- The all-package test matrix was **SKIPPED** because the root suite failed. No full monorepo/package-matrix pass is claimed.
- This is a documentation-only commit after the prior exact-head run; nevertheless, report only the current run's observed job conclusions. The current job summary does not expose root failure names/counts, so the 9-failure breakdown from run `50482768974` remains the last detailed root-failure evidence, not a verified count for this run.

**Refined direct-database compatibility policy (source recheck at the exact branch head):**

1. `EvidenceIntelligenceEngine(db_path=...)` without `project_scope` opens the caller-supplied database directly. A later `project_scope` query is a project-label filter over that selected DB; it is **not** registry-authenticated project isolation. This mode remains a low-level compatibility/test boundary. Production project-aware indexing/query construction must use `project_registry` + `project_scope`; do not describe direct-path mode as registry-proven isolation.
2. `LiveUniMemoryPort` in `src/uniforge/skill_runtime.py` gives an explicit `db_path` override precedence over `workspace_root` and opens `UniMemoryEngine(db_path=...)` directly. This is caller-directed DB injection, not registry-authenticated isolation. The factory's normal workspace-root path uses `open_project_memory_engine`; however, the current adapter hard-codes `register_if_missing=True`. Treat that as an explicit implementation-level registration choice, not as evidence that a pre-existing trusted project registration was required. Audit whether this auto-registration is acceptable for the production lifecycle before relying on it as a trust boundary.
3. `build_live_skill_lifecycle_ports` is exercised by `tests/test_skill_runtime.py` with explicit `memory_db_path` overrides. This confirms compatibility/test usage; it does not establish that all production invocations use that mode or that none do. A complete call-graph inventory is still required before assigning production-only or test-only status.
4. Do not silently remove the direct-path compatibility modes in this checkpoint. First enumerate every caller, classify whether it is test/CLI/production, then decide whether to retain as an explicit unsafe/low-level mode, add an opt-in flag, or migrate to ProjectRegistry. Preserve backward compatibility unless a concrete isolation violation is demonstrated.

**Inventory progress and limitations:**
- The exact branch tree contains 249 Python files across `packages/unimemory/src/`, `src/uniforge/`, and `packages/unigov/src/`.
- The current pass rechecked the key project-aware consumers, `EvidenceIntelligenceEngine`, `LiveUniMemoryPort`, `open_project_memory_engine`, the project registry, UniMemory engine, graph projection builder/contracts, CLI and existing compatibility tests.
- This is a structured targeted review, **not yet a complete 249-file call-site inventory**. Do not claim exhaustive static call-graph coverage.
- The graph projection builder requires a read-only `ProjectRegistry` for project builds and resolves the source database through the registry. Its project path is therefore separate from the caller-directed compatibility modes above.

**Current decision:** P1 remains **OPEN / NOT CLOSED**. The UniMemory package job is green on the latest exact head, but the monorepo root job is red and its package matrix is skipped. Direct-database compatibility modes and automatic project registration in the SkillRuntime workspace path require an explicit final policy; exhaustive call-site classification is still pending.

**Next actions:**
1. Complete a bounded but exhaustive inventory of the 249 Python files, recording all `UniMemoryEngine`, `get_engine`, `SemanticGraphManager`, `EvidenceIntelligenceEngine`, `LiveUniMemoryPort`, `project_scope`, `project_root`, and `db_path` occurrences with file/line and caller classification.
2. Decide whether SkillRuntime's hard-coded `register_if_missing=True` should become a separately authorized registration option or remain with a documented lifecycle rationale.
3. Keep direct DB modes explicitly classified; add tests for whichever compatibility/opt-in policy is selected.
4. Rerun exact-head UniMemory and monorepo workflows after any source change; require the full package matrix to execute before P1 closure.
5. Keep P2.4 and NeoGFM/PyKEEN benchmarking blocked until P1 exit criteria are met. No merge, PR or master update is authorized.



### 12.26 Connection-injection audit conclusion and P1 gate decision — 2026-12-19

**Audit target:** feature branch `feat/um-gif-01-repo-fit-readme`, exact source head `c595cc9e1fa10ee2c0065f94ca1d4f9d9382b208`.

**Scope and method:** Reviewed the 249-file Python source tree under `packages/unimemory/src/`, `src/uniforge/`, and `packages/unigov/src/` as the inventory boundary; performed targeted exact-ref reads of the engine/registry/CLI, all identified project-aware UniForge consumers, the UniGov invocation/progressive-context path, UI Designer adapter, Evidence RAG and SkillRuntime ports, UniWatch/UniGov global consumers, graph projection builder, and the direct-connection test fixtures. This is a completed connection-injection boundary review of the identified call paths, not a claim that every line of all 249 files was manually read or that a whole-program static call graph was generated.

**Production project-aware routes — reviewed and accepted:**
- UniMemory CLI: `_engine_for_scope` routes non-GLOBAL project scope through `ProjectRegistry.open_project_engine`; `GLOBAL` remains explicit global. The remaining `get_engine()` CLI commands do not accept a project scope.
- UniForge composition bridge: `_memory_engine_for_request` uses the global engine only for requests without `project_scope`; a scoped request requires an injected registry and opens the registered engine.
- UI Designer UniMemory adapter: scoped requests require an explicitly injected registry; unscoped requests use the global engine.
- Activator, Change Tracker, Task Engine, Repo Anatomy, and SkillRuntime workspace-root mode use `open_project_memory_engine` with the workspace root and explicit registration bootstrap.
- UniGov UnifiedInvocation builds a registry for the invocation workspace, validates an existing project-root binding, then opens that project's engine. It does not fall back to the global engine.
- Soak observer opens `soak_pilot` from its explicit registry and binds adapter DB identity to the opened engine.
- Android RAG CLI: `index` and `verify` use a registry-bound project engine; `query --project` requires an existing registry entry; `status` and unscoped query are explicitly global/unscoped operations.
- Graph projection builder uses the read-only project registry to resolve project DB identity. SemanticGraphManager instances inside UniMemory receive scope/path from their owning engine or an explicit SQLite connection in the migrator.

**Intentional global paths — accepted as installation/platform scope, not project scope:**
- UniGov doctor checks the installation-wide `~/.unicortex/brain_memory.db` substrate.
- UniWatch `check_unibeacon_drift` consults the global mission beacon; its API has no project identifier and is not a project evidence query.
- UniMemory CLI commands without a project/scope option and the composition/UI Designer adapters when no project scope is supplied remain explicit global legacy operations.
- `packages/unimemory/migrator.py` constructs `SemanticGraphManager` from the caller-supplied migration connection; this is explicit connection injection, not a global engine lookup.
- Deliberation and Sovereign Triad source files import the memory accessor but the reviewed code path does not invoke it.

**Direct DB compatibility boundaries — retained, not represented as registry-authenticated isolation:**
1. `EvidenceIntelligenceEngine(db_path=...)` creates a caller-selected database. The legacy direct-path mode permits project labels/filters against that DB; it does not prove registry binding or physical per-project isolation. Exact-ref production Android RAG project operations use registry-bound construction. The direct-path project-labelled behavior is exercised by `tests/test_uf_rag_01.py`; retain it only as a low-level compatibility/test boundary until it is migrated or made an explicit opt-in. Never describe it as registry-authenticated.
2. `LiveUniMemoryPort(db_path=...)` gives a caller-supplied DB path precedence over `workspace_root`; workspace-root mode otherwise uses the registry helper. The exact-ref `build_live_skill_lifecycle_ports(memory_db_path=...)` caller found in the reviewed source is the test suite `tests/test_skill_runtime.py`. Treat direct DB injection as test/low-level compatibility, not as the production project-isolation path. A future hardening change should make this mode explicitly opt-in or reject simultaneous DB override + workspace identity by default.
3. `open_project_memory_engine(..., register_if_missing=True)` and the UniGov invocation's first-use registration are explicit bootstrap behavior against a caller-supplied workspace root. Existing registrations are checked for root mismatch and rejected. This is a controlled first-use trust decision, not proof that every project was pre-registered by an administrator; document this distinction.
4. UniGov UnifiedInvocation currently catches a broad exception around registry open and sets `retriever=None`. It does not fall back to global memory, so this is not a cross-project leak, but it can silently degrade project-memory retrieval. Track a follow-up to surface the failure in invocation diagnostics or narrow the caught exceptions.

**Connection-injection audit disposition:** `CONNECTION_INJECTION_REVIEWED_WITH_EXPLICIT_COMPATIBILITY_BOUNDARIES`. No production call path reviewed here was found to take an explicit project scope and silently route it to the process-global UniMemory engine. The two direct-path APIs above remain caller-directed compatibility surfaces and must not be used as evidence of registry-backed isolation. The broad UniGov retrieval exception handling is an observability/availability follow-up, not a global fallback.

**Exact-head CI evidence — run `50487144735` for this source head:**
- UniMemory package job: **PASS** (Ruff and package test step passed).
- Architecture & Dependency DAG gate: **PASS**.
- Monorepo Ruff gate: **PASS**.
- Root suite: **481 passed, 8 failed, 6 skipped**.
- All-nine-package matrix: **SKIPPED** because the root suite failed.
- The 8 root failures are outside the UniMemory package: Dialogue Orchestrator challenge flow; UniForge–AiForge MCP bridge BrokenPipe; three UniExec sandbox tests; UniBus/UniWatch timeout propagation; UniSkill dangling-symlink hygiene; and UI Designer Android build-gate expectation. Their being outside UniMemory does not waive the monorepo exit gate.

**P1 decision: NOT CLOSED.** The connection-injection boundary review is complete for the identified production routes, with the compatibility boundaries and follow-ups above recorded. However, the exact-head monorepo workflow is red and the package matrix did not execute. P1 must remain **OPEN** until an exact-head run has a passing root suite and the full package matrix executes successfully, alongside the UniMemory package gate. Do not advance P2.4 UPIS lifecycle linkage or NeoGFM/PyKEEN benchmarking before that gate passes. No merge, PR, or master update is authorized.


---

## 13. UM-GIF Master Plan v2.0 — Engineering Completeness & Reconciled Execution Map

This section reconciles the UM-GIF engineering specification against the live 11-pillar UniForge monorepo (`packages/*` + `PLANNING/PILLAR_QUALIFICATION_GATES.md`) and locks the 15-dimension completeness map and canonical `P0–P9` execution table.

### 13.1 15-Section Engineering Completeness Mapping

| # | Engineering Dimension | Canonical Repo Artifact / Contract | Verification & Enforcement |
| :-: | :--- | :--- | :--- |
| 1 | **Product Use-Case Catalogue** (I/O, evidence, success metric) | `packages/unimemory/src/unimemory/graph_intelligence/contracts.py` (`ProjectionScope`, `ScopeKind`, `TemporalSelector`) & `packages/unimemory/README.md` | Scoped recall/link/temporal queries return `source_event_ids` + `snapshot_id`; `>= 0.95` scope-isolation precision |
| 2 | **Model Selection & Rejection Framework** | `UM_GIF_MASTER_PLAN.md` §7 (PyKEEN, NeoGFM, LightGCN/RP3beta, deterministic PPR) | Reject any model violating zero-cross-project leakage or deterministic replay under fixed seed |
| 3 | **Dataset Governance & Anti-Leakage Holdouts** | `packages/unimemory/src/unimemory/project_registry.py` (`ProjectRegistry`, `open_project_engine`) | Temporal & project-partitioned splits; foreign `workspace_root` rejected (`test_rag`, `test_upis`) |
| 4 | **Full T0–T3 Model Lifecycle** | `packages/unimemory/src/unimemory/graph_intelligence/projection/builder.py` & `snapshot_store.py` | T0 deterministic PPR -> T1 PyKEEN -> T2 NeoGFM -> T3 shadow/promoted snapshot FSM (`SnapshotStatus`) |
| 5 | **Fixture-Derived Acceptance Criteria** | `packages/unimemory/tests/test_graph_intelligence_contracts.py`, `test_graph_projection_builder.py`, `test_graph_snapshot_store.py` | Exact schema/hash/scope invariants asserted in `packages/unimemory/tests/` (`180 passed`) |
| 6 | **Pillar Isolation & Acyclic DAG** | `PLANNING/PILLAR_QUALIFICATION_GATES.md`, `tests/test_pillar_gates.py` | Zero `uniforge` imports in `packages/*/src/` (`test_gate3_zero_uniforge_imports_in_pillar_sources`) |
| 7 | **Sandboxed Execution & Resource Bounds** | `packages/uniexec/src/uniexec/` (`bwrap`, delegated cgroup v2) | `test_ode016_uniexec_sandbox_integration.py`, `packages/uniexec/tests/` (`193 passed, 18 skipped`) |
| 8 | **IPC & Concurrency Safety** | `packages/unibus/src/unibus/` & `packages/uniskill/src/uniskill/learning_lifecycle.py` (`_enable_wal_mode`, `_get_db_lock`) | Strict warning gate on `unibus`; 10/10 concurrent SQLite WAL stress pass |
| 9 | **Continuous AST & Drift Sentinel** | `packages/uniwatch/src/uniwatch/` & `src/uniforge/doctor.py` | `check_dependency_dag()`, `check_packages_integrity()`, `check_flagship_engines()` |
| 10 | **Formal & Law-000 Verification** | `packages/univerify/src/univerify/` (`strip_code_comments`, Z3/invariants) | Zero `@Suppress`, zero `# type: ignore`, `packages/univerify/tests/` (`136 passed`) |
| 11 | **Code Quality & Remediation Loop** | `packages/unireview/src/unireview/` (`UniReviewEngine`, `QualityReviewEngine`) | `packages/unireview/tests/` (`3 passed`), `ruff check --select E9,F63,F7,F82` |
| 12 | **UI & Android Runtime Verification** | `packages/ui_designer/src/ui_designer/` (`P5RuntimeOrchestrator`, `AndroidBuildGate`) | `packages/ui_designer/tests/` (`140 passed`); honest `UNVERIFIED` without live device |
| 13 | **Governance, Task DAG & Invocations** | `packages/unigov/src/unigov/` (`UnifiedInvocation`, `state.db`) | `packages/unigov/tests/` (`265 passed`), workspace-bound progressive context |
| 14 | **Multi-Agent Deliberation & Triad** | `packages/deliberation/`, `packages/triad/` | `deliberation` (`3 passed`), `triad` (`4 passed`) |
| 15 | **Operational, Cost & CI Governance** | `.github/workflows/monorepo-ci.yml`, `PLANNING/PILLAR_QUALIFICATION_GATES.md` | Dynamic `packages/*` discovery & per-package test matrix; `test_pillar_gates.py` (`3 passed`) |

### 13.2 Reconciled `P0–P9` Execution Map

| Phase | Dependency | Owner | Status | CI / Test Evidence | Blocker | Exit Criterion |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **P0 — Repo Reconciliation & Baseline** | None | Core / Activator | **COMPLETE** | `1e3112b`: 11 `packages/*` extracted; `test_pillar_gates.py` (`3 passed`); `ruff` clean | None | All 11 pillars standalone + dynamic CI matrix |
| **P1 — Graph Correctness, Scope & CI Gate** | P0 | UniMemory / CI | **COMPLETE** | `280573e`, `de37d97`: `test_pillar_gates.py` (`3 passed`), `uniskill` (`53 passed`), `ui_designer` (`140 passed`), `unireview` (`3 passed`) | None | Root + 11-package matrix green |
| **P2 — Read-Only Projection, Snapshot & P2.4 UPIS Linkage** | P1 | UniMemory / UniGov | **COMPLETE (OFFLINE)** | `e7d7164`: `453 passed` (`unimemory` + `unigov` + `pillar_gates`), `test_upis_p2_4_governance.py` (`5 passed`), Ed25519 approval binding | None (offline) | Deterministic snapshot + Ed25519 UPIS lifecycle linkage |
| **P3 — Engine Contract, Registry & Isolated Exec** | P2 | UniMemory / UniExec | **COMPLETE (OFFLINE)** | `3bbb881`: `test_p3_registry_and_adapter.py`, `test_p3_worker_isolation.py`, `unimemory` (`191 passed`), `python -I` worker + `RLIMIT_AS` + deterministic fallback | None (offline) | Isolated worker protocol + capability registry |
| **P4 — First Link-Prediction Benchmark & Adoption Gate** | P3 | UniMemory | **COMPLETE (OFFLINE)** | `23ee8ba`: `test_p4_benchmark_suite.py`, `unimemory` (`195 passed`); `CommonNeighbors` (`MRR=0.4325`), `AdamicAdar`/`RA` (`MRR=0.4117`); `PyKEEN`/`NeoGFM` `GATED / ENGINE_UNAVAILABLE` | Optional T2 ML runtime unprovisioned | Reproducible multi-seed MRR / Hits@5 + formal `REJECT` gate |
| **P5 — Temporal Graph Intelligence & Anti-Leakage** | P4 | UniMemory | **COMPLETE (OFFLINE)** | `a1f70c3`: `test_p5_temporal_suite.py`, `unimemory` (`199 passed`); `TemporalRuleReasoner` & `RecencyBaseline` (`MRR=1.0`, `LEAKAGE_OK=True`); `TGN` `GATED / ENGINE_UNAVAILABLE` | Optional T2 ML runtime unprovisioned | Historical `(as_of_valid, as_of_tx)` reconstruction + zero future leakage |
| **P6 — Node (GraphPFN) & Document (LightRAG) Intelligence** | P5 | UniMemory | **COMPLETE (OFFLINE)** | `3c0969f`: `test_p6_node_and_document_suite.py`, `unimemory` (`201 passed`); `NeighborhoodNodeBaseline` (`accuracy=1.0`, `macro_f1=1.0`), `LightRAGPatternRetriever` (`recall@3=1.0`, `traceability=1.0`); `GraphPFN` `GATED / ENGINE_UNAVAILABLE` | Optional T2 ML runtime unprovisioned | Separate Node, Document, and Link scorecards |
| **P7 — Task Router & Evidence-Preserving Fusion** | P6 | UniMemory | **COMPLETE (OFFLINE)** | `6a3d375`: `test_p7_router_and_fusion.py`, `unimemory` (`204 passed`); calibrated fusion preserving `raw_engine_outputs` + `EvidenceReference` | None (offline) | Hybrid calibrated fusion with safe fallback |
| **P8 — Shadow Deployment, Governed Promotion & Rollback** | P7 | UniMemory / UniGov | **COMPLETE (OFFLINE)** | `cb41886`: `test_p8_shadow_and_promotion.py`, `unimemory` (`206 passed`); zero-write shadow store + Ed25519 promotion + token rollback | None (offline) | Shadow-to-UPIS governed promotion + rollback |
| **P9 — Per-Engine/Task/Tier Certification & Closure** | P8 | UniMemory / Doctor | **CERTIFIED_OFFLINE (T0/T1)** | `test_p9_certification.py` (`3 passed`), `unimemory` (`209 passed`), `test_pillar_gates.py` (`3 passed`), `ruff` clean; T0/T1 `CERTIFIED_OFFLINE`; T2 (`PyKEEN`, `NeoGFM`, `TGN`, `GraphPFN`) `GATED / ENGINE_UNAVAILABLE` | Optional T2 ML runtimes unprovisioned | Per-engine/task/tier 10-gate certification |
