# `UF-MOTE-ADAPT-01` — Phase 1 Master Implementation Plan (Core Trust & Learning Infrastructure)

- **Campaign:** `UF-MOTE-ADAPT-01`
- **Phase:** Phase 1 — Governed Learning & Trust Integrity (`UF-MA-01` through `UF-MA-04`)
- **Authorization:** Founder Approved — Conditional Execution (Stage-Gated)
- **Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`
- **Baseline Branch / Commit:** `master @ e28efcb` (ahead of audited GitHub `v2/master @ 528eba5` by 2 UI Designer commits)
- **Active Feature Branch:** `feat/uf-mote-adapt-01-phase1`
- **Working-Tree Protection:** `18` pre-existing modified files and `3` untracked directories preserved untouched; zero destructive Git operations permitted.
- **Core Architectural Principle:** *No observation becomes trusted knowledge merely because an agent generated it.* Every learning candidate must pass artifact-bound verification, policy evaluation, genuine human approval (when required), and versioned promotion with rollback capability.

---

## 1. Execution Sequence & Gate Architecture

Phase 1 strictly enforces sequential gating across four workstreams so that trust boundaries and verification foundations exist before learning promotion is unified:

| Order | Workstream | Priority | Core Objective | Gate Dependency |
| :---: | :--- | :---: | :--- | :--- |
| 1 | **`UF-MA-01`** | `P0` | Governance Approval Integrity (eliminate synthetic human approval) | **Gate A** (blocks `UF-MA-04`) |
| 2 | **`UF-MA-04`** | `P1` | Artifact-Bound Verification (bind verification to digests & test evidence) | **Gate B** (blocks `UF-MA-02`) |
| 3 | **`UF-MA-02`** | `P1` | Unified Learning Lifecycle (route `uniskill learn`, `verify_and_unlock`, `ReflexiveLearner` through `SkillEvolutionEngine` + `UniVerify` + `UniGov`) | **Gate C** (blocks Phase 1 integration closure) |
| 4 | **`UF-MA-03`** | `P1` | Durable Reflection Persistence (SQLite-backed `ReflexiveLearner` episodes with recovery, dedup, concurrency & migration) | **Gate D** (independent prep allowed after schema contract; blocks **Gate E**) |

**Final Integration Gate (Gate E):** End-to-end demonstration of:
`Observation -> Learning Proposal -> Artifact Verification -> Genuine Human Approval -> Skill Promotion -> Durable Recording -> Versioned Rollback`
plus negative-path rejection (missing approval, missing/tampered artifact, failed tests, noisy/malicious lesson, persistence failure).

---

## 2. Workstream Specifications

### 2.1 `UF-MA-01` — Governance Approval Integrity (`P0`, Status: `VERIFIED`)
- **Gap Reproduced:** `LiveUniGovPort.request_skill_approval()` (`src/uniforge/skill_runtime.py:51-57`) returned `approved=True, human_approved=True, approver_id="unigov-policy-engine"` without any human decision.
- **Architectural Separation:**
  - `PolicyAuthorizationStatus`: `POLICY_ALLOWED`, `POLICY_DENIED`, `POLICY_REQUIRES_HUMAN_APPROVAL`.
  - `HumanApprovalStatus`: `NOT_REQUIRED`, `PENDING_APPROVAL`, `HUMAN_APPROVED`, `HUMAN_REJECTED`, `APPROVAL_EXPIRED`, `APPROVAL_REVOKED`.
- **Target Files:**
  - `packages/uniskill/src/uniskill/contracts/lifecycle.py` — Extend `GovernanceApprovalDecision` backward-compatibly with provenance fields and `is_human_approval_authentic()`.
  - `packages/unigov/src/unigov/governance_approvals.py` — Persistent `governance_human_approvals` table in `.unigov/state.db` + `audit_logs` integration (`create_approval_request`, `record_human_decision`, `revoke_approval`, `evaluate_governance_approval`).
  - `src/uniforge/skill_runtime.py` — Refactor `LiveUniGovPort` to query `.unigov/state.db` and fail closed (`PENDING_APPROVAL`) when human approval is required and absent.
- **Exit Gate A:** Synthetic `human_approved=True` removed; machine actors blocked from issuing human approvals; positive, negative, expiry, revocation, scope-mismatch, and DB-failure tests pass.

---

### 2.2 `UF-MA-04` — Artifact-Bound Verification (`P1`, Next Gate: `READY`)
- **Gap Reproduced:** `LiveUniVerifyPort.verify_outcome()` (`src/uniforge/skill_runtime.py:126-153`) only checks `InvariantGuard.check_code(execution_response.stdout)`. It does not inspect changed file paths, compute SHA-256 digests from disk, detect untouched/missing/unexpected artifacts, or bind verification to actual test/build exit codes and logs.
- **Target Architecture (Extending Existing Contracts):**
  - Inspect `packages/univerify/src/univerify/` and `packages/uniskill/src/uniskill/ecosystem.py` (`VerificationResultContract`, `VerificationStatus`) before introducing models.
  - Define structured `ArtifactEvidenceRecord`: `artifact_id`, `execution_id`, `relative_path`, `operation`, `before_digest`, `after_digest`, `artifact_size`, `artifact_type`, `verification_timestamp`, `test_evidence_refs`, `provenance`, `verification_status`.
  - Define `TestExecutionEvidence`: `test_command`, `framework`, `execution_id`, `exit_code`, `passed_count`, `failed_count`, `skipped_count`, `failed_refs`, `log_ref`, `artifact_digest_ref`.
  - Distinguish explicitly: `EXPECTED`, `CHANGED`, `UNCHANGED`, `MISSING`, `DELETED`, `UNEXPECTED`, `CORRUPTED`.
- **Fail-Closed Conditions:**
  - Missing or unreadable expected artifact -> `FAILED`.
  - Required change produced `UNCHANGED` digest -> `FAILED`.
  - Digest mismatch / post-verification tampering -> `FAILED`.
  - Empty or missing test evidence (unless explicit recorded exemption) -> `FAILED` / `INCONCLUSIVE`.
  - Failed test suite (`exit_code != 0`) -> `FAILED`.
  - Verification dependency unavailable -> `FAILED` / `INCONCLUSIVE`.
- **Target Files:**
  - `packages/univerify/src/univerify/` (artifact evidence & test-bound verifier module)
  - `src/uniforge/skill_runtime.py` (`LiveUniVerifyPort`)
  - `tests/test_uf_ma_04_artifact_verification.py` & `tests/test_skill_runtime.py`
- **Exit Gate B:** All 11 required positive & negative artifact/test verification scenarios pass; `LiveUniVerifyPort` no longer passes on stdout alone.

---

### 2.3 `UF-MA-02` — Unified Learning Lifecycle (`P1`, Blocked by Gate B)
- **Gap Reproduced:** `packages/uniskill/src/uniskill/learner.py:43-103` (`distill_lesson_into_skill()`) is called live by `packages/unigov/src/unigov/executor.py:1505` (`verify_and_unlock`) and `packages/uniskill/src/uniskill/cli.py:277` (`uniskill learn`), appending `dev_logs.txt` directly to `references/LESSONS_LEARNED.md` and syncing to all environments without `SkillEvolutionEngine`, `UniVerify`, or `UniGov`.
- **Canonical Lifecycle Pipeline:**
  `OBSERVED -> CANDIDATE_EXTRACTION -> PROPOSED -> CLASSIFIED -> EVIDENCE_ATTACHED -> VERIFICATION_PENDING -> VERIFIED -> APPROVAL_PENDING -> APPROVED -> PROMOTED` (with `REJECTED` and `ROLLED_BACK` terminal/recovery states).
- **Integration Boundaries:**
  - `distill_lesson_into_skill()` & `uniskill learn`: Refactored into candidate extraction + proposal submission; prints exact proposal/verification/approval status (never claims promotion when only a proposal was created).
  - `unigov/executor.py:1505` (`verify_and_unlock`): Routes automatic execution lessons into the unified proposal pipeline instead of direct file append.
  - `ReflexiveLearner`: Emits candidate lesson proposals; cannot self-promote.
  - `SkillEvolutionEngine` (`packages/uniskill/src/uniskill/evolution.py`): Wired as the single canonical promotion & versioned rollback engine (using `LiveUniVerifyPort` + `LiveUniGovPort`).
  - `UniMemory`: Stores experience & provenance (`experience` records), never acts as an approval authority.
- **Safety & Quality Guards:**
  - Deterministic checks for secrets/tokens, noisy/empty logs, duplicate/conflicting proposals, and unsafe executable instruction injection; quarantine/reject invalid candidates before promotion.
  - Transactional staged promotion so failed writes never leave partial trusted skill files.
- **Exit Gate C:** Zero direct appends to `LESSONS_LEARNED.md` prior to verification + approval; full promotion + rollback verified; malicious/noisy `dev_logs.txt` blocked.

---

### 2.4 `UF-MA-03` — Durable Reflection Persistence (`P1`, Independent Storage Contract)
- **Gap Reproduced:** `ReflexiveLearner` (`packages/unigov/src/unigov/reflexive_learner.py:45-105`) creates `~/.unigov/learning` on disk but stores `ErrorEpisode` objects only in RAM (`self.episodes: List[ErrorEpisode]`), losing all failure history and recurrence clusters on restart.
- **Storage Design (Inspecting Existing UniGov Persistence First):**
  - Reuse SQLite WAL persistence in UniGov (`.unigov/state.db` or `~/.unigov/learning/episodes.db` aligned with `unigov/db.py` conventions — finalized after `UF-MA-03` pre-implementation audit).
  - Persist `ErrorEpisode` fields: `episode_id`, `error_category`, `error_description`, `source_component`, `task_id`, `timestamp`, `environment_context` (scrubbed of secrets), `evidence_refs`, `recurrence_count`, `candidate_lesson_refs`, `lifecycle_status`, `checksum` (for corruption detection), `schema_version`.
- **Reliability Guarantees:**
  - Process restart recovery preserving ordering and identity.
  - Idempotent/deduplicated episode writes.
  - Checksum / JSON validation to detect corrupted records safely without crashing.
  - SQLite busy-timeout + transactional writes for concurrency safety.
  - Explicit failure propagation (never silently report durable success if DB write fails).
  - Full backward compatibility for `ReflexiveLearnerOrganAdapter` (`organ_adapters.py:424`) and `unigov/cli.py:1660`.
- **Exit Gate D:** Restart recovery, concurrency, corruption detection, migration, and storage-unavailable tests pass.

---

## 3. Cross-Workstream Separation of Responsibilities

| Component | Authoritative Responsibility | Strictly Forbidden Impersonation |
| :--- | :--- | :--- |
| **UniGov** | Policy evaluation, human approval registry, audit logs | Must NOT impersonate human approval via policy engine |
| **UniVerify** | Artifact digest calculation, test evidence validation, invariants | Must NOT trust execution stdout alone |
| **UniSkill** | Skill lifecycle state machine, `SkillEvolutionEngine`, versioned rollback | Must NOT bypass governance or verification |
| **UniMemory** | Experience storage & provenance retrieval | Must NOT act as approval or verification authority |
| **ReflexiveLearner** | Failure observation, recurrence clustering, candidate proposals | Must NOT directly promote trusted rules |
| **UniExec** | Sandboxed execution (`bwrap`) | Must NOT self-certify artifacts |
| **UniForge** | Runtime orchestration & port wiring | Must NOT collapse pillar boundaries |

---

## 4. Phase 1 End-to-End Acceptance Scenarios (Gate E)
1. **Successful Governed Learning:** Observation -> Proposal -> Artifact/Test Verification -> Genuine Human Approval -> `SkillEvolutionEngine` Promotion -> Durable Persistence -> Rollback pointer recorded.
2. **No Human Approval:** Policy allows, human approval absent -> Promotion blocked (`PENDING_APPROVAL`).
3. **Invalid / Missing Artifact:** Claimed artifact missing or digest mismatch -> Verification fails, promotion blocked.
4. **Failed Tests:** Test suite exit code != 0 -> Verification fails, promotion blocked.
5. **Malicious / Noisy Lesson:** Noisy or unsafe `dev_logs.txt` input -> Rejected/quarantined, never reaches `LESSONS_LEARNED.md`.
6. **Restart Recovery:** `ReflexiveLearner` records episodes -> New instance / process restart -> Episodes & recurrence recovered intact.
7. **Rollback:** Defective promoted lesson -> Rollback restores previous trusted version and records audit trail.
8. **Persistence Failure:** Storage backend unavailable -> Fails explicitly, never reports durable success.
