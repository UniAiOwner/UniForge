# UniGov 2.1 — U2: Five Organs Integration Execution Matrix

**Branch:** `feature/unigov-2.1-hardening` (`HEAD`: `125b12497451f5764328272e51f1ad800d4ed5a1`)
**Foundation:** U0 (`UG-001`..`UG-007`) + U1 (`UG-101`..`UG-108`) CLOSED (`15 / 15`)
**Authoritative Control Plane:** UniGov (`state_machine.py`, `path_confinement.py`, `reviewer.py`, `executor.py`, `checkpoints.py`)
**Transport Bus:** `UniBus` (`packages/unibus/src/unibus/bus.py`)

## 1. Canonical Five-Organ Inventory (Discovered from `packages/unigov/src/unigov/` & `unigov_2_autonomous_chief_architect_plan.md`)

| Organ ID | Official Name | Module & Class | Responsibility | Inputs | Outputs | Dependencies | State & Persistence | Permissions | Evidence Category | Failure Behavior | Current Maturity |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `cartography` | Universal Codebase & Architecture Cartography Engine | `cartography.py` (`ArchitectureCartographer`) | Tech-stack detection, Clean Architecture layer mapping | `project_root`, `max_files` | `ArchitectureMap` | None (root foundation) | Stateless scan | `READ_ONLY` | `ANALYSIS` | Fail closed on invalid/unconfined root | Implemented (standalone) -> U2 Integrated |
| `screen_intel` | Screen & Spatial UI Layout Intelligence Engine | `screen_intel.py` (`ScreenIntelligenceScanner`) | Jetpack Compose screen parsing, 48dp touch-target & layout scan | `project_root` | `List[ScreenLayoutModel]` | `cartography` | Stateless scan | `READ_ONLY` | `OBSERVATION` / `ANALYSIS` | Fail closed on invalid root; isolate parse errors | Implemented (standalone) -> U2 Integrated |
| `vision_anchor` | Founder Vision & Ground Reality Anchor Engine | `vision_anchor.py` (`VisionAnchorAuditor`) | Audits code against Founder Vision & showroom ground realities | `project_root`, `max_files` | `VisionAuditReport` | `cartography` | Stateless audit | `READ_ONLY` | `ANALYSIS` | Fail closed on invalid root; report violations | Implemented (standalone) -> U2 Integrated |
| `auto_deliberation` | Autonomous Deliberative Reflex & Red Team Auto-Trigger | `auto_deliberation.py` (`AutoDeliberationOrchestrator`) | Risk scoring & Devil's Advocate / Red Team council triggering | `file_path`, `diff_text`, `affected_file_count` | `DeliberationDecision` | `cartography`, `vision_anchor` | Stateless evaluation | `READ_ONLY` | `RECOMMENDATION` | Blocking critique -> `NEEDS_AUTHORIZATION` / `REJECTED` | Implemented (standalone) -> U2 Integrated |
| `reflexive_learner` | Episodic Learning & Reflexive Rule Synthesizer Engine | `reflexive_learner.py` (`ReflexiveLearner`) | Failure episode clustering & `PENDING_APPROVAL` invariant synthesis | `category`, `file_path`, `error_message`, `recurrence_threshold` | `ErrorEpisode`, `List[CandidateInvariantRule]` | `auto_deliberation` | Episodic list / `~/.unigov/learning` | `ADVISORY_PERSIST` (never auto-ratifies) | `RECOMMENDATION` | Isolate storage errors; never auto-approve rules | Implemented (standalone) -> U2 Integrated |

