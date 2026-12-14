# `UF-MA-02` — WP-1 Implementation Report

- **Workstream:** `UF-MA-02` / `WP-1` (Canonical Learning Proposal Infrastructure)
- **Feature Branch:** `feat/uf-mote-adapt-01-phase1`
- **UniGov State:** `UF-MA-02` (`IN_PROGRESS`) | `UF-MA-03` (`BLOCKED`)
- **WP-2 / WP-3 / WP-4 Status:** **NOT STARTED (Locked)**

---

## 1. Source Files Created (Strictly WP-1 Scope)
- **`packages/uniskill/src/uniskill/learning_lifecycle.py`:**
  - Models: `LearningProposalStatus`, `LearningClassification`, `EpisodeObservationRef` (`UF-MA-03` boundary), `VerificationEvidenceBinding` (Phase B append-only), `LearningProposal` (Phase A immutable identity), `SafetyScreeningResult`.
  - Safety & Classification: `screen_candidate_lesson()` (empty/noisy, NUL byte, malformed Markdown/YAML, untrusted provenance, deterministic secret detection, preliminary executable-instruction screening -> `SECURITY_SENSITIVE`), `_detect_conflict()` (`CONFLICTING`), `compute_content_hash()` (`DUPLICATE`).
  - Persistent Ledger: `LearningProposalLedger` backed by `.unigov/state.db` (`WAL` mode, `busy_timeout=5000`, `BEGIN IMMEDIATE`, `FOREIGN KEY` enforcement).
  - Fail-Closed Guards: `transition_status()` rejects `APPROVED`/`PROMOTED` from caller-supplied approvers or `UniMemory`-only observations.
- **`tests/test_uf_ma_02_wp1_proposals.py`:**
  - All 15 mandatory WP-1 acceptance tests.

## 2. Additive Schema Migration
- `skill_learning_schema_version` (`version=1`)
- `skill_learning_proposals` (Phase A immutable proposal identity + `idx_slp_skill_hash`)
- `skill_proposal_verifications` (Phase B append-only verification binding + `idx_spv_proposal`)

## 3. Out-of-Scope Boundaries Respected
Zero modifications to `evolution.py`, `learner.py`, `cli.py`, `executor.py`, `sentinel.py`, `forge.py`, `upgrader.py`, `elevate.py`, `reflexive_learner.py`, or `governance_approvals.py`.
