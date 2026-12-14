# `UF-MA-02` — WP-2 Crash Recovery Certification

## Deterministic Recovery Policy Verified
1. **Crash Before `os.replace()` (`BEFORE_REPLACE`):** Fresh `DurablePromotionEngine` detects `SNAPSHOT_READY` with canonical file at `baseline_digest`, restores/verifies baseline, marks journal `RECOVERED_ROLLED_BACK`.
2. **Crash Immediately After `os.replace()` (`AFTER_REPLACE_BEFORE_JOURNAL`):** Fresh `DurablePromotionEngine` detects `actual_digest == candidate_digest`, verifies intact baseline snapshot + valid Phase A proposal + valid Phase B verification binding + valid UniGov DB decision, completes `skill_version_history`, marks proposal `PROMOTED`, and marks journal `RECOVERED_COMPLETED`.
3. **Crash Before DB Commit with Corrupt Snapshot/Unknown Disk State (`BEFORE_DB_COMMIT`):** Fresh `DurablePromotionEngine` detects `snap_ok=False`, quarantines skill in `skill_quarantine_state` (`PROMOTION_INCONSISTENT`), marks journal `ABORTED`, and blocks all subsequent promotions for that skill.
4. **Recovery Idempotency:** Repeated calls to `reconcile_incomplete_promotions()` return `recovered_count=0` with zero duplicate version rows or reopened terminal journal entries.
