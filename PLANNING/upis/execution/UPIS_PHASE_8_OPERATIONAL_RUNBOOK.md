# UPIS Phase 8 Operational Runbook (Pilot & Auto-Resume)

**Protocol:** UADP v1.0  
**Scope:** Daily Pilot Health, Backup/Restore, and Task Auto-Resume Operations

---

## 1. Daily Pilot Health Check (Read-Only)
```bash
uniforge upis doctor <project_id> --storage .uniforge/phase8_pilot --bus-db .uniforge/phase8_pilot/bus.db --verbose --json
```
- Confirm `healthy == true`, `read_only == true`, `checks.dependency_dag.passed == true`, `checks.global_intelligence.project_sharing_authorized == false`, and `checks.key_security.external_kms_status == "UNPROVISIONED"`.

## 2. Durable Task Auto-Resume
```bash
uniforge resume --project-root . --json
```
- Inspects `.uniforge/checkpoints/active_session.json`, live workspace files, and `git status --short` to resume from the exact interrupted step.

## 3. Pilot Backup & Disposable Restore Drill
- Backup: `backup_database(pilot_db, backup_path)` (`PRAGMA quick_check` verified).
- Restore drill: `restore_database(backup_path, disposable_target)` — never overwrite live pilot DB during verification drills.
