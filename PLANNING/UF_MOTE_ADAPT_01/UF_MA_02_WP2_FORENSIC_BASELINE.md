# `UF-MA-02` — WP-2 Forensic Baseline (Phase 0)

- **Campaign:** `UF-MOTE-ADAPT-01` | **Workstream:** `UF-MA-02` / `WP-2`
- **Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb`
- **Baseline Test Run:** `/home/uniai/.local/venv314/bin/pytest tests/test_uf_ma_02_wp1_proposals.py packages/uniskill/tests/contracts/ -v` -> **`33 passed, 0 failed, 0 skipped`** (`exit 0`, `1.35s`).

## Inspected Reusable Infrastructure
1. **`packages/uniskill/src/uniskill/learning_lifecycle.py` (WP-1):** `LearningProposalLedger`, `LearningProposal`, `VerificationEvidenceBinding`, `skill_learning_proposals`, `skill_proposal_verifications`, `skill_learning_schema_version` (`version=1`).
2. **`packages/univerify/src/univerify/artifact_verifier.py` (UF-MA-04):** `verify_execution_artifacts()`, `recheck_artifact_bundle()`, `TrustedTaskExpectationSpec`, `TrustedExecutionContext`, `ArtifactVerificationBundle`.
3. **`packages/unigov/src/unigov/governance_approvals.py` (UF-MA-01):** `evaluate_governance_approval()`, `governance_human_approvals`, `audit_logs`.
   - **Gap Identified for WP-2 DB Cross-Check:** `evaluate_governance_approval(..., require_human_approval=False)` currently returns a `POLICY_ALLOWED` dict without persisting a row in `.unigov/state.db`. WP-2 needs an authoritative `.unigov/state.db` record (`governance_policy_decisions`) so `SkillEvolutionEngine` can cross-check `governance_decision_id` against SQLite for permitted non-human-gated promotions while keeping human-gated promotions strictly in `AUTHORIZATION_PENDING`.
4. **`packages/uniskill/src/uniskill/evolution.py`:** Currently stores `_published_versions`, `_active_version`, `_revoked` only in RAM dicts and does not write canonical skill files, snapshots, promotion journals, or invoke `UniVerify`.
5. **Protected State:** All `18` pre-existing modified files, `3` untracked directories, `UF-MA-01`, `UF-MA-04`, and `WP-1` files are intact. `WP-3` direct-write paths (`learner.py`, `cli.py`, `executor.py`, `sentinel.py`, `forge.py`, `upgrader.py`, `elevate.py`) are untouched and remain out of WP-2 scope.
