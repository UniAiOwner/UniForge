# UniGov 2.1 — U0 + U1 Closure Matrix (UG-001..UG-007, UG-101..UG-108)

**Feature Branch:** `feature/unigov-2.1-hardening` (uncommitted; `master` preserved at `c53eee6138cd25b0552a37dbe6af9ab8d3d0784a`)
**Formal Governance Status:** **U0 + U1 COMPLETE (`15 / 15` numbered UG tasks CLOSED)**
**Next Roadmap Phases (Not Started):** U2 (Five Organs Integration), U3 (Antigravity MCP Lifecycle Contract), U4 (Adversarial & Release Certification)

## Earlier Closed Foundations (`UG-001`..`UG-004`)
| Task | Scope | Status |
| :--- | :--- | :--- |
| **UG-001** | Quality Gate Integrity (`reviewer.py`, `baseline.py`) | **CLOSED** |
| **UG-002** | Mandatory Verification Evidence (`db.py`, `executor.py`) | **CLOSED** |
| **UG-003** | Sandboxed Verification Execution (`uniexec`, `executor.py`) | **CLOSED** |
| **UG-004** | Canonical Path Confinement (`path_confinement.py`, `executor.py`, `reviewer.py`, `sentinel.py`, `evolution.py`) | **CLOSED** |

## Formally Accepted & Closed in This Programme (`UG-005`..`UG-007`, `UG-101`..`UG-108`)
| Task | Implementation Evidence | Test Evidence | Status |
| :--- | :--- | :--- | :--- |
| **UG-005** | `checkpoints.py` (`create_task_checkpoint`, `finalize_task_checkpoint`); `executor.py` (`create_git_checkpoint`, no `git add -A`) | `test_ug005_ug006_checkpoints_rollback.py` | **CLOSED** |
| **UG-006** | `checkpoints.py` (`rollback_task_checkpoint`), `path_confinement.py` (`confined_unlink`), `task_engine.py` (`recover_task`) | `test_ug005_ug006_checkpoints_rollback.py`, `tests/test_phase2_integration.py` | **CLOSED** |
| **UG-007** | Zero direct `UPDATE tasks SET status` outside `state_machine.py`; fail-closed `repo_root`, `actor`, audit-failure rollback, MCP gates | `test_ug007_ug101_to_108_state_machine.py` | **CLOSED** |
| **UG-101** | `db.py` idempotent `tasks` CHECK migration (`CLAIMED`/`RUNNING`/`CANCELLED`), `state_version`, leases, `task_checkpoints`, `task_checkpoint_files` | `test_ug101_legacy_schema_migration_preserves_data_and_fk_integrity` | **CLOSED** |
| **UG-102** | `state_machine.py` (`ALLOWED_TRANSITIONS`, `transition_task`, `IllegalTransitionError`, `BEGIN IMMEDIATE`) | `test_ug102_illegal_transitions_and_ug105_stale_evidence_rejected` | **CLOSED** |
| **UG-103** | `state_machine.py` (`claim_task`, `release_claim`, `recover_stale_claims`) | `test_ug103_concurrent_claims_and_stale_lease_recovery` | **CLOSED** |
| **UG-104** | `state_machine.py` (`add_task_dependency`, `evaluate_and_unlock_dependents`), `invariants.py` | `test_ug104_dependency_cycle_rejected_and_failed_dep_blocks_unlock` | **CLOSED** |
| **UG-105** | `db.py` (`compute_task_revision`, `state_version` bump), `state_machine.py` stale-revision rejection | `test_ug102_illegal_transitions_and_ug105_stale_evidence_rejected`, `test_ug002_verification_evidence.py` | **CLOSED** |
| **UG-106** | `executor.py` (`verify_and_unlock` routed via `transition_task(..., "VERIFYING")` -> `transition_task(..., "COMPLETED", evidence_run_id=...)`) | `test_ug002_verification_evidence.py`, `test_ug003_sandbox_verification.py` | **CLOSED** |
| **UG-107** | `reconciler.py` (removed heuristic `COMPLETED` writes; added `RECONCILE_OBSERVATION` + `recover_workspace_state`) | `test_ug107_ug108_reconciler_never_manufactures_completion_and_parent_rollup` | **CLOSED** |
| **UG-108** | `state_machine.py` (`rollup_parent_states`), `mcp.py` (`unigov_claim_task`, `unigov_transition_task`, `unigov_rollback_task`, `unigov_recover_state`) | `test_ug107_ug108_reconciler_never_manufactures_completion_and_parent_rollup`, `test_ug007_ug101_to_108_state_machine.py` | **CLOSED** |

## Final Verification Snapshot (`feature/unigov-2.1-hardening`)
- **UniGov**: `179 passed in 27.08s` (0 failed, 0 skipped)
- **UniExec**: `162 passed, 17 skipped in 1.22s` (17 live cgroup v2 tests skipped without `UNIEXEC_LIVE_CGROUP_PARENT`; tracked in `UG-003-BL-CGROUP-LIVE`)
- **Root**: `45 passed in 12.78s` (0 failed, 0 skipped)
- **Ruff (UG-004..108 new modules/tests)** & **`git diff --check`**: Passed
- **Deferred Backlog**: `UG-003-BL-PYTEST`, `UG-004-BL-LINT`, `UG-003-BL-CGROUP-LIVE`
