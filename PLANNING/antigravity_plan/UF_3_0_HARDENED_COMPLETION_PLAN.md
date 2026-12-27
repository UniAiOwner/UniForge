# UniForge 3.0 — Hardened Completion Plan (Zero-Inflation, Council-Fixed)

**Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0` (`main @ 779af8f`)  
**Scope Policy:** Strictly separates **Local-First Single-Host Engineering (Stages H1–H4)** from **Deferred Distributed Control Plane (Stage H5 — Infra-Gated)**. Every claim requires reproducible CLI/statistical evidence on this host.

---

## Stage H1 — Governance, Purity & SQLite Consistency Fixes (Fix Before Expanding)

### H1.1 Decompose `packages/unibus/src/unibus/contracts.py` (Zero Shared-Kernel God-Module)
Remove all 4 non-bus concerns from `unibus/contracts.py` (retaining only IPC/event/lease bus contracts):
1. Move `ContextCategory`, `LoadingStage`, `EpistemicKind`, `ContextProvenance`, `ContextCandidate` -> `packages/unimemory/src/unimemory/context_contracts.py` (`unigov`/`uniskill` import from `unimemory.context_contracts`; `unimemory` stays 0-import from `unigov`/`uniskill`).
2. Move `resolve_gov_dir()` -> `packages/unigov/src/unigov/workspace.py` as a pure path resolver (**delete** `_GOV_DIR_HOOK` and all import-time SQLite/`registry.json` side-effects).
3. Move `redact_secrets()` + `_CANONICAL_SECRET_PATTERNS` -> `packages/univerify/src/univerify/redaction.py`.
4. Delete `_GOV_VERIFIER` global mutable singleton; inject `GovernanceVerifier` `Protocol` cleanly.
5. **Domain-Owned New DTOs:**
   - `SbomReport` -> `packages/univerify/src/univerify/sbom_models.py`
   - `MutationSummary` -> `packages/univerify/src/univerify/mutation_models.py`
   - `TenantContext` -> `packages/unigov/src/unigov/tenancy.py`

### H1.2 Fix SQLite WAL Read-Only Safety, Split-State & Global Mutables (`unigov/db.py`, `auditor.py`, `cli.py`, `path_confinement.py`)
1. **`packages/unigov/src/unigov/db.py`:**
   - **Delete** `except sqlite3.OperationalError` `?immutable=1` fallback (`db.py:255-267`); fail closed with `GovernanceDatabaseError` on `OperationalError`.
   - Add `get_db_readonly(project_root=None, *, tenant: Optional[TenantContext] = None, require_init: bool = True)` opening `file:<abs_db>?mode=ro` (**NO `immutable=1`**) with `PRAGMA query_only = ON;` and `PRAGMA busy_timeout = 5000;` so `-wal`/`-shm` frames are read consistently.
   - Eliminate POSIX/non-POSIX split-state: when `is_non_posix_mount(target_root)` is `True`, `get_db()` and `get_db_readonly()` ALWAYS resolve `resolve_posix_state_dir(target_root, tenant=tenant) / "state.db"` AND `"turn_ledger.db"` (performing a one-time WAL-safe migration using `sqlite3.backup()` + `os.replace()` under `flock` instead of `shutil.copy2`; hash includes `tenant_id` + `workspace_id`).
   - When `tenant` is provided on POSIX mounts, `resolve_gov_dir(project_root, tenant=tenant)` deterministically routes to `.unigov/tenants/<tenant.tenant_id>/<tenant.workspace_id>/` (strict per-tenant `state.db` isolation for `project_vision CHECK (id = 1)`).
   - Use `db_file.resolve().as_uri() + "?mode=ro"` for read-only URI construction (never raw string formatting on paths with `?`/`#`/`%`), and fail closed if `-shm` cannot be created on read-only mounts.
   - Remove global mutable `AG_DIR`/`DB_PATH` usage from `auditor.py` (use `get_db_readonly()` + `src_conn.backup(dst_conn)`) and `unigov/cli.py` (accept explicit `db_path: Path | None = None`).
   - Skip `~/.unigov/registry.json` writes when `gov_dir` is scoped under `.unigov/tenants/` or `UNIGOV_DISABLE_GLOBAL_REGISTRY=1`.
2. **`packages/unigov/src/unigov/path_confinement.py`:**
   - Update `PROTECTED_PATH_SEGMENTS = frozenset({".git", ".unigov", ".antigravity"})`.
   - Fix `O_TRUNC` + `fstat` TOCTOU: open descriptor WITHOUT `O_TRUNC`, call `os.fstat(fd)` verifying `S_ISREG` and `st_nlink == 1`, and only then `os.ftruncate(fd, 0)` (or `O_CREAT|O_EXCL` + `os.replace`).

