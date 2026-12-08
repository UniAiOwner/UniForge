# UPIS Phase 3 Test Evidence

| Verification Gate | Command / Test | Exit Code | Result |
| :--- | :--- | :---: | :--- |
| **Lint & Static Check** | `ruff check packages/unimemory` | `0` | `All checks passed!` |
| **Full UniMemory + UPIS Phase 1–3 Suite** | `pytest packages/unimemory/tests -v --tb=short` | `0` | **`61 passed in 4.06s`** (`0` failed, `0` skipped) |
| **Proposal Lifecycle & Governance (§8 A)** | `test_p3_a_proposal_lifecycle_governance_and_defer_reopen` | `0` | **PASSED** (`DETECTED->ANALYZED->VALIDATED->PENDING_APPROVAL`, idempotent reuse, agent self-approval blocked, defer/reopen, invalid backward transition rejected, reject audit preserved, zero `project_knowledge` mutation) |
| **Plan Comparison & Supersession (§8 B)** | `test_p3_b_plan_comparison_classifications_and_repeatability` | `0` | **PASSED** (`ADDITION`, `EXTENSION`, `REPLACEMENT`, `SUPERSESSION`, `AUTHORITY_VIOLATION`, `CONTRADICTORY_REQUIREMENT`, `REINTRODUCED_SUPERSEDED`, `UNRESOLVED`, deterministic repeatability) |
| **Atomic Integration, Rollback & FTS Separation (§8 C)** | `test_p3_c_atomic_integration_rollback_stale_guards_and_indexing_separation` | `0` | **PASSED** (Rollback at `after_close_old`, `after_insert_new`, `before_commit`; stale revision & disk-mutation guards; `during_indexing` leaves status `INTEGRATED`, idempotent recovery -> `INDEXED`; duplicate integrate no-op) |
| **Isolation, Migration v9 & UniGov Safety (§6, §8 D/E)** | `test_p3_d_and_e_isolation_migration_safety_and_unigov_readonly` | `0` | **PASSED** (Cross-project isolation, fresh + v8->v9 migration preserving existing knowledge/versions/candidates, UniGov SHA-256 unchanged) |
| **UniGov Regression Suite** | `pytest packages/unigov/tests -q --tb=short` | `0` | **`244 passed in 36.94s`** (`0` failed, `0` skipped) |

## Cross-Module Monorepo Regression Evidence (Addendum Check)
| Package / Gate | Command | Result |
| :--- | :--- | :--- |
| `unimemory` | `pytest packages/unimemory/tests -q --tb=short` | **61 passed** (`0` failed, `0` skipped, `4.19s`) |
| `unigov` | `pytest packages/unigov/tests -q --tb=short` | **244 passed** (`0` failed, `0` skipped, `36.94s`) |
| `unibus` | `pytest packages/unibus/tests -q --tb=short` | **29 passed** (`0` failed, `0` skipped, `3.94s`) |
| `uniskill` | `pytest packages/uniskill/tests -q --tb=short` | **53 passed** (`0` failed, `0` skipped, `1.63s`) |
| `uniwatch` | `pytest packages/uniwatch/tests -q --tb=short` | **27 passed** (`0` failed, `0` skipped, `2.62s`) |
| `univerify` | `pytest packages/univerify/tests -q --tb=short` | **92 passed** (`0` failed, `0` skipped, `2.70s`) |
| `uniexec` | `pytest packages/uniexec/tests -q --tb=short` | **178 passed, 18 skipped** (`0` failed, `2.20s`, cgroup skips) |
| Root `tests/` | `pytest tests -q --tb=short` | **44 passed, 2 failed** (`16.84s`; both fail on `Circular dependency detected: uniexec -> univerify -> uniexec`) |
| `doctor` integrity | `check_packages_integrity()` & `check_runtime_data_governance()` | **PASSED** |
| Global DB | `~/.unicortex/brain_memory.db` (`PRAGMA integrity_check`, schema v9) | `ok` (1 source, 42 knowledge items intact) |
