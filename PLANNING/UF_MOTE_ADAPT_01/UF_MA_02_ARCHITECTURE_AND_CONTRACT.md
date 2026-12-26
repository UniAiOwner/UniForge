# `UF-MA-02` — Unified Learning Lifecycle: Architecture & Contract Specification (Stage B)

- **Workstream:** `UF-MA-02` (`P1` — Unified Learning Lifecycle)
- **Stage:** Stage B — Architecture & Contract Design (**Implementation NOT yet authorized**)
- **Feature Branch:** `feat/uf-mote-adapt-01-phase1`

---

## 1. Target Architecture & Component Responsibility Matrix

| Component | Authoritative Responsibility | Strictly Prohibited |
| :--- | :--- | :--- |
| **`ReflexiveLearner`** | Observes failures, clusters patterns, emits candidate observations | Direct promotion to trusted skill files |
| **`UniMemory`** | Stores/retrieves episodic experiences with provenance & failure signatures | Acting as verification or approval authority |
| **`UniSkill` (`learner.py` + `evolution.py`)** | Candidate extraction, proposal registry, classification, `SkillEvolutionEngine` promotion, transactional write, versioned rollback | Bypassing `UniVerify` or `UniGov` |
| **`UniVerify` (`artifact_verifier.py`)** | Artifact SHA-256 verification, `InvariantGuard` on candidate content, test evidence, promotion-time `recheck_artifact_bundle()` | Granting governance approval |
| **`UniGov` (`governance_approvals.py`)** | Policy evaluation, human approval registry, `audit_logs` | Fabricating human approval |
| **`UniForge` (`executor.py` / `skill_runtime.py`)** | Orchestrating proposal submission from execution outcomes | Direct `LESSONS_LEARNED.md` writes |

---

## 2. Canonical Learning Lifecycle & State Transition Table

`OBSERVED -> CANDIDATE_EXTRACTION -> PROPOSED -> CLASSIFIED -> VERIFICATION_PENDING -> VERIFIED -> AUTHORIZATION_PENDING -> APPROVED -> PROMOTED` (plus `REJECTED` and `ROLLED_BACK`).

| From State | To State | Required Guard / Evidence | Failure Semantics |
| :--- | :--- | :--- | :--- |
| `OBSERVED` | `PROPOSED` | Non-empty provenance (`source_component`, `source_ids`), content safety pre-screen (no secrets/empty/malicious payload) | `REJECTED` on invalid/noisy/malicious input |
| `PROPOSED` | `CLASSIFIED` | Deterministic classification (`INFORMATIONAL`, `CANDIDATE_LESSON`, `OPERATIONAL_INSTRUCTION`, `SECURITY_SENSITIVE`, `WORKAROUND`, `DUPLICATE`, `CONFLICTING`) | Duplicate/conflicting held or linked |
| `CLASSIFIED` | `VERIFICATION_PENDING` | Candidate staged in isolated candidate area (NOT `LESSONS_LEARNED.md`) with SHA-256 digest | Fails closed if staging fails |
| `VERIFICATION_PENDING` | `VERIFIED` | `verify_execution_artifacts()` returns `ArtifactVerificationVerdict.VERIFIED` bound to candidate digest | `REJECTED` on `FAILED`; stays pending on `INCOMPLETE` |
| `VERIFIED` | `AUTHORIZATION_PENDING` | `LiveUniGovPort.request_skill_approval()` creates/evaluates request bound to `(proposal_id, candidate_digest, verification_id)` | Fails closed on DB error |
| `AUTHORIZATION_PENDING` | `APPROVED` | `GovernanceApprovalDecision.is_valid()` (and `is_human_approval_authentic()` when human approval required) | Stays `AUTHORIZATION_PENDING` if pending; `REJECTED` if denied/revoked/expired |
| `APPROVED` | `PROMOTED` | `recheck_artifact_bundle()` passes (zero TOCTOU mutation) + transactional staged write + previous version snapshot saved + version incremented | Aborts cleanly with zero partial writes on TOCTOU or I/O failure |
| `PROMOTED` | `ROLLED_BACK` | Valid target previous version + audit event recorded | Preserves full history |

---

## 3. Core Contracts