### H1.3 Harden `tests/test_pillar_gates.py`
Replace vanity metrics with 3 real architectural fitness gates:
1. **True Tarjan SCC DAG Gate** across `packages/*/src/**/*.py` (flagging static AST imports + `importlib.import_module` / `__import__` + banning dynamic wrapper helpers like `_resolve_pillar_symbol` in `unigov/governance_approvals.py:479`), asserting `all(len(scc) == 1 for scc in sccs)`.
2. **Layer-0 Purity Gate:** Assert `unibus` contracts contain zero `sqlite3`/`os`/`Path` I/O and zero module-level mutable hook globals (`_GOV_DIR_HOOK`, `_GOV_VERIFIER`).
3. **Zero Import-Time Side-Effects Gate:** Assert no module top-level call invokes `sqlite3.connect`, `os.chmod`, `Path.write_text`, or `register_*_hook`.

**Gate:** `pytest -q packages/unigov/tests/ packages/unibus/tests/ tests/test_pillar_gates.py tests/test_p7_friction_regressions.py`

---

## Stage H2 — Weighted, Hub-Pruned & Ablated `ProjectDigitalTwin` + Digest Fix

### H2.1 Fix `snapshot_digest()` & Scanner Performance (`models.py`, `scanner.py`)
1. **`packages/unimemory/src/unimemory/digital_twin/models.py`:**
   - Keep `deleted_files`, `last_delta`, and `deleted=True` entities on the model for delta reporting (`test_digital_twin.py:130`).
   - Inside `snapshot_digest()`: exclude `deleted_files` AND filter out `deleted=True` entities + edges touching deleted entities; compute `in_degree`/`out_degree`/weights strictly AFTER filtering `deleted=True`; deduplicate & sort relations by `(source_id, target_id, relation_type, freshness, f"{weight:.6f}")`; normalize `path`/`derived_from` POSIX paths.
2. **`packages/unimemory/src/unimemory/digital_twin/scanner.py`:**
   - Add `.unigov`, `.gradle`, `.kotlin` to `DEFAULT_IGNORE_DIRS`.
   - Switch `_iter_files()` from `rglob("*")` to `os.walk(self.root_path, topdown=True, followlinks=False)` pruning `self.ignore_dirs` in-place.
   - Cache derived entities/edges by `(rel_posix, file_sha256)` so incremental scans preserve unchanged subgraphs deterministically.
   - Gate volatile `.git`/`.unigov/*.db` extractors behind `include_runtime_state: bool = False` (excluded from `snapshot_digest()`), reading via an injected `RuntimeStateProvider` `Protocol` (or direct read-only SQLite URI `mode=ro` + `query_only=ON`) so `unimemory` has **zero** imports from `unigov` (preventing any `unigov <-> unimemory` cycle!).

### H2.2 Weighted Graph, Hub-Node Pruning & Downstream Wiring (`extractors.py`, `projection_adapter.py`, `ablation_benchmark.py`)
1. Add `TwinEntity.{salience, in_degree, out_degree}` and `TwinRelation.weight`.
2. Compute effective edge weight $w_{\text{eff}}(u \xrightarrow{r} v) = w_{\text{base}}(r) \cdot \phi(f(u,v)) \cdot \frac{1}{\sqrt{\max(1, \deg_{\text{in}}(v))}}$ where:
   - $w_{\text{base}}$: `IMPLEMENTS=1.0`, `VERIFIES=0.95`, `DEPENDS_ON=0.85`, `MODIFIES=0.80`, `JUSTIFIES=0.75`, `SUPPORTS=0.40`.
   - $\phi(f)$: `CURRENT_RECONCILED=1.0`, `CURRENT_PARTIAL=0.75`, `STALE=0.35`, `INCOMPLETE=0.25`, `UNKNOWN=0.0`.
