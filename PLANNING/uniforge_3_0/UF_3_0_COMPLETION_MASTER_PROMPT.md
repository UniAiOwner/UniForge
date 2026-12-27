# UniForge 3.0 — Completion Master Prompt & Guided TODO (v3.0 — 3-Critic Hardened)

**Target Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0` (`main @ ca422ed`, `https://github.com/UniAiOwner/UniForge-3.0.git`)  
**Baseline Already Completed:** Phase 0 (`UF-3.0-P0`) audit docs, `products/unidesign/` clean migration + `integrations/unidesign/bridge.py`, and standalone Phase 1 primitives (`unigov/uf3_contracts.py`, `univerify/assurance_gate.py`, `councils/decision_record.py`, `unimemory/digital_twin/`, `uniskill/skill_qualification.py`).

---

## Copy-Paste Execution Prompt (v3.0)

```text
You are completing the end-to-end engineering of UniForge 3.0 inside `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0` (branch `main`, remote `origin` = `https://github.com/UniAiOwner/UniForge-3.0.git`).

### Non-Negotiable Architecture & Safety Constraints
1. Preserve the 11-pillar acyclic DAG (`0` Tarjan SCC cycles). Do NOT add a 12th pillar and do NOT increase cross-pillar static imports in `packages/unigov` or `packages/uniskill` (both are at `4/4` max cap in `tests/test_pillar_gates.py`). Place ALL cross-pillar wiring (`T2.x`, `T5.1`, `T5.2`) in `src/uniforge/`.
2. Anti-Khichdi & Reuse: extend existing `packages/unigov/src/unigov/evolution.py` (`SandboxEvolutionEngine`) and `src/uniforge/cli_subapps/evolve.py` from `src/uniforge/` rather than creating a parallel evolution ledger.
3. Law-000 Zero Shortcuts: zero mocked passes, zero `@Suppress`, zero weakened assertions (never relax `< 15.0s` in `test_14`), zero skipped verification gates.
4. Truthful Reporting & Fail-Closed Escalation:
   - Never mark any task done without fresh, unmasked CLI/test output run AFTER your final edit using `/home/uniai/.local/venv314/bin/python` (or `uniforge` once `T1.2` passes).
   - If an external toolchain prerequisite is missing or offline (e.g., offline `npm ci`, missing Android SDK / `local.properties`), report `BLOCKED` with exact error output — NEVER fake a pass.
5. Repository Hygiene: never commit `node_modules/`, `.gradle/`, `.kotlin/`, `build/`, `.uniforge/`, `.unigov/`, `*.db`, or `*.log`.
6. Canonical Source Rule: Markdown specs remain canonical; `.og` and `Project Digital Twin` remain read-only derived representations that never grant authorization.

