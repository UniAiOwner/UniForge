# UM-GIF Benchmark Lab — Execution Plan

**Plan ID:** UM-GIF-BL-01  
**Version:** 1.0.0  
**Status:** BL-M0 contracts, BL-M1 metric library and BL-M2 synthetic-only deterministic runner, snapshot validation and atomic result store implemented. Package CI passed 147 tests on commit `98fc51c`. Dataset ingestion and aggregate evaluation remain gated.  
**Parent:** `packages/unimemory` / UM-GIF-01  
**Working branch:** `feat/um-gif-01-repo-fit-readme`

---

## 1. Purpose

The plan also preserves the deterministic evaluation direction recorded on master in commit [d3a4336](https://github.com/UniAiOwner/UniForge-2.0/commit/d3a4336265fc184ebf5fbe41afea2f283e63acbe): no specialist model is promoted without a task-specific held-out advantage over deterministic baselines and without satisfying latency, memory, privacy and governance gates.

Establish a reproducible evaluation harness that measures whether graph-aware retrieval and specialist graph methods improve UniMemory over its existing deterministic foundations.

The Benchmark Lab is an evaluation system, not a production retrieval path. It must not write to authoritative memory, change consent, or promote predicted facts.

## 2. Evaluation principles

### Non-goals
- No NeoGFM, PyKEEN, TGN, GraphPFN or PyG dependency in core UniMemory.
- No graph model on the interactive retrieval path.
- No model-generated authoritative writes or UPIS approvals.
- No production quality claims from synthetic-only benchmarks.
- No benchmark result bypasses evidence, consent or governance checks.


1. **Task-specific comparison:** never rank unrelated tasks using one blended score.
2. **Deterministic baselines first:** FTS5/BM25 and existing PPR remain mandatory comparators.
3. **Frozen evidence:** every run binds to a source commit, snapshot digest, dataset digest and manifest.
4. **Leakage resistance:** split by entity, source family, project and time where the task requires it.
5. **Isolation:** project-scoped datasets stay project-scoped; raw cross-project unions are prohibited.
6. **Reproducibility:** record seed, runtime, dependencies, hardware and exact commands.
7. **No authority inflation:** model score is not confidence, truth, source authority or approval.
8. **Resource accounting:** report latency, memory and artifact size alongside quality.
9. **Honest reporting:** report failed runs, empty slices, confidence intervals and missing metrics.

## 3. Benchmark tracks

| Track | Task | Baselines / candidates | Primary metrics |
|---|---|---|---|
| BL-01 | Lexical memory retrieval | SQLite FTS5 / BM25 | Recall@K, MRR, nDCG@K |
| BL-02 | Associative graph retrieval | Existing PPR; typed/directed PPR | Recall@K, MRR, nDCG@K |
| BL-03 | Link prediction | Common Neighbours, Adamic-Adar, Resource Allocation; later PyKEEN/NeoGFM | MRR, Hits@K, Precision@K, AUPRC |
| BL-04 | Dependency and impact discovery | Existing UM-PIE impact traversal; graph heuristics | Recall@K, Precision@K, nDCG@K |
| BL-05 | Bitemporal retrieval | Current-only and valid-time/transaction-time retrieval | Recall@K, temporal accuracy, leakage rate |
| BL-06 | Multilingual retrieval | FTS/BM25 and graph retrieval across English, Hindi, Devanagari and Hinglish | Recall@K, MRR, nDCG@K by language slice |

Optional specialist engines are not part of the initial harness dependency set. They may be added only as isolated adapters after deterministic baselines and dataset governance are complete.

## 4. Dataset and split contracts

Every dataset release must include:
- Dataset ID and semantic version.
- Source snapshot ID and projection schema version.
- Dataset content digest.
- Task definition and label-generation rule.
- Query/candidate/ground-truth schema.
- Inclusion/exclusion criteria.
- Project scope and data classification.
- Consent and retention reference where applicable.
- Split manifest with train/validation/test membership.
- Duplicate-family and near-duplicate grouping.
- Temporal cutoff and embargo policy where applicable.
- Negative-sampling method and hard-negative provenance.
- Known limitations and annotation confidence.

### Required holdout dimensions

- **Entity holdout:** prevent near-identical entities from crossing splits.
- **Source-family holdout:** prevent duplicated or derived documents from leaking.
- **Project holdout:** no project leakage into another project's evaluation.
- **Temporal holdout:** train on earlier state and evaluate on later state.
- **Language slice:** preserve separate English, Hindi/Devanagari and mixed-script reporting.
- **Adversarial slice:** ambiguous aliases, conflicting facts, stale facts, revoked consent and incomplete evidence.

No benchmark dataset may contain secrets, credentials, raw private paths or unauthorized project content.

## 5. Manifest and result records

### Run manifest

Required fields:
- `benchmark_id`, `benchmark_version`, `task_id`
- `source_commit`, `snapshot_id`, `snapshot_digest`
- `dataset_id`, `dataset_version`, `dataset_digest`
- `split_manifest_digest`
- `engine_id`, `engine_version`, `engine_config_digest`
- `baseline_id` where applicable
- `seed`, `repetition`, `created_at`
- `python_version`, `platform`, `dependency_lock_digest`
- `hardware_profile`, `resource_limits`
- `metric_definitions_version`
- `scope_kind`, opaque project/aggregate scope reference
- `privacy_policy_version`

### Result record

Required fields:
- Run manifest reference and status.
- Per-query ranked candidate IDs and raw scores.
- Ground-truth match labels.
- Per-query and aggregate metric values.
- Slice-level metrics and sample counts.
- Confidence interval method and bounds where applicable.
- p50/p95/p99 latency.
- Peak RSS / memory and model or artifact footprint.
- Failure, timeout and skipped-query counts.
- Leakage/privacy invariant results.
- Warnings, limitations and reproducibility metadata.

Raw source text should not be copied into result artifacts unless a dataset's approved policy explicitly permits it.

## 6. Metric definitions

### Operational and safety scorecard additions
- Peak RSS and serialized snapshot size.
- Index/build time and incremental update cost.
- Candidate count, graph expansion count, timeout and truncation rate.
- Unauthorized cross-project exposure count: must be zero.
- Revoked-consent leakage count: must be zero.
- Invalid temporal fact inclusion count: must be zero.
- Evidence-less prediction promotion count: must be zero.
- Nondeterministic output rate for deterministic baselines: must be zero.


- **Recall@K:** fraction of relevant targets present in the top K.
- **Precision@K:** fraction of top K candidates that are relevant.
- **MRR:** mean reciprocal rank of the first relevant target.
- **nDCG@K:** ranking quality with graded relevance and logarithmic discount.
- **Hits@K:** fraction of queries with at least one relevant target in top K.
- **AUPRC:** area under precision-recall curve for binary candidate classification.
- **Temporal accuracy:** correctness of the retrieved fact's validity at the requested valid-time and transaction-time.
- **Leakage rate:** proportion of test examples whose answer or derivation is exposed through an invalid split path; target is zero.
- **Latency:** p50/p95/p99 wall-clock duration with cold and warm runs reported separately.
- **Resource footprint:** peak RSS, CPU time, disk size and optional model size.

Metric implementations must be unit-tested against hand-computed fixtures. Empty denominators and missing relevance labels must have explicit semantics, not silently become zero.

## 7. Execution architecture

```text
Frozen GraphSnapshot + Dataset Release
                |
                v
       Manifest Validator
                |
                v
       Task-Specific Runner
          /           \
         v             v
 Deterministic       Optional isolated
 Baseline Adapters   model worker (later)
         \             /
          v           v
        Candidate Normalizer
                |
                v
        Metric + Resource Evaluator
                |
                v
     Privacy / Scope / Leakage Checks
                |
                v
       Immutable Result Artifact
```

The runner is read-only. It receives immutable snapshot and dataset references and writes only benchmark artifacts in a dedicated output directory.

## 8. Implementation milestones

### BL-M0 — Contracts and fixtures
- Pydantic or dataclass schemas for manifest, dataset, split and result.
- Versioned metric definitions.
- Tiny synthetic graph and retrieval fixtures.
- Deterministic serialization and digest calculation.
- Unit tests for malformed manifests, digest mismatch and invalid scope.

**Exit:** schemas validate; deterministic fixture produces stable digests.

### BL-M1 — Metric library
- Recall@K, Precision@K, MRR, nDCG@K, Hits@K, AUPRC.
- Temporal accuracy and leakage checks.
- Confidence interval helper.
- Hand-calculated test fixtures.

**Exit:** every metric matches expected fixture values and handles empty inputs explicitly.

### BL-M2 — Deterministic runner
- [x] Dataset/split manifest validation and digest binding.
- [x] Task adapter protocol with snapshot ID, explicit scope, top-K and seed.
- [x] Synthetic-only, single-PROJECT scope restriction; aggregate/global scope denied.
- [x] Repetition/seed binding through run manifest.
- [x] Deterministic candidate ordering and macro metric calculation.
- [x] Per-query failure isolation and safe warning redaction.
- [x] Latency p50/p95/p99 recording.
- [x] Read-only snapshot loader integration with digest, scope and COMPLETE-status validation.
- [x] Atomic result artifact writer and reload/digest validation.
- [x] Symlink rejection for snapshot and result artifacts.
- [x] Adversarial split, sample-count, duplicate-output, missing-snapshot and digest-mismatch tests.
- [ ] Hard timeout, worker isolation and memory limits.

**Current evidence:** 147 UniMemory tests passed and package critical Ruff passed on commit `98fc51c` (run `50372886810`). Repeated synthetic runs reproduce identical rankings and quality metrics; latency values are measurements and are not expected to be identical.

**Exit:** repeated run over frozen inputs yields identical rankings and quality metrics; result artifacts are atomically published and validated; source access remains read-only; worker timeout/isolation requirements are met before optional/untrusted engines are allowed.

### BL-M3 — Baseline adapters
- FTS5/BM25 retrieval adapter.
- Existing PPR adapter.
- Typed/directed graph retrieval adapter only where semantic parity is proven.
- Common Neighbours, Adamic-Adar and Resource Allocation for link prediction.

**Exit:** baseline scorecards and resource profiles generated on approved fixtures.

### BL-M4 — Evaluation datasets
- Curated retrieval and impact datasets.
- Temporal and multilingual slices.
- Duplicate-family and entity holdouts.
- Project isolation and consent validation.
- Dataset cards and annotation review.

**Exit:** dataset digests frozen; no known split leakage; scope/privacy tests pass.

### BL-M5 — Reporting and regression gates
- Machine-readable JSON results.
- Markdown summary and slice tables.
- Baseline regression thresholds.
- Reproducibility comparison tool.
- CI smoke benchmark on tiny fixtures; larger runs scheduled/manual.

**Exit:** CI validates harness contracts and smoke fixtures without pulling optional ML frameworks.

### BL-M6 — Specialist model experiments (future)
- PyKEEN for typed KG link prediction.
- NeoGFM only after compatibility, resource and licensing review.
- TLogic/TGN for temporal tasks.
- GraphPFN for node tasks.
- Each adapter isolated and independently versioned.

**Exit:** candidate must beat task-appropriate baseline with repeated runs, confidence intervals, resource budget compliance and no privacy/scope regression.

## 9. Adoption gates

### Explicit decision vocabulary
Every experiment concludes with one evidence-backed decision:
- **Adopt:** candidate is materially better and operationally suitable.
- **Restrict:** useful only for a bounded task, data class or deployment tier.
- **Rework:** promising but fails one or more correctable gates.
- **Reject:** no meaningful advantage or unacceptable risk/cost.


A model or algorithm may be recommended for production only when:
1. The task and target deployment tier are explicitly declared.
2. Baseline and candidate use identical frozen data and candidate sets.
3. Quality improvement is repeatable and statistically meaningful.
4. P95 latency, peak RAM, disk and operational complexity fit the tier. Interactive retrieval target is below 100 ms p95 on the declared reference environment; slower work must be explicitly asynchronous.
5. Calibration is evaluated if confidence is exposed.
6. Evidence traceability and scope isolation pass.
7. Core UniMemory still works without the optional engine.
8. The exact source commit and environment are reproducible.

No universal percentage-improvement threshold is assumed before baseline variance and business impact are measured. Thresholds must be set per task before looking at final test results.

## 10. Security and privacy gates

- Never concatenate raw project graph snapshots.
- Never use a project dataset outside its authorized scope.
- Aggregate datasets require active consent, threshold protection and trusted approval.
- Benchmark workers have read-only source access.
- Results contain opaque IDs and minimum necessary evidence.
- No model output is written to authoritative memory.
- Revoked consent invalidates dependent dataset/run eligibility according to policy.
- Dataset and result retention is bounded and auditable.

## 11. Current execution gate

Benchmark implementation is blocked until:
- P2.4 approval is integrated with a trusted UPIS principal/signature boundary, or aggregate evaluation is strictly restricted to synthetic/single-project fixtures.
- The UniMemory package suite and critical Ruff gate pass on the exact branch head.
- Dataset privacy and split contracts are reviewed.

Until those gates pass, this file is a plan only. It contains no benchmark results and makes no performance claims.


---

## 12. Implementation progress — 2026-12-19

### BL-M0 — Contracts (implementation present; CI pending)
Implemented under `src/unimemory/graph_intelligence/benchmarks/`:
- Immutable dataset, split, run, query-result and result-record contracts.
- Frozen model configuration with unknown-field rejection.
- Snapshot, dataset and split digest binding.
- Source commit and environment digest fields.
- Split membership overlap rejection and explicit holdout dimensions.
- Query result score alignment, finite-score checks and graded relevance validation.
- Result accounting, metric finiteness and monotonic latency percentile validation.
- Canonical SHA-256 digest helper.

### BL-M1 — Metric library (implementation present; CI pending)
Implemented deterministic, dependency-free functions:
- Recall@K
- Precision@K (unreturned rank slots count as misses)
- Reciprocal Rank
- Hits@K
- Graded nDCG@K
- AUPRC using grouped equal-score thresholds to avoid arbitrary tie ordering

Hand-calculated fixtures and invalid-input tests have been added. Undefined cases (empty relevant sets, no positive labels, duplicate candidate IDs, non-finite scores and invalid K) raise explicit errors rather than silently returning misleading values.

### Scope restriction during P2.4 security work
Current tests use synthetic data under a single declared PROJECT scope. No real cross-project dataset, aggregate dataset, or production benchmark execution is enabled. This limited BL-M0/BL-M1 implementation does not depend on aggregate approval authorization and does not weaken the P2.4 security gate.

### Next
- Verify current package CI on the exact branch head.
- Implement BL-M2 deterministic read-only runner and atomic result artifact store.
- Add metric aggregation and confidence interval policy only after the baseline dataset protocol is frozen.


### 13. Current BL-M2 implementation notes

The initial runner is deliberately a synchronous in-process baseline harness, not a sandbox. Its adapter protocol receives only the opaque snapshot ID and typed scope; it does not receive a SQLite connection or source DB path. It currently enforces `synthetic_only=True` and `ScopeKind.PROJECT`, so it cannot execute global or approved-aggregate datasets.

Before broadening the runner beyond synthetic fixtures, complete snapshot-store integration, atomic result artifacts, query-level adversarial tests, hard timeouts and isolated worker execution. A model adapter must not be loaded into the core UniMemory process merely because it implements the protocol.


### 14. BL-M2 verified artifact lifecycle

The runner now requires a `GraphSnapshotStore` and validates the loaded snapshot ID, content digest, scope and COMPLETE status before invoking an adapter. Missing or altered snapshots fail closed.

`BenchmarkArtifactStore` writes result envelopes to a separate directory using a same-directory temporary file, file fsync, atomic rename and directory fsync. Artifact identity is the SHA-256 digest of the validated result record. Reload validates the envelope schema, artifact ID, Pydantic contract and content digest. Symlinked result artifacts are rejected.

The runner remains a synchronous, in-process harness for synthetic single-project fixtures. Do not load untrusted model code or permit production datasets until process isolation, hard timeouts, resource limits and dataset consent/retention controls are implemented.


## 15. Reconciliation with the master-branch design baseline

The feature-branch execution plan incorporates the design baseline added on master by commit `d3a4336265fc184ebf5fbe41afea2f283e63acbe`. Its additional acceptance details are retained here:
- 100 ms p95 target for interactive retrieval on a declared reference environment; slower tasks are asynchronous.
- Explicit Adopt / Restrict / Rework / Reject experiment outcomes.
- Zero unauthorized cross-project exposure, revoked-consent leakage, invalid temporal inclusion and evidence-less prediction promotion.
- Peak RSS, serialized snapshot size, build/update cost, candidate/expansion counts and timeout/truncation reporting.
- Freeze dataset and split manifests, run deterministic baselines first, repeat runs, perform slice/error analysis, run adversarial governance checks, then publish a machine-readable bundle.
- P3 sequence remains: baseline FTS5/BM25 and PPR; graph heuristics; typed/directed/temporal PPR; multilingual tokenizer/FTS variants; held-out evaluation and ADR input.

This document supersedes the original 159-line design baseline for execution status while preserving its acceptance constraints.
