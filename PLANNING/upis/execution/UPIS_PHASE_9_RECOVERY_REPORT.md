# UPIS Phase 9 Database Integrity, Backup & Recovery Report (Stage 4)

**Date:** 2026-12-09  
**Protocol:** UADP v1.0  
**Test Suite:** `packages/unimemory/tests/test_upis_phase9_security_and_recovery.py::test_p9_repeated_backup_corrupted_rejection_and_restore_failure_safety`

---

## 1. Recovery & Safety Controls Verified
- **Repeated Online Backups:** Executed 3 consecutive `backup_database()` cycles on live SQLite WAL storage; all passed `PRAGMA quick_check == ["ok"]`.
- **Corrupted/Incomplete Backup Rejection:** `restore_database()` opens backup `READ_ONLY` and validates `PRAGMA quick_check` before staging; corrupted backups raise `DatabaseCorruptionError`.
- **Original Target Protection on Restore Failure:** Verified empirically that when `restore_database(corrupt_bkp, valid_target)` fails, `valid_target`'s SHA-256 digest remains byte-for-byte unchanged (`pre_sha == post_sha`).
- **Registry & Project DB Recovery:** Both `project_registry.db` and `intelligence.db` backed up and restored onto disposable targets cleanly with `integrity_ok == True`.
- **Protected DBs Untouched:** `~/.unicortex/brain_memory.db` and `.unigov/state.db` never modified.
