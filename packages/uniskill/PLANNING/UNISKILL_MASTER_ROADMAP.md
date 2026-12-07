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

### Phase 3 — Build Skill Trust Engine (NEXT)
- `WS-06` Trust Assessment Engine (provenance, integrity, compatibility assurance, deterministic explainable trust reports, revocation & reassessment)

### Phase 4 — Build Discovery and Routing
- `WS-07` Task Understanding Engine (Task Specification Contract, objectives, capabilities, risk, complexity, structured task profile)
- `WS-08` Skill Discovery and Routing Engine (capability/metadata/dependency indexes, filtering unavailable/revoked/untrusted skills, deterministic ranked routing with decision reasons & trace)

### Phase 5 — Build Composition Engine
- `WS-09` Skill Dependency Resolution (dependency graph, transitive resolution, cycle/conflict/missing detection, deterministic pinning)
- `WS-10` Skill Composition Planner (Composition Specification Contract, DAG nodes/edges, sequential/parallelizable steps, handoff validation, conflict detection)

### Phase 6 — Integrate UniGov, UniExec and UniVerify
- `WS-11` UniGov Integration
- `WS-12` UniExec Integration
- `WS-13` UniVerify Integration
- `WS-14` End-to-End Lifecycle Integration

### Phase 7 — Learning and Evolution
- `WS-15` Skill Learning Engine
- `WS-16` Skill Evolution Engine

### Phase 8 — Advanced Orchestration
- `WS-17` Multi-Agent Skill Orchestration
- `WS-18` Adaptive Routing and Benchmarking
