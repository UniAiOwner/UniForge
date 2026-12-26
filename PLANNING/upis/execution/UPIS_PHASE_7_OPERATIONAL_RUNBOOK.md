# UPIS Phase 7 Operational Runbook

**Protocol:** UADP v1.0  
**Scope:** Local single-host operations, read-only diagnostics, key rotation & revocation, dead-letter triage, and SQLite WAL backup/restore.

---

## 1. Read-Only Health Checks (`upis doctor`)
Run diagnostics without mutating any project DB, registry DB, WAL/SHM sidecars, `.unigov/state.db`, or global brain DB:
```bash
uniforge upis doctor <project_id> --storage .uniforge --verbose --json
```
- **Healthy Exit Code:** `0` (`healthy: true`, `read_only: true`, `um_pie_isolation.isolated: true`, `database.integrity_ok: true`).
- **Degraded / Missing Exit Code:** `1` (DB integrity failure or foreign scope contamination) or `2` (unregistered project / invalid ID).
- **Key Security & Global Checks:** Verify `checks.key_security.external_kms_status` and `checks.global_intelligence.project_sharing_authorized` (expected `false` unless explicitly opted in by Founder).

## 2. Key Lifecycle & Emergency Revocation
- **Normal Key Rotation (`InMemoryKeyProvider` / `LocalFileKeyProvider`):**
  1. Provision new key in `CREATED` state (`0o600` regular non-symlink file on disk).
  2. Call `begin_rotation(old_key_id, new_key_id)` — promotes new key to `ACTIVE` and moves old key to `ROTATION_PENDING` (overlap window).
  3. Drain in-flight messages on `UniBus`, then call `complete_rotation(old_key_id)` to retire old key to `ROTATED`.
- **Emergency Key Compromise:**
  1. Call `EventSecurityProcessor.revoke_key(key_id, reason="...", revoked_by="founder")` (writes durable record to `upis_event_key_revocations`) and update provider state to `REVOKED`.
  2. Subsequent events or replays signed with `key_id` fail closed immediately with `INVALID_SIGNATURE` (`KEY_REVOKED`).

## 3. Dead-Letter Inspection & Safe Replay
1. Inspect dead-letter stats via `upis doctor <project_id> --verbose --json` (`checks.events.retry_pending`, `processing_failed`, `dead_letter_total`, `oldest_pending_age_seconds`).
2. Programmatically inspect failed rows via `EventSecurityProcessor.inspect_failed_events(project_id=...)`.
3. Resolve root cause (e.g., restore KMS connectivity), then call `EventSecurityProcessor.safe_replay_event(event_id)` for `RETRY_PENDING` / `PROCESSING_FAILED` items only. Never attempt to bypass signature or revocation gates.

## 4. Backup & Disaster Recovery Procedure
- **Create Consistent Online Backup:**
  ```python
  from pathlib import Path
  from unimemory.db import backup_database
  backup_database(Path(".uniforge/projects/<project_id>/intelligence.db"), Path("backups/intelligence.db.bak"))
  ```
- **Restore to Verified Target:**
  ```python
  from pathlib import Path
  from unimemory.db import restore_database
  restore_database(Path("backups/intelligence.db.bak"), Path(".uniforge/projects/<project_id>/intelligence.db"))
  ```
  *Note:* Stop active writers on the target project DB before swapping in the restored database.

## 5. Escalation & Pre-Production Gates
- **External KMS Selection:** Remains `UNPROVISIONED` until Founder configures and authorizes a production KMS / OS keyring backend.
- **Global Intelligence Sharing:** Remains disabled (`authorized = 0`) until Founder explicitly authorizes opt-in per project.
- **Root Dependency Cycle (`uniexec <-> univerify`):** See `UPIS_PHASE_7_DEPENDENCY_CYCLE_DECISION.md` (Option B recommended; awaiting Founder approval before refactoring `uniexec`/`univerify`).
