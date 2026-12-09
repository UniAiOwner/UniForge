# UPIS Phase 9 Operational Readiness & Risk Closure Report (Stage 7)

**Date:** 2026-12-09  
**Protocol:** UADP v1.0  
**Scope:** Single-Host Incident Response Procedures & Founder Decision Papers

---

## 1. Incident Response Playbooks (All 12 Scenarios)

| # | Incident | Detection Signal | Immediate Safe Action |
| :- | :--- | :--- | :--- |
| 1 | **Invalid Signature** | `upis_event_log` `INVALID_SIGNATURE` (`BAD_SIGNATURE` / `PAYLOAD_HASH_MISMATCH`) | Fail closed automatically; never replay (`safe_replay_event` refuses). Inspect sender key & envelope integrity. |
| 2 | **Key Loss** | `LocalFileKeyProvider` missing key / `UNKNOWN_OR_UNSIGNED` | Provision new `0o600` key on POSIX ext4 (`~/.local/share/uniforge/...`), rotate via `ACTIVE` replacement, revoke old ID. |
| 3 | **Key Rotation Failure** | `ROTATION_PENDING` overlap expired prematurely | Re-stage replacement `ACTIVE` key; keep old key `ROTATION_PENDING` only until `UniBus` backlog drains, then `ROTATED`. |
| 4 | **KMS Unavailable** | `KEY_PROVIDER_UNAVAILABLE` (`RETRY_PENDING` / `PROCESSING_FAILED`) | Never bypass auth. Restore KMS/file mount, verify `provider_health().available`, then replay eligible rows via `safe_replay_event()`. |
| 5 | **Dead-Letter Accumulation** | `upis doctor` `dead_letter_total > 0` | Run `inspect_failed_events()`, separate `INVALID_SIGNATURE` (do not replay) from `PROCESSING_FAILED` (replay after root fix). |
| 6 | **Stuck Event Processing** | Rising `oldest_pending_age_seconds` in `upis doctor` | Check `UniBus` pending queue and worker logs; drain bounded batch and inspect handler exceptions. |
| 7 | **Failed Backup** | `backup_database()` raises `DatabaseCorruptionError` / I/O error | Inspect disk space and source DB `run_integrity_diagnostics()`. Do not overwrite prior verified backups. |
| 8 | **Failed Restore** | `restore_database()` raises `DatabaseCorruptionError` | Original target DB stays untouched (verified atomic staging). Fall back to earlier verified `.db.bak`. |
| 9 | **Corrupted Checkpoint** | `uniforge resume --json` exits `2` (`CORRUPTED_CHECKPOINT`) | Safe stop; do NOT guess. Inspect `.uniforge/checkpoints/active_session.json` and `git status` manually. |
| 10 | **Interrupted Task Recovery** | Session stop / restart with `IN_PROGRESS` checkpoint | Run `uniforge resume --json`; inspect `stale_workspace`, `modified_files`, `deleted_files`, then resume from `resume_from_step`. |
| 11 | **Dependency DAG Failure** | `check_dependency_dag()` `passed == False` | Run `uniforge doctor` / AST check to pinpoint offending cross-package import edge and restore Option B boundary. |
| 12 | **Protected DB Integrity Warning** | SHA-256 mismatch on `~/.unicortex/brain_memory.db` or `.unigov/state.db` | Stop all mutations immediately; do NOT auto-restore; escalate to Founder with diff & process logs. |

---

## 2. Decision Papers
- **External KMS / OS Keyring Readiness:** `ExternalKmsKeyProvider` fail-closed interface is verified. Remain on `LocalFileKeyProvider` (`0o700`/`0o600` on POSIX `ext4`) for single-host pilot; provision external KMS only upon Founder approval for multi-host/unattended prod.
- **Global Intelligence Privacy Readiness:** Remains **DISABLED** (`authorized=False`, `min_contributors >= 3`). Enabling sharing is strictly out of Phase 9 scope.
- **Single-Host Operational Limitations:** No network listener, no cross-host replication, local keys must stay on POSIX filesystem (`ext4`, not NTFS/exFAT `/media/...`).
- **Backup Retention Recommendation:** Daily `backup_database()` (`~0.4 MB` per pilot DB) with 7-day rolling retention + weekly verified disposable `restore_database()` drill.
