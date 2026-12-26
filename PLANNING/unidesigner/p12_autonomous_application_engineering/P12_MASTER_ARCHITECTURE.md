# UniUiDesigner P12 — Master Architecture (`P12.0`)

**Mission:** `UD-P12-01` — Autonomous Application Engineering Engine  

---

## 1. End-to-End Orchestration Architecture (`src/uniforge/ui_designer/autonomous/`)

```
ApplicationBrief (Natural Language / JSON / Existing ApplicationContract)
    │
    ▼
RequirementsIntelligenceEngine (P12.1) -> ApplicationRequirement[], Ambiguity & Validation
    │
    ▼
ApplicationPlanningEngine (P12.2) -> ApplicationEngineeringPlan, DAG, ADRs, ApplicationContract, ScreenGraph
    │
    ▼
AutonomousGenerationEngine (P12.3) -> Isolated Workspace + AndroidComposeCompiler + SourceManifest (Idempotent)
    │
    ▼
AutonomousVerificationEngine (P12.5) -> AndroidBuildGate (APK + SHA-256) + Requirement-Linked Tests
    │
    ▼
VisualFeedbackController (P12.6) -> P11 Evaluation + Bounded Refinement + Convergence/Rollback + Regression
    │
    ▼
AutonomousCertificationEngine -> Provenance Manifest + 14-Layer Audit + EngineeringCertification + ReleaseReadinessReport
```

---

## 2. Module Ownership Matrix

1. `models.py` — 22+ Pydantic v2 schema-versioned (`"1.0"`) contracts + 17-state `EngineeringExecutionState` + `AutonomyLevel` (`LEVEL_0_ANALYSE`..`LEVEL_4_CERTIFY`).
2. `governance.py` — `GovernanceController`: isolated workspace validation, path/symlink escape guard, bounded command allowlist, secret redaction, resource limits, explicit approval gate (`Git commit/push/deploy/prod-db` blocked by default).
3. `requirements.py` — `RequirementsIntelligenceEngine`: brief normalization, explicit/inferred/defaulted/missing/conflicting classification, requirement validation, traceability IDs.
4. `planning.py` — `ApplicationPlanningEngine`: generates `ApplicationContract`, validates `ScreenGraphEngine`, resolves `DesignSystemSpec` + `AdaptiveLayoutDecisionEngine`, builds topological dependency DAG (cycle-checked), `ArchitectureDecision` records.
5. `generation.py` — `AutonomousGenerationEngine`: delegates Kotlin/Compose/Gradle emission to `AndroidComposeCompiler`, builds SHA-256 `GeneratedSourceManifest`, supports idempotent incremental regeneration without deleting user-owned files.
6. `verification.py` — `AutonomousVerificationEngine`: runs `AndroidBuildGate` (real `gradlew :app:assembleDebug` when enabled & SDK present, or truthful `BUILD_BLOCKED_*`), verifies APK SHA-256 & ZIP integrity, evaluates requirement coverage (`IMPLEMENTED_AND_VERIFIED` vs `IMPLEMENTED_UNVERIFIED`).
7. `visual_feedback.py` — `VisualFeedbackController`: delegates to `UniUiDesigner` + P11 `RefinementEngine` + `VisualRegressionEngine`, enforces bounded iterations, oscillation/regression detection, and automatic rollback on score regression.
8. `orchestrator.py` — `AutonomousEngineeringOrchestrator`: executes dependency-ordered work items across the 17-state FSM, persists `EngineeringCheckpoint` + `EngineeringEvent` audit log, supports safe `resume`, `cancel`, idempotent rerun, and builds `EngineeringCertification` + `ReleaseReadinessReport`.
