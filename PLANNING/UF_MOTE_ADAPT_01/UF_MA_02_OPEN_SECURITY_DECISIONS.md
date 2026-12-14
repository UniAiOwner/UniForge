# `UF-MA-02` — Open Security Decisions & Unresolved Dependencies (V1.1)

## 1. Human Identity Authentication (Blocking for Unattended Human-Gated Promotion)
- **Current State:** `unigov/governance_approvals.py` (`UF-MA-01`) validates role names and rejects machine actor IDs, but trusts caller-supplied `approver_id` and `approver_role` strings. `ProceduralMemoryManager.sign_approval_credential()` (`packages/unimemory/src/unimemory/procedural.py:29-41`) demonstrates an HMAC-SHA256 signature pattern, but still relies on a local shared secret and does not itself authenticate a human session.
- **Unresolved Decision:** Should `UF-MA-02` (a) keep human-gated promotions strictly in `AUTHORIZATION_PENDING` until an explicit interactive CLI/founder-signed approval command is run, or (b) authorize a dedicated principal-authentication / hardware-key signing sub-task before enabling `APPROVED -> PROMOTED` in live workflows?
- **Safe Default in V1.1:** Fail closed — `AUTHORIZATION_PENDING` cannot transition to `APPROVED` without an authentic, non-machine approval record, and caller-supplied strings are never claimed as cryptographic human identity proof.

## 2. Trusted Evidence Provenance Authenticity
- **Current State:** `TrustedExecutionContext.producer_id`, `TrustedTaskExpectationSpec.trust_source`, and `TestExemptionPolicy.policy_authorized` (`UF-MA-04`) are validated against allowlists/booleans. A malicious in-process Python caller could instantiate those Pydantic models with allowlisted strings.
- **Required Decision for `WP-2`:** Should `SkillEvolutionEngine` require `governance_decision_id` on `TestExemptionPolicy` and `LearningProposal` to be cross-verified directly against `.unigov/state.db` (`governance_human_approvals` / `verification_runs`) rather than trusting in-memory Pydantic flags alone?
- **Recommendation:** Yes — `WP-2` should cross-check `.unigov/state.db` directly for `governance_decision_id` and `verification_id`.

## 3. `sentinel.py:495` Policy
- **Unresolved Decision:** When `sentinel.py` detects a manual edit to `SKILL.md`, should it (a) alert only ("Unpromoted edit detected; run governed promotion/sync"), or (b) allow explicit administrative sync only when a valid canonical manifest/checksum exists?
- **Safe Default in V1.1:** Alert-only (`OBSERVED` / drift warning), never silent multi-environment sync.

## 4. `UF-MA-03` Persistence Coupling
- `UF-MA-02` consumes `EpisodeObservationRef(episode_id, error_category, failure_signature, source_component)` and stays decoupled from `UF-MA-03` (`BLOCKED` until Founder unlocks it).
