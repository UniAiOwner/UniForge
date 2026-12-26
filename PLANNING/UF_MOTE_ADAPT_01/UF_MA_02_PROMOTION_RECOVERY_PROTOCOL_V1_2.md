# `UF-MA-02` — Recoverable Filesystem + SQLite Promotion Protocol V1.2 (Design for WP-2)

- **Workstream:** `UF-MA-02` (`WP-2` Design Specification; **NOT implemented in WP-1**)
- **Purpose:** Replace the false assumption of cross-resource atomicity between SQLite and `os.replace()` with a deterministic two-resource recovery journal.

---

## 1. Durable Promotion Journal Schema (`skill_promotion_journal`)
Recorded in `.unigov/state.db` **before** any filesystem mutation:
- `promotion_transaction_id TEXT PRIMARY KEY`
- `proposal_id TEXT NOT NULL`
- `skill_id TEXT NOT NULL`
- `baseline_version TEXT NOT NULL`
- `baseline_digest TEXT NOT NULL` (SHA-256 of canonical file before promotion)
- `candidate_digest TEXT NOT NULL` (SHA-256 of verified candidate bytes)
- `transaction_state TEXT NOT NULL` (`INTENT_RECORDED`, `SNAPSHOT_READY`, `FS_REPLACED`, `DB_COMMITTED`, `RECOVERED_ROLLED_BACK`, `RECOVERED_COMPLETED`, `ABORTED`)
- `intent_timestamp TEXT NOT NULL`
- `filesystem_operation_status TEXT NOT NULL` (`PENDING`, `REPLACED`, `REVERTED`, `FAILED`)
- `database_commit_status TEXT NOT NULL` (`PENDING`, `COMMITTED`, `ROLLED_BACK`)

---

## 2. Deterministic Startup Recovery Reconciliation

On startup (or before any new promotion on `skill_id`), `reconcile_incomplete_promotions()` inspects any journal row where `transaction_state NOT IN ('DB_COMMITTED', 'RECOVERED_COMPLETED', 'RECOVERED_ROLLED_BACK', 'ABORTED')`, computes the actual SHA-256 of the canonical file on disk (`actual_digest`), and reconciles deterministically:

| Crash Point | Journal State | Actual Disk Digest | Recovery Action |
| :--- | :--- | :--- | :--- |
| 1. Before `os.replace()` | `INTENT_RECORDED` / `SNAPSHOT_READY` | `== baseline_digest` | Mark `ABORTED` (`filesystem_operation_status=PENDING`, `database_commit_status=ROLLED_BACK`); proposal remains `APPROVED` |
| 2. Immediately after `os.replace()` (before SQLite commit) | `SNAPSHOT_READY` (`FS_REPLACED` not yet logged) or `FS_REPLACED` | `== candidate_digest` | Either (a) complete DB commit (`RECOVERED_COMPLETED`, proposal -> `PROMOTED`) if snapshot & candidate digest match, OR (b) restore snapshot (`RECOVERED_ROLLED_BACK`) if policy requires clean abort; **never** leave `APPROVED` silently out of sync with disk |
| 3. Before SQLite commit with corrupted/unknown disk file | `SNAPSHOT_READY` / `FS_REPLACED` | Neither `baseline_digest` nor `candidate_digest` | Restore from `<skill>/.versions/<baseline_version>/` snapshot via `os.replace()`, verify `actual_digest == baseline_digest`, mark `RECOVERED_ROLLED_BACK` |
| 4. Immediately after SQLite commit (`DB_COMMITTED`) | `DB_COMMITTED` | `== candidate_digest` | Already consistent; no action |
| 5. Crash during recovery itself | Any non-terminal state | Re-evaluated idempotently | Every recovery step is idempotent based on `(journal_state, snapshot_digest, actual_disk_digest)` |

*Note: Crash-injection tests at all 5 boundaries will be executed in `WP-2` once `WP-2` is authorized.*
