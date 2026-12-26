# `UF-MA-02` — WP-1 Security Review

- **Branch:** `feat/uf-mote-adapt-01-phase1`
- **WP-1 Verdict:** **`VERIFIED`** (within WP-1 proposal-infrastructure scope)

## Security Controls Verified in WP-1
1. **No Auto-Promotion:** Proposal creation ends at `CLASSIFIED`; `attach_verification_binding` transitions at most to `AUTHORIZATION_PENDING`.
2. **No Unauthenticated `APPROVED` / `PROMOTED`:** `transition_status()` explicitly rejects `APPROVED`/`PROMOTED` from caller-supplied `claimed_human_approver` or `UniMemory`-only observations.
3. **Immutable Phase A + Append-Only Phase B:** `candidate_digest` is checked before attaching verification bindings; new verification attempts append rows rather than mutating prior evidence.
4. **Multi-Layer Screening:** Rejects empty/short/NUL/malformed inputs, detects common secret/token/private-key patterns, validates trusted `source_component` + non-empty `source_observation_ids`, and quarantines executable snippets as `SECURITY_SENSITIVE`.

## Remaining Security Limitations (Deferred to WP-2/3/4)
1. **Direct-Write Bypasses Still Active in Runtime:** `learner.py`, `cli.py:277`, `executor.py:1505`, and `sentinel.py:495` are **not** refactored yet (locked in `WP-3`).
2. **Promotion & Crash Recovery Not Yet Wired:** `SkillEvolutionEngine` and `skill_promotion_journal` (`UF_MA_02_PROMOTION_RECOVERY_PROTOCOL_V1_2.md`) belong to `WP-2`.
3. **Human Identity Authentication:** Remains a documented dependency; human-gated promotions fail closed in `AUTHORIZATION_PENDING`.
