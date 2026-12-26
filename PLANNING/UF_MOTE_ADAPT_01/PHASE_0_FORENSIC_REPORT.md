# `UF-MOTE-ADAPT-01` — Phase 0 Forensic Ground-Truth Report

- **Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`
- **Local Branch / HEAD:** `master` @ `e28efcb` (`2` commits ahead of audited GitHub `v2/master` @ `528eba5`)
- **Diff `528eba5..e28efcb`:** `24` files (`+3216 / -24`), scoped exclusively to `ui_designer` (`OriginOS 7` design intelligence, `reversible_actions.py`, `smoothness_budget.py`, tests, docs) — does NOT touch `skill_runtime.py`, `reflexive_learner.py`, `learner.py`, or `evolution.py`.
- **Pre-existing Uncommitted Working Tree:** `18` modified files + `3` untracked directories preserved untouched.
- **UniGov Registration:** `UF-MA-00` (`IN_PROGRESS`), `UF-MA-P0` (`COMPLETED`), `UF-MA-01..UF-MA-07` (`BLOCKED` awaiting Phase 1 approval).

---

## 1. Live vs. Adapter / Standalone Integration Matrix

| Component | File & Line | Actual Wiring Status | Classification |
| :--- | :--- | :--- | :--- |
| `LiveUniGovPort` / `LiveUniVerifyPort` / `build_live_skill_lifecycle_ports` | `src/uniforge/skill_runtime.py:18-197` | Only called in `tests/test_skill_runtime.py` & `packages/univerify/tests/`; **NOT** called by `unigov/executor.py` or `uniskill/cli.py`. | `IMPLEMENTED_NOT_VERIFIED` (Adapter only) |
| `distill_lesson_into_skill` (`uniskill learn`) | `packages/uniskill/src/uniskill/learner.py:43-103` | **LIVE** — called directly by `packages/unigov/src/unigov/executor.py:1505` (`verify_and_unlock`) and `packages/uniskill/src/uniskill/cli.py:277`. | `PARTIALLY_VERIFIED` (Bypasses `SkillEvolutionEngine`) |
| `SkillEvolutionEngine` | `packages/uniskill/src/uniskill/evolution.py:76-172` | Only called in `packages/uniskill/tests/contracts/test_phase6_to_8_lifecycle.py`; **NOT** wired into `learner.py` or `executor.py`. | `IMPLEMENTED_NOT_VERIFIED` (Standalone) |
| `ReflexiveLearner` | `packages/unigov/src/unigov/reflexive_learner.py:45-105` | **LIVE** in `organ_adapters.py:424` (`ReflexiveLearnerOrganAdapter`) & `unigov/cli.py:1660`. | `PARTIALLY_VERIFIED` (In-memory `self.episodes` only) |

---

## 2. Workstream Evidence & Reproduced Gaps (`UF-MA-01` .. `UF-MA-07`)

| ID | Workstream | Reproduced Local Evidence | Current Status | Migration / Security Risk |
| :--- | :--- | :--- | :--- | :--- |
| `UF-MA-01` | Governance Approval Integrity (`P0`) | `src/uniforge/skill_runtime.py:51-57`: `LiveUniGovPort.request_skill_approval()` returns `approved=True, human_approved=True` with `approver_id="unigov-policy-engine"` without any human decision. | `IMPLEMENTED_NOT_VERIFIED` (Defective) | **HIGH:** Policy engine impersonates human approval. |
| `UF-MA-02` | Unified Learning Lifecycle (`P1`) | `executor.py:1505` & `uniskill/cli.py:277` call `distill_lesson_into_skill()`, appending directly to `references/LESSONS_LEARNED.md` & syncing across all environments (`learner.py:77-84`) without `SkillEvolutionEngine` or `UniVerify`. | `PARTIALLY_VERIFIED` | **HIGH:** Unverified/noisy logs can become permanent skill instructions. |
| `UF-MA-03` | Durable Reflection Persistence (`P1`) | `reflexive_learner.py:50-75`: Creates `self.storage_dir` (`~/.unigov/learning`) but stores `ErrorEpisode` objects only in `self.episodes` RAM list; zero disk read/write. | `PARTIALLY_VERIFIED` | **MEDIUM:** Process restart wipes failure history & recurrence clustering. Schema migration needed when adding JSONL/SQLite persistence. |
| `UF-MA-04` | Artifact-Bound Verification (`P1`) | `skill_runtime.py:126-153`: `LiveUniVerifyPort.verify_outcome()` runs `InvariantGuard.check_code(execution_response.stdout)` only; does not inspect artifact SHA-256 digests, changed files, or test results. | `PARTIALLY_VERIFIED` | **HIGH:** Passes even if target artifact was untouched or broken. |
| `UF-MA-05` | Progressive Context Contract (`P2`) | `uniskill/router.py` and `unimemory/retriever.py` exist separately, but no shared runtime contract enforces token budgets, retrieval provenance, or excluded-context reasons. | `NOT_IMPLEMENTED` | **LOW/MEDIUM:** Backward-compat required for existing router/retriever callers. |
| `UF-MA-06` | Agent Turn Ledger (`P2`) | Individual `UniGov` checkpoints and `skill_lifecycle_events` exist, but no unified append-only turn ledger links `Task -> Agent -> Decisions -> Files -> Digests -> Tests -> Approval -> Rollback`. | `NOT_IMPLEMENTED` | **LOW:** Additive schema/JSONL ledger with rollback pointers. |
| `UF-MA-07` | Unified Invocation Contract (`P3`) | `uniforge`, `unigov`, `uniskill`, `uniexec` CLIs & MCP exist independently with `--json` flags, but no unified governed invocation contract across CLI/JSON/MCP. | `PARTIALLY_VERIFIED` | **LOW:** Must preserve existing CLI flags. |

---

## 3. Phase 0 Exit Gate
- **No source files modified** during Phase 0.
- All 7 workstreams reproduced against local `master @ e28efcb` (`v2/master @ 528eba5` compared cleanly).
- **Awaiting Founder Authorization** to unlock **Phase 1 (`UF-MA-01` through `UF-MA-04`)**.