### Swarm & Execution Strategy
- Follow the Dependency & Parallelism Map below strictly: run sequential gates (`T1.1 -> T1.2 -> T1.3`) before parallelizing disjoint workers.
- Every Swarm worker MUST own a strictly disjoint file set (including explicit `tests/` file paths) and run its targeted `pytest` / build command before posting `[done]`.
- **Per-Stage Checkpoint Rule:** At the end of EACH Stage (`1..6`), verify `git status` has zero untracked `.db`, `.log`, `node_modules/`, `.gradle/`, `.kotlin/`, or `build/` files, mark completed `[x]` items in `PLANNING/uniforge_3_0/UF_3_0_COMPLETION_MASTER_PROMPT.md`, and create a clean `git commit` checkpoint before starting the next stage.
- If any regression breaks `tests/test_pillar_gates.py`, `evolve docs --strict`, or live `UniRetail 2.0` compatibility, stop and fix the root cause before moving to the next stage.
```

---

## Swarm Parallelism & Dependency Map (Disjoint Ownership Verified)

| Stage | Execution Mode | Worker Shards (Strictly Disjoint Files) | Stage Exit Gate |
| :--- | :--- | :--- | :--- |
| **Stage 1** | Sequential (`T1.1 -> T1.2 -> T1.3 -> T1.4`) | Single coordinator/worker | `uniforge` + all 11 pillars import from `UniForge 3.0`; `activate`, `doctor`, `test_cmd` (`11/11` pkgs), `UniRetail 2.0` compat pass |
| **Stage 2** | Parallel shards (`W2-A`, `W2-B`, `W2-C`, `W2-D`) | `W2-A`: `src/uniforge/mesh/adapters.py`, `tests/test_mesh_protocol.py` (`T2.1`)<br>`W2-B`: `src/uniforge/composition.py`, `src/uniforge/task_engine.py`, `tests/test_task_engine.py`, `tests/test_uf3_composition_integration.py` (`T2.2`, `T2.4`)<br>`W2-C`: `src/uniforge/cli_subapps/twin.py` (new), `src/uniforge/cli.py`, `tests/test_twin_cli.py`, `packages/unimemory/tests/test_objectgraph_units.py` (`T2.3`)<br>`W2-D`: `packages/unitie/tests/*` (`T2.5`) | `pytest -q tests/test_mesh_protocol.py tests/test_pillar_gates.py tests/test_task_engine.py tests/test_uf3_composition_integration.py tests/test_twin_cli.py packages/unimemory/tests/ packages/unitie/tests/` exits `0` |
| **Stage 3** | Parallel shards (`W3-A`, `W3-B`, `W3-C`) | `W3-A`: `products/unidesign/sdk/web` (`T3.1`)<br>`W3-B`: `products/unidesign/app` (`T3.2`)<br>`W3-C`: `integrations/unidesign/`, `tests/test_unidesign_integration.py` (`T3.3`) | Web `npm ci && npx tsc --noEmit && npm test` exit `0`; Android `:app:testDebugUnitTest` + Roborazzi exit `0` (or `BLOCKED`); `unidesign_integration` + `tools` exit `0` |
| **Stage 4** | Parallel shards (`W4-A`, `W4-B`, `W4-C`) | `W4-A`: `packages/unigov/tests/test_uf3_security_acl.py` (`T4.1`)<br>`W4-B`: `packages/uniexec/`, `src/uniforge/resume.py` (`T4.2`)<br>`W4-C`: `packages/univerify/tests/test_uf3_property_and_sbom.py`, `tests/test_uf3_property_and_sbom.py` (`T4.3`) | Adversarial auth/ACL, crash recovery, and Hypothesis (`>= 50`) + dependency provenance tests exit `0` |
| **Stage 5** | Sequential (`T5.1 -> T5.2`) | Coordinator / single shard (`src/uniforge/learning_pipeline.py`, `src/uniforge/evolution_orchestrator.py`, `tests/test_uf3_evolution_e2e.py`) | `SkillQualificationGate` E2E + `SandboxEvolutionEngine` benchmark & rollback test exit `0` |
| **Stage 6** | Sequential (`T6.1 -> T6.2`) | Coordinator | Full `11`-pillar suite + root `tests/` + `tools` + `ruff` + `doctor` (`20/20`) + `docs --strict` + `awareness` (`0` cycles, `0` untested high-blast) + `git push origin main` |

---

## Guided TODO (With Exact Verify Commands & Pass Criteria)

### Stage 1 — Runtime, CLI, Test-Runner & Activation Closure
- [x] **T1.1 Fix `activator.py` Import Bug:**
  - **Work:** Fix `ingest_specification_document` import in `src/uniforge/activator.py:192` to use `ingest_path` (from `packages/unigov/src/unigov/ingest.py`) and add a regression test in `tests/`.
  - **Verify:** `PYTHONPATH="src:packages/unigov/src:packages/univerify/src:packages/councils/src:packages/unimemory/src:packages/uniskill/src:packages/ui_designer/src:packages/unibus/src:packages/uniexec/src:packages/unireview/src:packages/unitie/src:packages/uniwatch/src" /home/uniai/.local/venv314/bin/pytest -q tests/test_ode015_orchestration_integration.py`
  - **Pass criteria:** `0` failed, zero `ImportError` on `unigov.ingest`.
- [x] **T1.2 Switch Global CLI & All 11 Pillars in `venv314` to `UniForge 3.0` (Plus Backward-Compat Gate):**
  - **Work:** Editable-install root AND all 11 sub-packages into `/home/uniai/.local/venv314/bin/pip` (`pip install --no-deps --no-build-isolation -e ...` or install `hatchling` for `packages/uniexec` if build isolation fails; fallback `.pth` file cleanly documented if `hatchling` unavailable offline).
  - **Verify:**
    1. `/home/uniai/.local/venv314/bin/python -c "import uniforge, unigov, unimemory, univerify, uniskill, councils, unitie, ui_designer, unibus, uniexec, unireview, uniwatch; mods=[uniforge, unigov, unimemory, univerify, uniskill, councils, unitie, ui_designer, unibus, uniexec, unireview, uniwatch]; assert all('UniForge 3.0' in m.__file__ for m in mods), [m.__file__ for m in mods]; print('ALL_12_FROM_UF3_OK')"`
    2. `uniforge doctor && uniforge activate "/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0"`
    3. `uniforge activate "/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail 2.0"`
  - **Pass criteria:** prints `ALL_12_FROM_UF3_OK`, `doctor` `20/20 PASS`, and BOTH `UniForge 3.0` and `UniRetail 2.0` activate with `exit 0`.
- [x] **T1.3 Stabilize Bounded Activation Timing (`test_14` — Anti-Cheat Enforced):**
  - **Work:** Address the >22.5s cumulative sequential budget in `src/uniforge/activator.py:385-391` (`_sync_unigov_tasks()` `10.0s` + `_scan_runtime_pillars()` sequential `unimemory-sync`, `git diff`, `UniWatchEngine.doctor()`, `git status`, `kotlin-wiring`) using a shared activation deadline or concurrent bounded scans. **STRICTLY FORBIDDEN:** never relax `< 15.0` in `tests/test_ode015_orchestration_integration.py:251`.
  - **Verify:** `pytest -q tests/test_ode015_orchestration_integration.py -k test_14` (3 consecutive runs) -> **Pass criteria:** `3/3` pass `< 15.0s`.
- [x] **T1.4 Fix `uniforge test` Blind Spot (`src/uniforge/cli.py:345`):**
  - **Work:** Update `test_cmd` in `src/uniforge/cli.py` to discover and execute ALL 11 `packages/*` (`councils`, `ui_designer`, `unibus`, `uniexec`, `unigov`, `unimemory`, `unireview`, `uniskill`, `unitie`, `univerify`, `uniwatch`) + root `tests/`, removing stale nonexistent `triad`/`deliberation` entries.
  - **Verify:** `python3 -m uniforge.cli test --help` + inspect test discovery covers `11/11` packages + root `tests/`.

### Stage 2 — End-to-End Live Wiring of UF-3.0 Primitives (`GAP-08`, `GAP-09`, `GAP-10`)
- [x] **T2.1 Wire `UniTIEMeshAdapter` & `UniWatch -> DigitalTwin` Event Topic (`GAP-09`):**
  - **Work (`W2-A`):** Add `UniTIEMeshAdapter` and typed topics (`mesh.twin.mark_stale`, `mesh.assurance.evaluated`, `mesh.decision.recorded`) in `src/uniforge/mesh/adapters.py`.
  - **Verify:** `pytest -q tests/test_mesh_protocol.py tests/test_pillar_gates.py` -> **Pass criteria:** `0` failed, `0` cycles, `unigov`/`uniskill` coupling `<= 4`.
- [x] **T2.2 Wire `TaskLifecycleMachine` (`IC-01..IC-06`):**
  - **Work (`W2-B`):** Bind `packages/unigov/src/unigov/uf3_contracts.py` into `src/uniforge/composition.py` and `src/uniforge/task_engine.py` so `VERIFYING` failure cannot jump to `COMPLETED` and human acceptance remains separate.
  - **Verify:** `pytest -q tests/test_task_engine.py packages/unigov/tests/test_uf3_contracts.py` -> **Pass criteria:** `0` failed.
- [x] **T2.3 Wire `Project Digital Twin` CLI, Watch Hook & ObjectGraph High-Blast Tests:**
  - **Work (`W2-C`):** Add `src/uniforge/cli_subapps/twin.py` (`twin scan`, `twin status`, `twin stale`) + register in `src/uniforge/cli.py`, emit `UniWatch` stale triggers through `MeshDispatcher` (`W2-A` topic) to `mark_files_stale()`, and add direct unit tests in `packages/unimemory/tests/test_objectgraph_units.py` for `unimemory.objectgraph.{models,validator,exporter}` (driving `Untested High-Blast (>=3)` from `3` to `0`).
  - **Verify:** `uniforge twin --help && pytest -q tests/test_twin_cli.py packages/unimemory/tests/test_digital_twin.py packages/unimemory/tests/test_objectgraph_units.py` -> **Pass criteria:** `0` failed.
- [x] **T2.4 Wire `DecisionRecord` & `EvidenceAssuranceGate`:**
  - **Work (`W2-B`):** Connect `councils/decision_record.py` (`advisory_only=True`) and `univerify/assurance_gate.py` in `src/uniforge/composition.py` + `tests/test_uf3_composition_integration.py` so task completion emits a revision-bound evidence bundle.
  - **Verify:** `pytest -q packages/councils/tests/test_decision_record.py packages/univerify/tests/test_assurance_gate.py tests/test_uf3_composition_integration.py` -> **Pass criteria:** `0` failed.
- [x] **T2.5 Expand `UniTIE` Tests (`GAP-10`):**
  - **Work (`W2-D`):** Expand `packages/unitie/tests/` with calibration and advisory-only boundary tests.
  - **Verify:** `pytest -q packages/unitie/tests/` -> **Pass criteria:** `>= 6` test cases pass, `0` failed.

### Stage 3 — UniDesign Product CI & Cross-Platform Qualification
- [x] **T3.1 Verify `products/unidesign/sdk/web`:**
  - **Work (`W3-A`):** Run `npm ci` (never committing `node_modules/`), TypeScript typecheck, and Node tests.
  - **Verify:** `cd products/unidesign/sdk/web && npm ci --ignore-scripts && npx tsc --noEmit && npm test` -> **Pass criteria:** `exit 0` (or report `BLOCKED` if offline npm registry unreachable).
- [x] **T3.2 Verify `products/unidesign` Android Build & Roborazzi:**
  - **Work (`W3-B`):** Run isolated Gradle unit tests & Roborazzi check using `ANDROID_SDK_ROOT=/home/uniai/Android/Sdk` (and `JAVA_HOME` if needed; never commit `local.properties`, `.gradle/`, `.kotlin/`, `build/`).
  - **Verify:** `cd products/unidesign && ANDROID_SDK_ROOT=/home/uniai/Android/Sdk ./gradlew :app:testDebugUnitTest verifyRoborazziDebug --console=plain` -> **Pass criteria:** `BUILD SUCCESSFUL` (or report `BLOCKED` with exact Gradle error if offline/SDK constraint blocks).
- [x] **T3.3 Extend `integrations/unidesign` & Cross-Platform Codegen Conformance:**
  - **Work (`W3-C`):** Expand `tests/test_unidesign_integration.py` for token parity + `packages/ui_designer/` conformance, and verify `products/unidesign/tools` (`generate_shared_contracts.py`, `p3/p5/p6`) matches `unidesign.tokens.json`.
  - **Verify:** `pytest -q tests/test_unidesign_integration.py && PYTHONPATH="products/unidesign/tools" pytest -q products/unidesign/tools` -> **Pass criteria:** `0` failed.

### Stage 4 — Security Re-Validation & Assurance (`WP-05`, Phase 3–4)
- [x] **T4.1 Principal Auth & SQLite ACL Audit (`UF-3.0-SAB-01 §11.3`):**
  - **Work (`W4-A`):** Write `packages/unigov/tests/test_uf3_security_acl.py` testing `TaskLifecycleMachine` transition bypass resistance, `DigitalTwin` non-authorization, cryptographic human-principal auth, and SQLite/filesystem governance state isolation.
  - **Verify:** `pytest -q tests/test_risk01_human_auth.py tests/test_sec02_production_trust.py packages/unigov/tests/test_unigov_security_and_core_coverage.py packages/unigov/tests/test_uf3_security_acl.py` -> **Pass criteria:** `0` failed.
- [x] **T4.2 Isolated Workspace Crash Recovery:**
  - **Work (`W4-B`):** Verify checkpointed task-level isolated workspaces + idempotent crash recovery in `packages/uniexec/` + `src/uniforge/resume.py`.
  - **Verify:** `pytest -q tests/test_resume.py tests/test_phase9_auto_resume_adversarial.py packages/uniexec/tests/` -> **Pass criteria:** `0` failed.
- [x] **T4.3 Property-Based & Dependency/SBOM Provenance Gate:**
  - **Work (`W4-C`):** Add `tests/test_uf3_property_and_sbom.py` with Hypothesis (`max_examples >= 50`) for `TaskLifecycleMachine` & `DigitalTwinScanner`, plus deterministic `pip list --format=json` vs `pyproject.toml` dependency provenance verification (standard `tomllib`/`json`, zero ad-hoc parsers).
  - **Verify:** `pytest -q tests/test_uf3_property_and_sbom.py` -> **Pass criteria:** `0` failed.

### Stage 5 — Engineering Learning & Governed Evolution (Phase 5–6, Wired in `src/uniforge/`)
- [ ] **T5.1 Experience-to-Skill Compilation Pipeline (Zero `unigov`/`uniskill` Coupling Increase):**
  - **Work:** Build `src/uniforge/learning_pipeline.py` connecting `UniMemory` failure/recovery episodes to `SkillQualificationGate` (`UNTRUSTED -> regression -> UniGov approval`), keeping `unigov` and `uniskill` cross-pillar imports at `4/4`.
  - **Verify:** `pytest -q packages/uniskill/tests/test_skill_qualification.py tests/test_self_learning_v2.py tests/test_pillar_gates.py` -> **Pass criteria:** `0` failed, coupling `<= 4`.
- [ ] **T5.2 Sandboxed Evolution Loop Extending `SandboxEvolutionEngine`:**
  - **Work:** Build `src/uniforge/evolution_orchestrator.py` reusing `packages/unigov/src/unigov/evolution.py` (`SandboxEvolutionEngine`) + `src/uniforge/cli_subapps/evolve.py` with `UF-BM` before/after metrics (retrieval recall, token count, latency, pass rate), `UniExec` isolation, `UniVerify` gate, and automatic rollback on regression (`tests/test_uf3_evolution_e2e.py`).
  - **Verify:** `pytest -q tests/test_uf3_evolution_e2e.py` -> **Pass criteria:** candidate beats baseline before promotion and rolls back cleanly on degradation (`0` failed).

### Stage 6 — Final Certification, Sync & Push
- [ ] **T6.1 Full Gate Sweep (Zero Failures Allowed):**
  - **Verify:**
    1. `python3 -m uniforge.cli test` -> `0` failures across ALL `11/11` packages + root `tests/`
    2. `PYTHONPATH="products/unidesign/tools" pytest -q products/unidesign/tools` -> `0` failures
    3. `ruff check packages/ src/ tests/ integrations/` -> `All checks passed!`
    4. `uniforge doctor` -> `20/20 PASS`, `0` cycles
    5. `uniforge evolve docs --strict` -> `PASS`, `0` missing READMEs, `0` broken links
    6. `uniforge evolve awareness --no-persist` -> `0` Tarjan SCC cycles AND `Untested High-Blast (>=3): 0`
- [ ] **T6.2 Logs, Brain Sync & GitHub Push:**
  - **Work:** Append dated evidence to `dev_logs.txt`, update `walkthrough.md`, run `python3 ~/.agents/skills/agentic-memory-and-cognitive-engine/scripts/auto_brain_sync.py "/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0"`, verify `git status` has zero untracked `.db`/`node_modules`/build dirs, commit, and push to `origin/main` (`https://github.com/UniAiOwner/UniForge-3.0.git`).
