# UPIS Phase 5 Formal Contract & Architecture Specification (Stage B)

**Engine Version:** `upis-impact-v1.0`  
**Status:** Frozen Baseline for Phase 5 Implementation (`packages/unimemory/`)

---

## 1. Ten Impact Dimensions (Preserving Canonical Names from `UPIS_MASTER_ARCHITECTURE_V1.md` §14)
1. `Functional`: Requirements, features, user workflows affected. Evidence: `Requirement`/`Feature`/`Workflow` nodes. Missing evidence -> `UNKNOWN`.
2. `Architectural`: Modules, components, layer/ownership boundaries, ADRs. Evidence: `Module`/`Component`/`ArchitectureDecision` nodes & edges. Missing -> `UNKNOWN`.
3. `Interface`: Interfaces, RPCs, APIs (`Interface`, `INTERFACE_EXPOSED_BY_MODULE`). Missing -> `UNKNOWN`.
4. `Dependency`: Upstream/downstream dependency edges, transitive paths, cycles. Missing -> `UNKNOWN`.
5. `Data`: Data models, schema/persistence claims (`DataModel`, `SQLite`, `migration`, `schema`).
6. `Security`: Trust boundaries, permissions, auth, isolation, sandboxing (`Security`, `symlink`, `confinement`, `auth`, `permission`).
7. `Execution`: Execution workflows, tasks, runtimes (`Task`, `Milestone`, `Execution`).
8. `Verification`: Tests, invariants, verification evidence (`Test`, `TestReport`, `Constraint`, `TEST_VERIFIES_REQUIREMENT`).
9. `Migration`: Backward compatibility, schema upgrades, supersession/deprecation (`MIGRATION`, `SUPERSEDED`, `REPLACES`).
10. `Operational`: Deployment, monitoring, diagnostics, backup/recovery (`Deployment`, `Operational`, `backup`, `doctor`).

Any dimension lacking graph/entity evidence where impact cannot be bounded is classified `UNKNOWN` or `INCOMPLETE`, never `NONE` / `I0`.

---

## 2. Deterministic `I0`–`I5` Severity Model
- `I0`: Proven no impact — ONLY valid when `analysis_completeness == "COMPLETE"`, target resolves deterministically, zero direct/indirect dependents, zero invariant hits, zero open conflicts, zero unresolved items.
- `I1`: Local documentation or isolated component impact (`<= 1` entity, no cross-module edges, no invariant/security/data/migration dimensions hit).
- `I2`: Single-module impact (`1` module / localized code/test surface, zero cycles or critical invariants).
- `I3`: Cross-module or interface impact (`>= 2` modules, or `Interface` dimension affected, or multi-hop indirect dependencies).
- `I4`: Cross-system architectural risk (`CONFLICT` present, dependency cycle encountered, or `Security`/`Data`/`Migration` dimension affected across modules).
- `I5`: Critical / invariant / unbounded / unresolved impact (`BLOCK_BUILD` invariant / `Constraint` impacted, unresolved/missing core target evidence, or `analysis_completeness == "INCOMPLETE"` due to truncated traversal limits).

---

## 3. Traversal Bounds & Non-Mutation Guarantees
- Default bounds: `max_depth = 4`, `max_nodes = 250`, `max_edges = 500`, `max_paths = 100`.
- Exceeding any bound sets `analysis_completeness = "INCOMPLETE"` and appends explicit truncation warnings (preventing `I0` downgrade).
- `simulate_architecture_change()` operates purely on an in-memory snapshot copy (`simulation_mode = "DRY_RUN"`, `persistent_mutation = False`), never writing to SQLite, filesystem, or UniGov.
- `analyze_requirement_traceability()` separates `MISSING_IMPLEMENTATION`, `MISSING_TEST`, `MISSING_VERIFICATION`, `VERIFICATION_FAILED`, `STALE_EVIDENCE`, `AMBIGUOUS_MAPPING`, `PARTIAL`, `INSUFFICIENT_EVIDENCE`, and `COMPLETE`, plus superseded-reference and orphan code/test detection.
