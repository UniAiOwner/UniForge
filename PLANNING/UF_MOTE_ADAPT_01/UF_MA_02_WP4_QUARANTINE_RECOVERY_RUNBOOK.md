# UF-MA-02 WP-4C — Quarantine, Recovery & Reconciliation Operational Runbook

**Authorization ID:** `UF-MA-02-WP4-IMPL-AUTH-01`  
**Campaign:** `UF-MOTE-ADAPT-01`  
**Scope:** Read-only inspection, `reconcile_incomplete_promotions()` crash recovery, Sentinel `drift_alerts` triage, and governed rollback.

---

## 1. Read-Only Lifecycle Inspection (Zero Mutation)

Before performing any recovery action, inspect the current lifecycle state using the read-only CLI (opens `.unigov/state.db` with `?mode=ro`):
```bash
uniskill lifecycle-audit --state-db .unigov/state.db --json
# Filter to a single skill:
uniskill lifecycle-audit --state-db .unigov/state.db --skill <skill_id> --json
```
Inspect:
- `skill_learning_proposals`: proposals stuck in `VERIFICATION_PENDING` or `AUTHORIZATION_PENDING`.
- `skill_promotion_journal`: incomplete transactions (`INTENT_RECORDED`, `SNAPSHOT_READY`, `FS_REPLACED` without `DB_COMMITTED`).
- `skill_quarantine_state`: quarantined skills blocked from further promotion.
- `skill_env_sync_status`: environments in `SYNC_FAILED` or `SYNC_PARTIAL`.

## 2. Crash Recovery (`reconcile_incomplete_promotions`)

When a promotion process crashes mid-flight between SQLite and filesystem `os.replace()`:
```python
from pathlib import Path
from uniskill.promotion_engine import DurablePromotionEngine

engine = DurablePromotionEngine(Path(".unigov/state.db"), Path("<canonical_skills_root>"))
recovery = engine.reconcile_incomplete_promotions()
print(recovery)
```
- `INTENT_RECORDED` / `SNAPSHOT_READY` -> deterministically rolled back (`RECOVERED_ROLLED_BACK`).
- `FS_REPLACED` with valid candidate digest -> completed forward (`RECOVERED_COMPLETED`) or rolled back to baseline snapshot.
- Inconsistent / corrupt snapshot -> skill is placed in `skill_quarantine_state` (`quarantined_skills`) and further promotions fail closed until operator triage.

## 3. Sentinel `drift_alerts` Triage

`SkillsCatalogSentinelHandler` (`packages/unigov/src/unigov/sentinel.py`) is **alert-only** and records manual `SKILL.md` edits (`MODIFIED`, `CREATED`, `DELETED`) in `handler.drift_alerts` (`auto_synced=False`).
- **Rule:** Never run unapproved bulk sync after a manual drift alert. Either revert unauthorized edits in Git or submit a governed WP-1/WP-2 proposal + explicit `uniskill sync --skill <id> --decision-id <id>`.

## 4. Governed Rollback

To restore a previously verified snapshot while preserving full version history:
```python
res = engine.rollback_version(skill_id="<skill_id>", target_version="<version>", actor_id="operator")
```
Verify canonical `LESSONS_LEARNED.md` digest and then run a governed `request_environment_sync()` if target environments must match.