### 3.1 `LearningProposal` (`packages/uniskill/src/uniskill/learning_lifecycle.py` or `evolution.py`)
- `proposal_id: str`
- `source_observation_ids: List[str]` (episode IDs from `ReflexiveLearner` / `UniMemory` / `dev_logs.txt` hash)
- `source_component: str` (`"uniskill.cli"`, `"unigov.executor"`, `"reflexive_learner"`, `"unimemory"`)
- `source_execution_id: Optional[str]`
- `skill_id: str`
- `baseline_version: str`
- `target_version: str`
- `candidate_lesson: str`
- `candidate_artifact_path: Optional[str]` (staged candidate path, never trusted `LESSONS_LEARNED.md`)
- `candidate_digest: str` (SHA-256 of candidate content)
- `classification: LearningClassification`
- `risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]`
- `verification_id: Optional[str]`
- `verification_bundle_digest: Optional[str]`
- `governance_decision_id: Optional[str]`
- `approval_request_id: Optional[str]`
- `status: LearningProposalStatus`
- `created_at: str`
- `content_hash: str` (for deterministic duplicate detection)

### 3.2 Deterministic Classification & Safety Guard
- Rejects/quarantines: empty/noisy entries, embedded secrets/API keys, unsafe executable/shell injection patterns (`eval(`, `exec(`, `rm -rf`, `curl | sh`), and ungrounded entries.
- Detects duplicates via `content_hash` against existing proposals and existing trusted `LESSONS_LEARNED.md` lines.
- Detects contradictions against existing trusted skill rules (`CONFLICTING` -> held for human review).

### 3.3 Promotion, TOCTOU, & Transactional Write Design
1. **Staged Candidate Directory:** Candidates are written to `<skill>/.candidates/<proposal_id>/LESSONS_LEARNED.md` (isolated from trusted `<skill>/references/LESSONS_LEARNED.md`).
2. **Pre-Promotion TOCTOU Gate:** Immediately before promotion, `SkillEvolutionEngine` invokes `recheck_artifact_bundle(verification_bundle, workspace_root=...)`. If mutated (`FAILED`), promotion aborts and invalidates the proposal.
3. **Transactional Write + Rollback Snapshot:**
   - Snapshot current `<skill>/references/LESSONS_LEARNED.md` into `<skill>/.versions/<baseline_version>/` with SHA-256 manifest.
   - Write updated content to a temporary sibling file + `os.replace()` atomically.
   - Sync across environments via `sync_skill_to_all_environments()` (`_staged_atomic_sync_dir`) ONLY after `PROMOTED` succeeds.
   - On any write/sync failure, restore snapshot cleanly so zero partial trusted state remains.

---

## 4. Migration Strategy (`uniskill learn` & `unigov/executor.py`)
- **`distill_lesson_into_skill(project_root, target_skill_name=..., auto_promote=False)`:**
  - Refactored to extract candidate lesson -> screen safety/duplicates -> submit `LearningProposal` (state `PROPOSED` / `AUTHORIZATION_PENDING`).
  - **NEVER** directly appends to `references/LESSONS_LEARNED.md` or calls `sync_skill_to_all_environments()` without passing `UniVerify` + `UniGov` + `SkillEvolutionEngine`.
  - Returns explicit status (`PROPOSED`, `VERIFICATION_PENDING`, `AUTHORIZATION_PENDING`, `PROMOTED`, `REJECTED`).
- **`uniskill learn` CLI:** Prints exact proposal ID and status (e.g., `PROPOSAL CREATED (AUTHORIZATION_PENDING)`), never `"LEARNING SEALED"` unless `PROMOTED`.
- **`unigov/executor.py:1505` (`verify_and_unlock`):** Submits candidate proposal from task completion; never auto-promotes.
- **`UF-MA-03` Dependency Boundary:** Consumes `EpisodeObservationRef(episode_id, error_category, failure_signature, source_component)` without creating a competing episode database.

---

## 5. Positive & Negative Test Matrix (12 Scenarios)
Covers all 12 scenarios from Section 6: (1) Successful end-to-end governed learning + versioning, (2) Invalid/noisy/malicious `dev_logs.txt` rejected, (3) Missing verification blocks promotion, (4) Failed verification rejects promotion, (5) Missing human approval stays `AUTHORIZATION_PENDING`, (6) Machine approval impersonation rejected, (7) Post-verification TOCTOU mutation detected & blocked, (8) Duplicate learning deduplicated deterministically, (9) Conflicting lesson held as `CONFLICTING`, (10) Rollback restores previous trusted version & preserves audit history, (11) Direct-write bypasses (`uniskill learn`, `verify_and_unlock`) prevented, (12) `UniMemory`-only episode recording does not promote any skill.
