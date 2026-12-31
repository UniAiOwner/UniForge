# UniForge Deep Adaptation Plan (10/10 Sovereign Edition)

**Target Repo:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`
**Beacon Constraints:** Maintain 9+1 pillars cleanly, **freeze `packages/univerify` at `UV-C5`** (zero edits), prevent over-engineering.

---

## Phase 1: `councils` + `uniskill` + `task_engine` (Harsh 3-Lens Gate, Ownership Leases & Zero-Fake-Prod)
1. **3-Lens Harsh Swarm Audit & `>= 9.5/10` Plan Gate (`packages/councils/` + CLI/MCP)**
   - `contracts/models.py`: Add `HarshLensRole` (`SECURITY_AND_DATA`, `UX_AND_PSYCHOLOGY`, `DOMAIN_OPERATOR`), `HarshLensScore`, and `PlanGateResult` (`threshold_10 = 9.5`).
   - `deliberation/five_councils.py`: Add `evaluate_three_lens_harsh_audit(...)` + AST-scoped `detect_fake_production_patterns(...)` (`PY-FAKE-PROD-001/002/003`: flags `Import`/`Call` of `MagicMock`/`use_mock` and `def (fake|mock|dummy)_` in production files while excluding `tests/`, `TYPE_CHECKING`, string literals, and allowing injectable Protocol/Callable delegates).
   - `deliberation/frontal_lobe.py`: Add `gate_plan_execution(...)` supporting `fix_callback` re-rating loop up to `max_rounds = 3`.
   - `packages/councils/src/councils/cli.py`: Add `--harsh-gate` flag on `deliberate_cmd` calling `gate_plan_execution(...)` and exiting `1` if `not res.passed`.
   - `src/uniforge/mcp_server.py`: Register `uniforge_plan_gate` in `TOOLS` + `dispatch_rpc`.
   - `src/uniforge/task_engine_runtime.py`: Fix `prepare_antigravity_handoff()` bug (`overall_consensus_score` instead of missing `consensus_score`) and enforce fail-closed `ok: plan_gate.passed` (`blocked_reason = "PLAN_GATE_BELOW_9_5"` when `< 9.5`).
2. **Non-Overlapping File-Ownership Parallel Dispatch + Lease Release (`packages/uniskill/` + `unibus` + `task_engine`)**
   - `uniskill/orchestration.py`: Extend `AgentSkillAssignment` with `owns_files`, `do_not_edit`, `test_command`, `lease_ids`; add `validate_disjoint_file_ownership(...)`, `bind_ownership_leases(...)` (lazy/injected `unibus`, sorted paths with `level = base_level + idx`, rollback on conflict), and **`release_ownership_leases(...)`** so completed/failed agents never leak file locks.
   - `src/uniforge/task_engine_models.py` + `src/uniforge/task_engine.py`: Add `do_not_edit` to `TaskItem` + `do_not_edit_json` migration on `tasks` table in `.unigov/state.db`.

## Phase 2: `unireview` + `unigov` + `unimemory` (RBAC/Sync Blast-Radius, Reality Diff & Unified Resume)
1. **Kotlin Security, Unwired Permissions & Remove Fake Smoke Test (`packages/unireview/`)**
   - `ast_auditors.py` + `engine.py`: Add `UR-SEC-FAILOPEN-001`, `UR-SEC-ACTOR-001`, `UR-SEC-INTENT-001` (scoped across `*Screen.kt`, `*ViewModel.kt`, `*UseCase.kt` with 1-hop helper/UseCase guard check; excluding `src/test/`, `src/androidTest/`, `tests/`, and `@Preview`), repo-level `detect_unwired_permissions` (`UR-WIRE-PERM-001`, treating `entries`/`values()`/`enumValues` as wired), and migrate `WIRE-001`, `WIRE-002`, `STUB-002` from `quality_review.py` (having `quality_review.py` delegate).
   - `quality_review.py` + `tests/test_unireview_comprehensive.py`: Remove Law-000 violating `test_smoke_quality.py` (`assert True`) auto-fixer (`TEST-001` -> `auto_fixable=False`) and update line 547 test assertion.
2. **Kotlin `@Entity` -> Sync/Backup Blast Radius (`packages/unireview/diff_blast.py`)**
   - Extend `compute_blast_radius` beyond `*.py` to scan `.kt` `@Entity`/`@Database` changes and flag `*Mapper*`, `*Sync*`, `*Backup*`, `*Restore*`, `*Dao*`, `*Migration*` files **only when they reference the modified entity name/import**.
3. **Reality vs Plan Diff & Unified Cross-Project Pause/Resume (`packages/unimemory/`, `packages/unigov/`, `mcp_server.py`)**
   - `unimemory/project_intelligence/comparison.py`: Add `compare_plan_against_reality(...)` returning structured `already_implemented`, `drifted`, `new_items`, and `stale_vfs_warning` against `codebase_symbols_vfs` + `project_sources`.
   - `unigov/checkpoints.py`: Add `pause_milestone_checkpoint(...)` & `resume_milestone_checkpoint(...)` storing `PINNED` milestone state (`git_head`, `task_id`, `task_revision`, `next_action`) via `unimemory.working.WorkingMemoryManager` (explicit DB path) with **fail-closed `git_head` + `task_revision` drift check** on resume.
   - `src/uniforge/mcp_server.py` (`handle_resume` / `uniforge_resume`): Check `resume_milestone_checkpoint` when a pinned milestone exists so there is **one unified resume path** (no split-brain with `active_session.json`).

## Phase 3: `ui_designer` + `DesignEngine` (Design DNA Lock, Compose Hygiene & Psychology Rubric)
1. **Design DNA & Feedback Channel (`packages/ui_designer/core/models.py`)**
   - Extend `ProductContext` (preserving `extra="forbid"` compatibility) with `positive_design_dna`, `forbidden_design_dna`, `feedback_channel` (`"snackbar" | "toast" | "either"`).
   - Add deterministic `PsychologyRubricScore` (explicit static check sum) to `AuditReport`.
2. **Multi-Line `< 48dp` & `ComposeHygieneAnalyzer` (`verification/accessibility.py`, `verification/compose_hygiene.py`)**
   - Upgrade `_SUB_48DP_RE` to scan multi-line `Modifier` chains bound only to the clickable/button call expression (not nested `Icon` children, `UD-L09-001`).
   - Add `ComposeHygieneAnalyzer`: `Toast` vs `SnackbarHost` scoped to `@Composable`/`*Screen*.kt` (`UD-L07-002`), static colors on dark containers (`UD-L02-003`), UI Copy Hygiene (`DEF-*`, `Law FVL-*`, `DPC LockTask`, `TODO` — excluding valid retail word `"Pending"` -> `UD-L13-004`), forbidden DNA (`NeuGlass clutter`, `Square POS` -> `UD-L02-004`/`UD-L07-003`).
   - Wire into `LayerAuditEngine`, `EcosystemWorkflowOrchestrator`, **and `src/uniforge/design_engine.py` (`DesignEngine.audit_repo_ui`)** so `uniforge design` CLI and `uniforge_design_audit` MCP share the exact same checks.

## Phase 4: Verification + Cross-Pillar E2E Test (`pytest`, Zero `@Suppress` / Law-000)
- Run new + existing test suites across `packages/councils/tests`, `packages/uniskill/tests`, `packages/unireview/tests`, `packages/unigov/tests`, `packages/unimemory/tests`, `packages/ui_designer/tests`, and root `tests/`.
- Add **1 real cross-package E2E test** in `tests/test_sovereign_adaptation_e2e.py` exercising `gate_plan_execution` (`councils`) -> `prepare_antigravity_handoff` (`task_engine`) -> `bind_ownership_leases` + `release_ownership_leases` (`uniskill` + `unibus`) -> `pause/resume_milestone_checkpoint` (`unigov` + `unimemory`) without mocks.
