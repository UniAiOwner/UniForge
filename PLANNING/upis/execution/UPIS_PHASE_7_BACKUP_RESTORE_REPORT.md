# UPIS Phase 7 SQLite WAL Backup & Restore Drill Report

**Protocol:** UADP v1.0  
**Implementation:** `packages/unimemory/src/unimemory/db.py` (`backup_database`, `restore_database`)  
**Verified By:** `test_p7_backup_restore_disposable_recovery_drills` & `test_p7_scale_1k_10k_benchmarks`

---

## 1. Backup & Atomic Restore Architecture
- **`backup_database(source_path, backup_path)`:** Opens source in `ConnectionMode.READ_ONLY`, executes SQLite's online `src_conn.backup(dst_conn)` API into `backup_path`, commits, and runs `PRAGMA quick_check` on the resulting backup before returning `integrity_ok=True` and `size_bytes`.
- **Phase 7 Hardening Fix in `restore_database(backup_path, dest_path)`:**
  - Previously, `restore_database` opened `dest_path` directly with `sqlite3.connect(str(dst))`, which failed with `sqlite3.DatabaseError: file is not a database` if `dest_path` contained corrupted/non-SQLite bytes.
  - Fixed cleanly to:
    1. Verify `PRAGMA quick_check == ["ok"]` on `backup_path` (opened `READ_ONLY`) before touching `dest_path`.
    2. Stage restore into a clean sibling temporary file (`.<name>.<pid>.restore_tmp`) via `bkp_conn.backup(dst_conn)`.
    3. Verify `PRAGMA quick_check == ["ok"]` on the staged restore file.
    4. Remove any stale `-wal` / `-shm` sidecars for `dest_path` and atomically swap via `os.replace(staged_tmp, dst)`.

## 2. Empirical Drill Results
1. **Corrupted Target Recovery Drill:** Populated isolated `proj_bkp` (`intelligence.db`, `project_registry.db`, `global_intelligence.db`), backed up all 3 DBs (`integrity_ok=True`), overwrote a disposable target DB with `b"NOT_A_VALID_SQLITE_DB_HEADER"`, executed `restore_database(...)` -> `RESTORED`, `integrity_ok=True`, `PRAGMA quick_check == ["ok"]`, and `100%` row parity on `project_knowledge`.
2. **1k-Node / 1.1k-Event Scale Backup & Restore Timing:**
   - Backup size: `2,031,616 bytes` (`~1.94 MB`)
   - `backup_database`: **`43.17 ms`**
   - `restore_database`: **`48.53 ms`**
