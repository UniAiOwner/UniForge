# `UF-MA-02` — WP-2 Security Review

## Threats Mitigated & Verified in WP-2
1. **Candidate Tampering / TOCTOU:** `recheck_artifact_bundle()` + staged byte re-hash immediately before `os.replace()` + post-replace canonical digest verification.
2. **In-Memory Object / Flag Spoofing:** `verify_governance_decision_in_db()` cross-checks `governance_decision_id`, `operation_id`, `scope_hash`, `producer_id`, and `revoked_at` directly against `.unigov/state.db`. Phase B bindings are loaded from `skill_proposal_verifications` and matched against the 5-tuple.
3. **Human-Gated Promotion Bypass:** `require_human_approval=True` unconditionally returns `AUTHORIZATION_PENDING` until an authenticated human principal mechanism is independently established.
4. **Path Traversal & Symlink Escape:** `_confine_skill_dir()` rejects `/`, `\`, `..`, NUL bytes, and symlinks resolving outside `canonical_root`.
5. **SQLite / Filesystem Crash Divergence:** `skill_promotion_journal` + deterministic `reconcile_incomplete_promotions()` + `PROMOTION_INCONSISTENT` quarantine.
6. **External Sync Confusion:** `skill_env_sync_status` tracks `SYNC_FAILED`/`SYNC_PARTIAL` separately from canonical `PROMOTED`.

## Residual Limitations (Explicitly Preserved)
1. **Human Principal Authentication:** Still absent; human-gated promotions fail closed in `AUTHORIZATION_PENDING`.
2. **Direct-Write Bypasses (`WP-3` Scope):** `learner.py`, `cli.py:277`, `executor.py:1505`, `sentinel.py:495`, `forge.py`, `upgrader.py`, `elevate.py` are not yet refactored (`WP-3` is locked awaiting Founder review).
3. **In-Process DB Trust:** If a malicious in-process caller has raw write access to `.unigov/state.db`, SQLite itself does not enforce OS-level per-table ACLs.
