# UPIS Phase 7 Test & Verification Evidence

**Date:** 2026-12-09  
**Isolation Environment:** `UNICORTEX_BRAIN_MEMORY_DB=/tmp/uniforge_phase7_disposable.db`

---

## 1. Lint & Code Quality Verification
- **Command:** `ruff check --select E,F,W --ignore E501 packages/unimemory`
- **Outcome:** **`All checks passed!`** (`0` errors)

## 2. Phase 7 Production Readiness Certification Suite
- **Command:** `pytest packages/unimemory/tests/test_upis_phase7_production_readiness.py -v -s --tb=short`
- **Outcome:** **`6 passed in 3.72s`**
  1. `test_p7_key_lifecycle_kms_outage_and_rotation` (`CREATED -> ACTIVE -> ROTATION_PENDING -> ROTATED -> REVOKED`, `LocalFileKeyProvider` `0o600`/symlink/Ed25519 checks, `ExternalKmsKeyProvider` unprovisioned & fail-closed outage + `safe_replay_event` recovery, zero secret leakage)
  2. `test_p7_global_intelligence_privacy_reidentification_and_resilience` (deny-by-default, cross-separator project token blocking, internal ID/digest blocking, `k >= 3` gate, human-only approval, cascading withdrawal, global DB corruption isolation)
  3. `test_p7_event_crash_recovery_wal_concurrency_and_dead_letter_replay` (`RETRY_PENDING -> PROCESSING_FAILED`, non-replayability of tampered/forged events, `KEY_REVOKED` fail-closed replay, 4-thread concurrent WAL dispatch of 24 signed events)
  4. `test_p7_backup_restore_disposable_recovery_drills` (`backup_database` across all 3 DBs, corrupted target recovery via staged atomic `restore_database`, `PRAGMA quick_check == ['ok']`, `100%` row parity)
  5. `test_p7_read_only_upis_doctor_and_cli_workflows` (`upis doctor --verbose --json` with **0 bytes mutated** across `.uniforge` DBs/WAL/SHM, zero directory creation on missing storage, live `UniWatch -> UniBus -> UniBusAdapter` drain, degraded foreign-scope detection)
  6. `test_p7_scale_1k_10k_benchmarks` (`1,000` knowledge nodes + `999` edges, `1,000` HMAC events, `100` Ed25519 events, `10,000` duplicate lookups, scale backup/restore)

## 3. Sequential Monorepo Regression Suites

| Package / Suite | Command | Result | Notes |
| :--- | :--- | :--- | :--- |
| `unimemory` | `pytest packages/unimemory/tests -q --tb=short` | **81 passed** (`10.83s`) | Covers Phases 1–7 (`0` failed, `0` skipped) |
| `unibus` | `pytest packages/unibus/tests -q --tb=short` | **29 passed** (`4.10s`) | Clean |
| `uniskill` | `pytest packages/uniskill/tests -q --tb=short` | **53 passed** (`2.43s`) | Clean |
| `uniwatch` | `pytest packages/uniwatch/tests -q --tb=short` | **27 passed** (`2.80s`) | Clean |
| `univerify` | `pytest packages/univerify/tests -q --tb=short` | **92 passed** (`3.44s`) | Clean |
| `uniexec` | `pytest packages/uniexec/tests -q --tb=short` | **178 passed, 18 skipped** (`2.89s`) | 18 skips gated on `UNIEXEC_LIVE_CGROUP_PARENT` |
| `unigov` | `pytest packages/unigov/tests -q --tb=short` | **244 passed** (`40.43s`) | `.unigov/state.db` untouched |
| Root `tests/` | `pytest tests -q --tb=short` | **44 passed, 2 failed** (`20.06s`) | Pre-existing `uniexec <-> univerify` DAG cycle (`test_doctor.py:25`, `test_autonomous_benchmark.py:43`) |

## 4. Protected Database Integrity Locks
- `/home/uniai/.unicortex/brain_memory.db` SHA-256: `d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a` (**UNCHANGED**)
- `.unigov/state.db` SHA-256: `60cce227d7f363cb55deb14e00f31afa290be219114ff22d69873702cdeb6f52` (**UNCHANGED**)
