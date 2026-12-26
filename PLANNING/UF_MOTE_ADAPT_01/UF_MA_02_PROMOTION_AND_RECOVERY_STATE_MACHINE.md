# `UF-MA-02` — Promotion & Recovery State Machine (V1.1)

## 1. Proposal & Canonical Promotion States
```
OBSERVED -> PROPOSED -> CLASSIFIED -> VERIFICATION_PENDING -> VERIFIED
         -> AUTHORIZATION_PENDING -> APPROVED -> PROMOTED -> ROLLED_BACK
                 \-> REJECTED (from PROPOSED / VERIFICATION_PENDING / AUTHORIZATION_PENDING / TOCTOU_FAIL)
```

## 2. Separate Cross-Environment Sync States
```
PROMOTED (canonical skill store updated atomically)
   └─> SYNC_PENDING -> SYNCED (all target envs match canonical digest)
                    ├─> SYNC_PARTIAL (some envs synced, >=1 SYNC_FAILED -> queued for retry)
                    └─> SYNC_FAILED (all target envs failed -> canonical PROMOTED intact)
```

## 3. Canonical Promotion Transaction & Crash Recovery
1. **Lock:** `BEGIN IMMEDIATE` in `.unigov/state.db`.
2. **Snapshot:** Copy current canonical `<skill>/references/LESSONS_LEARNED.md` (if present) into `<skill>/.versions/<baseline_version>/` with SHA-256 manifest.
3. **TOCTOU & Digest Check:** Call `recheck_artifact_bundle()`; assert promoted candidate bytes SHA-256 == `proposal.candidate_digest`. Abort and `ROLLBACK` DB transaction on mismatch.
4. **Atomic Canonical Write:** Write to sibling temp file `<skill>/references/.LESSONS_LEARNED.md.tmp.<proposal_id>`, `fsync`, and `os.replace()` onto `<skill>/references/LESSONS_LEARNED.md`.
5. **Commit:** Mark proposal `PROMOTED`, record `skill_version_history` & `audit_logs`, commit SQLite transaction.
6. **Failure Recovery:** If step 4 or 5 fails (e.g. disk full or crash), temp file is removed/ignored, canonical file remains at `<baseline_version>`, and proposal stays `APPROVED` (retryable) or transitions to `REJECTED` on corruption.
7. **Rollback (`ROLLED_BACK`):** Restores `<skill>/.versions/<previous_version>/` via atomic `os.replace()`, updates active version pointer, appends `ROLLBACK` audit event, and queues external env reconciliation.