3. **Scale-Invariant Hub Pruning (In-Degree & Out-Degree):** Set `hub_threshold = max(64, int(0.05 * max(1, len(active_entities))))`. Flag ANY node with `in_degree > hub_threshold` OR `out_degree > hub_threshold` (e.g., barrel `__init__.py` or `Project`/`Environment` hubs) as `is_hub=True` (excluded from 2-hop PPR expansion) and prune edges with $w_{\text{eff}} < 0.05$ in `TwinToGraphProjectionAdapter.to_projection()`.
4. Wire `UnifiedRetriever.retrieve_structural_context()` (`packages/unimemory/src/unimemory/retriever.py` + `graph_intelligence/router.py`) using Reciprocal Rank Fusion (`RRF`, $k=60$) between lexical BM25 and structural PPR scores.
5. **Mandatory 4-Arm Ablation (`ablation_benchmark.py`):** Compare `bm25_ripgrep` vs `twin_3_unweighted` vs `twin_20_unweighted` vs `twin_20_weighted_pruned` (and `bm25 + twin_20_weighted_pruned` RRF fused) on held-out queries + **negative-control distractor queries** (`nDCG@10`, `MRR`, `Distractor_FPR@10`). Promote 20-entity extraction only if `twin_20_weighted_pruned` beats `twin_20_unweighted`, keeps `Distractor_FPR@10 <= bm25_ripgrep + 0.02`, and beats `bm25_ripgrep` on structural `nDCG@10` with paired bootstrap 95% CI `> 0`.

**Gate:** `pytest -q packages/unimemory/tests/test_digital_twin.py tests/test_twin_cli.py tests/test_uf3_property_and_sbom.py && python -m unimemory.digital_twin.ablation_benchmark --profile ci`

---

## Stage H3 — Statistically Rigorous `UF-BM-01..10` & `EvolutionOrchestrator`

1. **`src/uniforge/uf_bm_runner.py` + `benchmarks/`:**
   - Replace caller-injected hardcoded floats in BOTH `EvolutionOrchestrator.propose_and_evaluate()` and `SandboxEvolutionEngine.evaluate_candidate()` with `UFBMSuiteRunner.run_paired_trials(baseline_root, candidate_root, n_trials=10)` where trials span **$N \ge 10$ distinct held-out tasks/queries/seeds** (never 10 identical deterministic repeats!) with strict **dev/tuning vs held-out eval split separation** (preventing overfitting on `UniForge 3.0` core) across two tiers:
     - `--profile ci` (`< 2s`, offline): frozen synthetic suite + held-out disjoint query split (`allow_pinned_real_repo=True` in `graph_intelligence/benchmarks/runner.py`).
     - `--profile full`: real allowlisted held-out slices (`products/unidesign/{specs,sdk,tools}` + disjoint `UniForge 3.0` modules).
   - Upgrade `p4_comparison.py` default `seeds` from `3` to `N >= 10` with `std`, `iqr`, `ci95_low/high`.
2. **Paired Bootstrap CI, Fixed Noise Floor $\epsilon$ & Pareto Tradeoff (`src/uniforge/evolution_orchestrator.py`):**
   - Require `n_trials >= 10` distinct task/seed pairs (`n_trials < 10` blocks `PROMOTE`).
   - Compute paired bootstrap (`B = 2000`, fixed seed) 95% CI on $\Delta_i$ + paired Wilcoxon $p$-value (with Holm-Bonferroni correction across the 4 metrics).
   - Apply **fixed** noise-floor jitter tolerance (high `SE` must **block** promotion if `CI95_high > delta_max`, NEVER widen $\epsilon$): $\epsilon_{\text{lat}} = \max(2.0\text{ ms}, 0.05 \cdot \text{median}(\text{base\_lat}))$, $\epsilon_{\text{tok}} = \max(5, 0.01 \cdot \text{median}(\text{base\_tok}))$, $\epsilon_{\text{recall}} = 0.005$.
   - Replace blind scalar monotonicity with safety-floored Pareto / bounded utility gating; tag any non-runner metrics `SYNTHETIC_UNVERIFIED` (blocked by `EvidenceAssuranceGate`).

**Gate:** `pytest -q tests/test_uf3_evolution_e2e.py packages/unimemory/tests/test_p4_benchmark_suite.py`

---

## Stage H4 — Local Polyglot AST, CycloneDX SBOM & Fork-Isolated Mutation Runner

1. **Polyglot Parsers (`uniwatch/parsers.py`, `univerify/analysis/parsers.py`, `unireview/ast_auditors.py`):**
   - Extend delimiter/string-state checks for `.ts/.tsx/.js/.mjs/.cjs/.go/.cpp/.cc/.cxx/.hpp/.h` (template literals, raw strings).
   - Wire available host tools (`node --check`, `gofmt -e`, `kotlinc` via `_resolve_kotlinc_bin()`), returning `status="UNAVAILABLE"` (`parser_available=False`) when `tsc`/`clang++`/`tree-sitter-*` are absent (never regex-fake ASTs).
   - `unireview.ast_auditors.inspect_polyglot_ast()` falls back cleanly to lexical rules + explicit `UNAVAILABLE` capability notice.