## 2. U2 Integration Architecture & Contracts
- **Control Plane (`UniGov`)**: Owns task identity, `state_machine.transition_task`, `claim_task`, `verify_and_unlock`, path confinement, and `audit_logs`.
- **Contracts (`organ_contracts.py`)**: Versioned (`1.0`), typed dataclass envelopes (`OrganInvocationEnvelope`, `OrganResponseEnvelope`, `OrganEvidenceItem`, `OrganSideEffect`, `OrganCapabilitySpec`, `OrganRegistrationSpec`), strict `EvidenceCategory` separation, `MAX_ORGAN_PAYLOAD_BYTES` (256 KiB), fail-closed `ContractValidationError`.
- **Registry (`organ_registry.py`)**: Thread-safe `OrganRegistry` with explicit lifecycle (`REGISTERED -> INITIALIZING -> READY -> DEGRADED/UNAVAILABLE/FAILED/SHUTTING_DOWN`), dependency cycle rejection, duplicate organ/capability registration rejection, and health snapshots.
- **Adapters (`organ_adapters.py`)**: Confined adapters wrapping all 5 canonical organs (`CartographyOrganAdapter`, `ScreenIntelOrganAdapter`, `VisionAnchorOrganAdapter`, `AutoDeliberationOrganAdapter`, `ReflexiveLearnerOrganAdapter`, plus `create_default_organ_registry`) with `resolve_confined_path` enforcement.
- **Orchestrator & UniBus (`organ_orchestrator.py`)**: `GovernedOrganOrchestrator` enforcing actor allowlist, authoritative `compute_task_revision` verification, capability authorization tokens, idempotency cache, bounded timeout execution, fail-closed malformed output rejection, `UniBus` event publication (`unigov.organ.invoked`, `unigov.organ.completed`, `unigov.organ.failed`, `unigov.organ.pipeline_completed`), mandatory `audit_logs` persistence, and 5-organ `orchestrate_task_intelligence`.

## 3. Acceptance Criteria & Verification Gates (**U2 = CLOSED — APPROVED**)
- **Formal Status:** `CLOSED — APPROVED` (U0 + U1 + U2 Complete; 60% of UniGov 2.1 roadmap).
- **4 / 4 Acceptance Areas Passed:**
  1. **Governance Authorization (Passed):** Fixed genuine audit defect where `requires_authorization` only checked token presence; implemented canonical HMAC-SHA256 `issue_governance_token` / `verify_governance_token` bound to `(organ_id, capability, task_id, task_revision, actor)` plus active `tasks.claimed_by` & non-expired `lease_expires_at` validation, payload actor-spoof rejection (`ACTOR_SPOOF_ATTEMPT`), and organ self-authorization rejection (`SELF_AUTHORIZATION_FORBIDDEN`).
  2. **Five-Organ End-to-End Workflow (Passed):** All 5 organs registered, initialized topologically, discovered via `OrganRegistry`, and orchestrated with correlated `correlation_id` & `OrganEvidenceItem`; single-organ failure isolates to `PARTIAL` without false `SUCCESS` or `COMPLETED`.
  3. **UniBus & Audit Integrity (Passed):** Deterministic `event_id` deduplication, malformed topic/payload rejection, fail-closed `require_bus=True`, and fail-closed `AUDIT_PERSISTENCE_FAILED`.
  4. **Lifecycle & Recovery (Passed):** Init failure recovery, 8-thread concurrent registration, timeout degradation (`DEGRADED`), and mid-pipeline shutdown isolation (`PARTIAL` / `UNAVAILABLE`).
- **Verified Suites (post-final-edit):**
  - `packages/unigov/tests/test_u2_five_organs_integration.py`: `14 passed` (`2.61s`)
  - `packages/unigov/tests/`: `193 passed` (0 failed, 0 skipped, `27.91s`)
  - `packages/uniexec/tests/` (with `UNIEXEC_LIVE_CGROUP_PARENT`): `179 passed, 0 skipped, 0 failed` (`3.90s`, including all 17 live cgroup v2 tests)
  - `tests/` (root): `45 passed` (0 failed, 0 skipped)
  - `ruff check --ignore EXE002,BLE001` (5 new U2 files) + `git diff --check`: `All checks passed!` (note: `/media/uniai/UniAi` mount marks files `0777` -> `EXE002`; boundary `except Exception` guards -> `BLE001`).
  - Direct SQL `UPDATE tasks SET status` bypass search in `organ_*.py`: 0 matches.
