# ISC-P3 Certification Report: UniSkill + UniBus + UniWatch Integration

**Phase:** `ISC-P3` (UniSkill + UniBus + UniWatch Integration)  
**Target Packages:** `packages/uniskill`, `packages/unibus`, `packages/uniwatch`  
**Certification Principle:** Non-Self-Certification (`UniGov` tracks DAG state only; all evidence below is empirically measured and awaiting Founder sign-off)

---

## 1. Root-Cause Defects Discovered & Remediated

1. **Linux `inotify` 0-Byte `IN_CREATE` Race Condition (`packages/uniwatch/src/uniwatch/inotify.py`):**
   - **Symptom:** Baseline `packages/uniwatch/tests/test_sentinel.py::test_watcher_loop_cross_platform_detection` failed (`assert len(captured) == 1` -> `0 == 1`, `1 failed, 23 passed`).
   - **Root Cause:** `DEFAULT_EVENT_MASK` included `IN_CREATE`, firing immediately on 0-byte file creation before `write_text()` wrote content and closed the file descriptor, causing `audit_file()` to scan an empty file and exit when `max_events=1`.
   - **Fix:** Updated `DEFAULT_EVENT_MASK = IN_CLOSE_WRITE | IN_MOVED_TO` so `UniWatch` audits files only after write completion or atomic rename.
2. **Monorepo Pytest Collection Collision (`pyproject.toml`):**
   - **Symptom:** Running `pytest` across `packages/unibus/tests` and `packages/uniwatch/tests` together aborted with `import file mismatch` on `test_cli.py`.
   - **Fix:** Added `[tool.pytest.ini_options] addopts = ["--import-mode=importlib"]` to root `pyproject.toml`.
3. **Isolated Bus Injection for Cross-Module Testing (`packages/uniwatch/src/uniwatch/sentinel.py`, `watcher.py`):**
   - Added optional `bus` injection to `check_unibus_lease()`, `dispatch_reflex_alert()`, `audit_file()`, and `WatcherLoop.__init__()`, and returned `bool` publish status from `dispatch_reflex_alert()`.

---

## 2. Empirical Test & Lint Evidence

| Check | Command | Observed Result |
| :--- | :--- | :--- |
| **Combined P3 Suite (`UniSkill` + `UniBus` + `UniWatch` + Integration)** | `/home/uniai/.local/venv314/bin/python -m pytest packages/uniskill/tests packages/unibus/tests packages/uniwatch/tests -q --tb=short` | `109 passed in 6.86s` (`0` failed, `0` skipped) |
| **New Integration Suite Lint** | `/home/uniai/.local/venv314/bin/ruff check --ignore EXE002 packages/uniwatch/tests/test_p3_integration.py` | `All checks passed!` |

### Cross-Module Integration Scenarios Verified (`packages/uniwatch/tests/test_p3_integration.py`)
1. `test_p3_uniwatch_unibus_lease_and_reflex_alert`: Active `UniBus` lease (`file:watched_module.py` held by `agent-alpha`) + `WatcherLoop` syntax violation detection -> surfaces lease warning AND publishes `watch.syntax_violation` (`CRITICAL`) event on `UniBus`.
2. `test_p3_unibus_lease_ttl_recovery`: `agent-alpha` holds 1s TTL lease -> `agent-beta` blocked -> after TTL expiry, `agent-beta` cleanly recovers the lease.
3. `test_p3_uniwatch_restart_and_skill_provenance_bus_alert`: `WatcherLoop` stops after `max_events=1`, restarts cleanly on the same root directory, detects second syntax violation, and `compute_file_sha256` detects digest drift -> publishes `skill.provenance_drift` (`HIGH`) event on `UniBus`.

---

## 3. Residual Notes (Explicitly Disclosed)

- Pre-existing Ruff style lint warnings remain in untouched legacy files of `packages/uniskill`, `packages/unibus`, and `packages/uniwatch` (`ruff check --ignore EXE002` was verified clean on `test_p3_integration.py`; full-package style cleanup was kept out of scope for `ISC-P3` behavioral integration).

---

## 4. Exit Gate Status

- **Empirical Verification:** `PASS` (`109 passed in 6.86s`, `0` failed, `0` skipped)
- **Governance State:** `ISC-P3` marked `COMPLETED`; `ISC-P4` (`UniVerify + Triad + Deliberation`) unlocked to `READY`
- **Human Sign-Off:** Pending Founder Shoeb Ahmad review before starting `ISC-P4`