2. **CycloneDX 1.5 SBOM & Fail-Honest CVE (`univerify/sbom.py`, `cve_scanner.py`):**
   - Stdlib-only Python-scope CycloneDX 1.5 JSON emitter (`tomllib` + `importlib.metadata` + `hashlib` + `uv.lock`).
   - `cve_scanner.py` probes `osv-scanner`, `pip-audit`, and `~/.uniforge/osv_cache/` (enforcing a staleness/TTL check on offline cache); returns `UNAVAILABLE` when absent or expired (non-blocking local, strict CI gated).
3. **`UniExecAdapter` Fork-Isolated Mutation Batch (`uniexec_adapter.py`, `uniexec_helpers.py`, `mutation_runner.py`):**
   - Single `bwrap` container per batch (`enable_scratch_tmp=True`, `PYTHONDONTWRITEBYTECODE=1`, `batch_timeout_sec = max(per_mutant_timeout_sec * n + 10.0, 30.0)`).
   - Launch a **fresh single-threaded Python entrypoint** (`python -m univerify.mutation_worker`) inside `bwrap` BEFORE any threads/SQLite/asyncio are initialized; write each mutant to an import-package path under clean per-mutant `/tmp/mutant_overlay_<id>/<import_pkg>/...` explicitly prepended in container `sys.path` & `PYTHONPATH` (ahead of editable `.pth` finders); call `os.fork()` + `os.setpgrp()` in the child before importing target/test modules, with `os.killpg(..., SIGKILL)` per-mutant timeout/OOM isolation.
   - Report **Wilson score** 95% binomial CIs alongside `mutation_score` when sampling mutants (`<= 20` fast mode).

**Gate:** `pytest -q packages/univerify/tests/ packages/uniwatch/tests/ packages/unireview/tests/ tests/test_uf3_property_and_sbom.py tests/test_pillar_gates.py`

---

## Stage H5 — Distributed Control Plane (`B3`: Deferred — Infra-Gated)
**Honest Classification:** **OUT OF LOCAL SCOPE** until a real second host, NATS/Redis cluster, and KMS are provisioned.
- Zero in-process/SQLite mocks pretending to be NATS, KMS, or multi-tenant SaaS.
- Only opt-in interfaces (`TenantContext` slug validation, `ExternalKmsKeyProvider` fail-closed `UNPROVISIONED`, `BusTransport`, `ExecutionBackend`) live behind `[distributed]` extras without affecting local-first completion scoring.

---

## Stage H6 — Execution Sequencing, Disjoint Swarm Shards & Rollback Protocol

| Stage | Execution Mode | Disjoint Ownership | Stage Checkpoint & Rollback Gate |
| :--- | :--- | :--- | :--- |
| **H1** | Sequential (`H1.1 -> H1.2 -> H1.3`) | `unibus/contracts.py`, `unimemory/context_contracts.py`, `univerify/redaction.py`, `unigov/{workspace,tenancy,db,auditor,cli,path_confinement}.py`, `tests/test_pillar_gates.py` | Commit `h1`; if `test_pillar_gates.py` or `UniRetail 2.0` `uniforge activate` fails, `git reset --hard` to pre-H1. |
| **H2** | Parallel (`W-H2A`, `W-H2B`) | `W-H2A`: `digital_twin/{models,scanner,extractors}.py`<br>`W-H2B`: `digital_twin/{projection_adapter,ablation_benchmark}.py`, `retriever.py`, `tests/` | Commit `h2`; requires `twin_20_weighted_pruned > twin_20_unweighted` & `Distractor_FPR@10` pass. |
| **H3** | Sequential | `src/uniforge/{uf_bm_runner,evolution_orchestrator}.py`, `benchmarks/`, `tests/test_uf3_evolution_e2e.py` | Commit `h3`; requires $N \ge 10$ paired trials + zero hardcoded floats. |
| **H4** | Parallel (`W-H4A`, `W-H4B`) | `W-H4A`: `uniwatch/parsers.py`, `univerify/analysis/parsers.py`, `unireview/ast_auditors.py`<br>`W-H4B`: `univerify/{sbom,cve_scanner,mutation_worker,execution/*}.py` | Commit `h4`; requires `uniforge doctor 20/20`, `ruff check`, `11/11` packages + `git status` hygiene clean. |

