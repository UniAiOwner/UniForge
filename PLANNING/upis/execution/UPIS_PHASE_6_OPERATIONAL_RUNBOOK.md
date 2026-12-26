# UPIS Phase 6 Operational Runbook

**Protocol:** UADP v1.0  
**Warning:** Never store private keys, signing secrets, or API credentials inside Git-tracked files.

---

## 1. Initial Setup & Project Registration
```bash
uniforge upis register <project_id> /path/to/repo --storage .uniforge --json
uniforge upis doctor <project_id> --storage .uniforge --json
```

## 2. Key Configuration (Local Key Provider)
1. Provision per-module secret files into a private directory (`chmod 700 keys/`):
   ```bash
   chmod 600 keys/uniwatch.key keys/univerify.key keys/uniexec.key
   ```
2. Load keys via `LocalFileKeyProvider(keys_dir).load_hmac_key_file(...)` (enforces non-symlink `O_NOFOLLOW` and mode `<= 0600`).
3. Rotate keys by issuing a new `key_id` before revoking the prior `key_id` via `EventSecurityProcessor.revoke_key(old_key_id)`.
4. **Production Deployment Note:** Before multi-host unattended deployment, bind `EventKeyProvider` to an external OS keyring or KMS/HSM asymmetric `Ed25519` trust store.

## 3. Daily Intelligence & Governance Workflows
- **Impact Analysis:** `uniforge upis impact <project_id> entity <EntityName> --storage .uniforge --json`
- **Dry-Run Architecture Simulation (`persistent_mutation=false`):** `uniforge upis simulate <project_id> '{"proposed_dependencies":[...]}' --storage .uniforge --json`
- **Requirement Traceability:** `uniforge upis trace <project_id> --project-root /path/to/repo --storage .uniforge --json`
- **Context Recall:** `uniforge upis context recall <project_id> "<query>" --storage .uniforge --json`
- **Human Proposal Review & Integration:**
  1. `uniforge upis proposal list <project_id> --status PENDING_APPROVAL --storage .uniforge --json`
  2. `uniforge upis proposal show <project_id> <proposal_id> --storage .uniforge --json`
  3. `uniforge upis proposal validate <project_id> <proposal_id> --storage .uniforge --json`
  4. `uniforge upis proposal approve <project_id> <proposal_id> --actor-id <human_id> --actor-type founder --rationale "..." --yes --storage .uniforge --json`
  5. `uniforge upis proposal integrate <project_id> <proposal_id> --project-root /path/to/repo --yes --storage .uniforge --json`

## 4. Global Intelligence Layer Opt-In & Withdrawal
- Cross-project aggregation is **deny-by-default**.
- Explicit founder opt-in via `ProjectRegistry.get_global_intelligence().authorize_project_sharing(...)`.
- Immediate withdrawal and threshold re-evaluation via `withdraw_project_sharing(...)`.

## 5. Event Recovery, Backup & Shutdown
- **Event Failures / Dead Letters:** Query `upis_event_log` where `processing_status IN ('RETRY_PENDING', 'PROCESSING_FAILED', 'INVALID_SIGNATURE')` (or run `uniforge upis doctor <project_id>`). Never silently discard failed events.
- **Database Backup / Restore:** Use `unimemory.db.backup_database(src_db, backup_path)` (`sqlite3.backup` + `PRAGMA quick_check`) before maintenance.
- **Global DB Outage:** Per-project DBs remain 100% operational even if `global_intelligence.db` is offline; `doctor` reports `global_intelligence.status == 'UNAVAILABLE'`.
- **Safe Shutdown:** Close `UniMemoryEngine` (`eng.close()`) cleanly so SQLite WAL checkpoints cleanly.
