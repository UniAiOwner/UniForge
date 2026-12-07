# UNISKILL — Master Implementation TODO v1.0

**Target:** A reliable, secure, evidence-driven Skill Intelligence Engine integrated into UniForge.
**Working branch:** `feature/uniskill-hardening`
**Protected branch:** `master` — no direct changes.

## 1. Project-wide execution rules
- **GOV-01:** `master` must remain untouched
- **GOV-02:** All implementation through dedicated feature branches
- **GOV-03:** No commit without relevant tests
- **GOV-04:** No phase closure without CI evidence
- **GOV-05:** No security boundary bypass
- **GOV-06:** No fabricated test results or completion claims
- **GOV-07:** Existing public APIs must not be broken silently
- **GOV-08:** Every architectural decision must be documented
- **GOV-09:** No unnecessary rewrite of working modules
- **GOV-10:** Every integration must have an explicit contract

## 2. Phase & Workstream Tracker

### Phase 0 — Pre-Implementation Baseline (COMPLETED — `883c01d`)
- `P0.1` Repository verification (`UNISKILL_REPOSITORY_BASELINE.md`)
- `P0.2` Existing implementation inventory (`UNISKILL_MODULE_INVENTORY.md`, `UNISKILL_KNOWN_ISSUES.md`)

### Phase 1 — Complete Current Reliability Hardening (COMPLETED — `883c01d`)
- `WS-01` P0 Defect Remediation (`cli.py`, `linter.py`, `elevate.py`, `runner.py`, `sync.py`, `economizer.py`)
- `WS-02` Reliability Regression Suite (`tests/regression/`, `tests/security/`, `UNISKILL_P1_RELIABILITY_REPORT.md`)

### Phase 2 — Complete Contract Enforcement (COMPLETED — `1bd2756`)
- `WS-03` Skill Manifest Contract (`contracts/manifest.py`, `UNISKILL_MANIFEST_CONTRACT.md`)
- `WS-04` Skill Lifecycle State Machine (`contracts/lifecycle.py`, `UNISKILL_LIFECYCLE_CONTRACT.md`)
- `WS-05` Evidence Contract and Persistence (`contracts/evidence.py`, `UNISKILL_EVIDENCE_CONTRACT.md`)

### Phase 3 — Build Skill Trust Engine (COMPLETED)
- `WS-06` Trust Assessment Engine (`trust.py`, publisher/signing-key registries, symlink/filesystem security, `IntegrityState`, recursive dependency trust, `EnvironmentProfile`, snapshot replay, `trust_assessments` & `trust_invalidation_events` persistence, `uniskill trust` CLI)

### Phase 4 — Build Discovery and Routing (COMPLETED — `7ea5834`)
- `WS-07` Task Understanding Engine (`discovery.py` — `TaskSpecification`, `TaskProfile`, `analyze_task_specification`)
- `WS-08` Skill Discovery and Routing Engine (`discovery.py` — `discover_and_route_skills`, `RoutingDecision`)

### Phase 5 — Build Composition Engine (COMPLETED — `7ea5834`)
- `WS-09` Skill Dependency Resolution (`dependencies.py` — `resolve_skill_dependencies`)
- `WS-10` Skill Composition Planner (`composition.py` — `build_composition_plan`)

### Phase 6 — Integrate UniGov, UniExec and UniVerify (COMPLETED)
- `WS-11..WS-14` `ecosystem.py` — `UniExecPort`, `UniVerifyPort`, `UniMemoryPort`, `GovernanceApprovalPort`, `SkillDecisionTrace`, `execute_governed_skill_lifecycle()`

### Phase 7 — Learning and Evolution (COMPLETED)
- `WS-15` `evolution.py` — `generate_verified_improvement_proposals()`
- `WS-16` `evolution.py` — `SkillEvolutionEngine` (regression comparison, governed promotion, immutable publish, rollback, revocation)

### Phase 8 — Advanced Orchestration (COMPLETED)
- `WS-17` `orchestration.py` — `assign_skills_to_agents()`
- `WS-18` `orchestration.py` — `adaptive_route_with_benchmarks()`
