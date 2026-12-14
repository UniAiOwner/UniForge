# `UF-MA-02` — Unified Learning Lifecycle: Stage A Forensic Investigation Report

- **Campaign:** `UF-MOTE-ADAPT-01` (Phase 1 — Core Trust & Learning Infrastructure)
- **Workstream:** `UF-MA-02` (`P1` — Unified Learning Lifecycle)
- **Stage:** Stage A — Forensic Investigation (**Zero source modifications performed**)
- **Feature Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` (from `master @ e28efcb`)
- **UniGov State:** `UF-MA-01` (`COMPLETED`) | `UF-MA-04` (`COMPLETED`) | `UF-MA-02` (`IN_PROGRESS`) | `UF-MA-03` (`BLOCKED`)

---

## 1. Executive Findings
1. **Live Unverified Bypass (`PARTIALLY_VERIFIED` / `DEFECTIVE`):** `packages/uniskill/src/uniskill/learner.py:43-103` (`distill_lesson_into_skill()`) is invoked live by `packages/unigov/src/unigov/executor.py:1505` (`verify_and_unlock`) and `packages/uniskill/src/uniskill/cli.py:277` (`uniskill learn`). It parses `dev_logs.txt`, appends directly to `<skill>/references/LESSONS_LEARNED.md`, and calls `sync_skill_to_all_environments()`, bypassing `SkillEvolutionEngine`, `UniVerify`, and `UniGov`.
2. **Standalone Evolution Engine (`IMPLEMENTED_NOT_VERIFIED`):** `SkillEvolutionEngine` (`packages/uniskill/src/uniskill/evolution.py:76-172`) and `generate_verified_improvement_proposals()` (`lines 42-73`) exist with versioning and rollback, but are only exercised in `packages/uniskill/tests/contracts/test_phase6_to_8_lifecycle.py` and are not wired to any live CLI or executor path.
3. **In-Memory ReflexiveLearner (`PARTIALLY_VERIFIED`):** `ReflexiveLearner` (`packages/unigov/src/unigov/reflexive_learner.py:45-105`) is wired into `Organ 5` (`organ_adapters.py:424`) and `unigov learn-reflex` (`cli.py:1657`), generates `PENDING_APPROVAL` candidate rules, but stores episodes only in RAM (`self.episodes`) and has no bridge into `SkillEvolutionEngine` or `UniVerify`.
4. **Promotion-Time TOCTOU Not Wired (`NOT_IMPLEMENTED` in Consumer):** `recheck_artifact_bundle()` (`packages/univerify/src/univerify/artifact_verifier.py`) exists and is unit-tested (`UF-MA-04`), but neither `SkillEvolutionEngine` nor `unigov/executor.py` invokes it at promotion time.
5. **Residual Human Identity Gap (`BLOCKED` for Unattended Human-Gated Promotion):** `unigov/governance_approvals.py` (`UF-MA-01`) still accepts caller-supplied `approver_id` and `approver_role` without cryptographic session/HMAC authentication (whereas `packages/unimemory/src/unimemory/procedural.py:29-41` already demonstrates an HMAC + `trusted_authenticator` pattern).

---

## 2. Repository & Branch State
- **Branch:** `feat/uf-mote-adapt-01-phase1` (from `master @ e28efcb`).
- **Protected State:** All `18` pre-existing modified files, `3` untracked directories, `UF-MA-01`, and `UF-MA-04` artifacts are intact; zero source files modified during Stage A/B.

---

## 3. Complete Learning Architecture Inventory

| Component | File & Lines | Classification | Current Role |
| :--- | :--- | :---: | :--- |
| `distill_lesson_into_skill()` | `packages/uniskill/src/uniskill/learner.py:43-103` | `PARTIALLY_VERIFIED` | Live direct-append of `dev_logs.txt` into `LESSONS_LEARNED.md` + cross-env sync |
| `uniskill learn` CLI | `packages/uniskill/src/uniskill/cli.py:270-282` | `PARTIALLY_VERIFIED` | Calls `distill_lesson_into_skill()` and prints `LEARNING SEALED` |
| `verify_and_unlock` hook | `packages/unigov/src/unigov/executor.py:1500-1508` | `PARTIALLY_VERIFIED` | Silently calls `distill_lesson_into_skill(Path("."))` on task completion |
| `SkillEvolutionEngine` | `packages/uniskill/src/uniskill/evolution.py:76-172` | `IMPLEMENTED_NOT_VERIFIED` | Standalone versioned promotion/rollback; test-only callers |
| `generate_verified_improvement_proposals()` | `packages/uniskill/src/uniskill/evolution.py:42-73` | `IMPLEMENTED_NOT_VERIFIED` | Distills `ImprovementProposal` from `SkillDecisionTrace` failures; test-only |
| `ReflexiveLearner` | `packages/unigov/src/unigov/reflexive_learner.py:45-105` | `PARTIALLY_VERIFIED` | Live in `organ_adapters.py:424` & `unigov/cli.py:1660`; RAM-only `self.episodes` |
| `EpisodicMemoryManager` | `packages/unimemory/src/unimemory/episodic.py:20-90` | `VERIFIED` (Tier 2) | Records execution episodes + failure signatures in SQLite + FTS5 |
| `ProceduralMemoryManager` | `packages/unimemory/src/unimemory/procedural.py:43-100` | `VERIFIED` (Tier 5) | Stores invariants with HMAC-SHA256 `sign_approval_credential()` & revocation |
| `verify_execution_artifacts()` / `recheck_artifact_bundle()` | `packages/univerify/src/univerify/artifact_verifier.py` | `VERIFIED` (Standalone/Port) | Disk-bound SHA-256 + test + TOCTOU verifier; not yet wired into `SkillEvolutionEngine` |
| `evaluate_governance_approval()` | `packages/unigov/src/unigov/governance_approvals.py` | `PARTIALLY_VERIFIED` | Persistent `.unigov/state.db` approvals; caller-supplied `approver_id` limitation |

---

## 4. Actual Call Graph
1. **`unigov/executor.py:1505`** (`verify_and_unlock`) -> `uniskill.learner.distill_lesson_into_skill(Path("."))` -> parses `dev_logs.txt` -> writes `<skill>/references/LESSONS_LEARNED.md` -> `sync_skill_to_all_environments()` -> writes `~/.gemini/config/skills`, `~/.agents/skills`, etc. (**Zero `UniVerify`, zero `UniGov`, zero `SkillEvolutionEngine`, zero versioning.**)
2. **`uniskill/cli.py:277`** (`uniskill learn`) -> `distill_lesson_into_skill(...)` -> same unverified direct write + prints `"LEARNING SEALED"`.
3. **`unigov/organ_adapters.py:424`** (`ReflexiveLearnerOrganAdapter`) -> `ReflexiveLearner.record_failure()` / `cluster_and_synthesize_rules()` -> returns `PENDING_APPROVAL` candidate rules (RAM only; no promotion path).
4. **`unigov/cli.py:1660`** (`unigov learn-reflex`) -> fresh `ReflexiveLearner()` (always empty on CLI startup because RAM-only!).
5. **`uniskill/evolution.py:76-172`** (`SkillEvolutionEngine`) -> `evaluate_and_promote()` -> calls `governance_port.request_skill_approval(...)` -> updates in-memory `_published_versions` / `_active_version` (called ONLY by `test_phase6_to_8_lifecycle.py`).

---

## 5. Direct-Write Audit

| Path / Function | Target Written | Classification | Governed Lifecycle Used? |
| :--- | :--- | :---: | :---: |
| `distill_lesson_into_skill()` (`learner.py:70-84`) | `<skill>/references/LESSONS_LEARNED.md` + synced env dirs | `TRUSTED_KNOWLEDGE_WRITE` | **NO (Bypass)** |
| `sync_skill_to_all_environments()` (`sync.py:142-192`) | All target env skill dirs (`_staged_atomic_sync_dir`) | `TRUSTED_KNOWLEDGE_WRITE` | **NO (Helper only)** |
| `forge.py:184`, `upgrader.py:174`, `elevate.py:356` | Calls `sync_skill_to_all_environments()` | `TRUSTED_KNOWLEDGE_WRITE` | **Partial (skill creation/upgrade)** |
| `sentinel.py:495` (`unigov/sentinel.py`) | Calls `sync_skill_to_all_environments(skill_folder)` | `TRUSTED_KNOWLEDGE_WRITE` | **NO (Sentinel auto-sync)** |
| `SkillEvolutionEngine.evaluate_and_promote()` (`evolution.py:91-152`) | In-memory `_active_version` dict only (does not write files!) | `PROMOTION_WRITE` (In-memory) | **Partial (Gov only, no disk/TOCTOU)** |

---

## 6. `SkillEvolutionEngine` Assessment
- **Reusable:** `ImprovementProposal`, `BenchmarkComparison`, `EvolutionDecision`, `evaluate_and_promote()`, `rollback()`, `revoke_version()`.
- **Gaps:**
  1. Stores `_published_versions` / `_active_version` only in RAM dicts (lost on restart).
  2. Calls `GovernanceApprovalPort`, **but does NOT** invoke `UniVerify` (`verify_execution_artifacts` / `recheck_artifact_bundle`).
  3. Does not write/update versioned skill files on disk transactionally or record rollback snapshots.
  4. Does not check `is_human_approval_authentic()` when human approval is required.

---

## 7. `ReflexiveLearner` Assessment
- Generates `ErrorEpisode` objects in `self.episodes` (RAM-only; `UF-MA-03` owns SQLite persistence).
- `cluster_and_synthesize_rules(recurrence_threshold=2)` groups by `(category, file_path)` and emits `CandidateInvariantRule` with `status="PENDING_APPROVAL"`.
- **Gap:** No deduplication across restarts, no link to `ImprovementProposal` / `SkillEvolutionEngine`, and CLI (`unigov learn-reflex`) always sees 0 episodes because `self.episodes` is empty on fresh process start.

---

## 8. `UniMemory` Integration Assessment
- `EpisodicMemoryManager.record_episode()` (`episodic.py:36-90`) stores `episode_id`, `project`, `goal`, `steps_json`, `errors_json`, `root_cause_lesson`, `status`, `failure_signature`, `created_at` in SQLite + FTS5.
- `LiveUniMemoryPort.record_experience()` (`skill_runtime.py:201-221`) records `SkillDecisionTrace` summaries into `UniMemoryEngine`.
- **Boundary:** `UniMemory` does NOT promote skills, and recording an episode in `UniMemory` does not authorize skill changes. `ProceduralMemoryManager` (`procedural.py`) already has HMAC-SHA256 `sign_approval_credential()` which serves as a reference pattern for future principal authentication.

---

## 9. `UniVerify` Integration Assessment (`UF-MA-04` Consumer Readiness)
- `verify_execution_artifacts()` produces `ArtifactVerificationBundle` (`bundle_digest`, `artifact_records`, `verdict`).
- `recheck_artifact_bundle(bundle, workspace_root=...)` exists, **but** `SkillEvolutionEngine` does not accept or retain an `ArtifactVerificationBundle`, does not compare candidate artifact digests at promotion time, and does not invoke `recheck_artifact_bundle()` before writing trusted skill files.

---

## 10. `UniGov` Approval & Identity-Authentication Assessment
- `evaluate_governance_approval()` (`governance_approvals.py`) separates `POLICY_ALLOWED` from `HUMAN_APPROVED`, binds `(operation_id, scope_hash)`, and audits in `audit_logs`.
- **Blocking Security Limitation (Residual MA-01 Risk):** `record_human_decision()` accepts caller-supplied `approver_id` and `approver_role` strings without a cryptographic signature, HMAC token, or authenticated session principal. Until a trusted principal/authentication layer exists (or explicit policy-bound `unattended` vs `human-gated` separation is enforced), `UF-MA-02` must **NOT** claim that caller-supplied `approver_id` proves cryptographic human identity, and must reject machine actors and missing approvals fail-closed.

---

## 11. Bypass Matrix

| Entry Point | Input | UniVerify | UniGov | Promotion Engine | Versioning | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `uniskill learn` (`cli.py:277`) | `dev_logs.txt` | None | None | Direct file append | None | **BYPASS (High Risk)** |
| `verify_and_unlock` (`executor.py:1505`) | `Path(".")` `dev_logs.txt` | None | None | Direct file append | None | **BYPASS (High Risk)** |
| `SkillEvolutionEngine` (`evolution.py:91`) | `BenchmarkComparison` | None | `GovernanceApprovalPort` | In-memory only | In-memory only | `IMPLEMENTED_NOT_VERIFIED` |
| `ReflexiveLearner` (`reflexive_learner.py`) | Failures | None | None | None (`PENDING_APPROVAL`) | None | `PARTIALLY_VERIFIED` |
| `sentinel.py:495` | `skill_folder` | None | None | `sync_skill_to_all_environments` | None | **BYPASS (Medium Risk)** |

---

## 12–20. Consolidated Risks, Dependencies, & Proposed Architecture Summary
- **Data-Integrity Risks:** Noisy/malicious/secret-bearing `dev_logs.txt` entries appended directly to `LESSONS_LEARNED.md` and synced across all 3 environments; non-transactional `SkillEvolutionEngine` (RAM-only); no promotion-time TOCTOU check.
- **Backward-Compatibility Constraints:** `uniskill learn` CLI command, `distill_lesson_into_skill()` signature, `SkillEvolutionEngine` methods, and `unigov/executor.py` must remain callable without breaking existing tests.
- **`UF-MA-03` Dependency Boundary:** `UF-MA-02` must consume `episode_id` + `error_category` + `failure_signature` via a clean `EpisodeObservationRef` contract without implementing `UF-MA-03`'s SQLite episode store.
- **Blocking Issues / Unresolved Decisions for Founder:**
  1. Confirm `uniskill learn` & `verify_and_unlock` should create a **`PROPOSED`** candidate (never auto-promoting into `LESSONS_LEARNED.md`) unless verification + governance approval succeed.
  2. Confirm how `UF-MA-02` should handle the residual `UF-MA-01` human-identity limitation (e.g., fail-closed `APPROVAL_PENDING` by default for human-gated promotions; never auto-approve; document caller-supplied principal limitation until an authenticated principal workstream is authorized).
