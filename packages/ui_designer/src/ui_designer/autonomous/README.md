# `ui_designer.autonomous`

P12 Autonomous Application Engineering Engine (`UD-P12-01`): requirements intelligence, topological DAG planning, idempotent code generation, checkpoint/resume orchestration, requirement-linked verification, closed-loop visual feedback, and security governance.

## Modules & Key Symbols

- [`models.py`](models.py): Typed Pydantic v2 contracts (`AutonomyLevel`, `EngineeringExecutionState`, `RequirementOrigin`, `RequirementCoverageStatus`, `RiskDisposition`, `ApplicationBrief`, `ApplicationEngineeringPlan`, `EngineeringRun`, `ReleaseReadinessReport`, etc.).
- [`requirements.py`](requirements.py): `RequirementsIntelligenceEngine` — extracts structured `ApplicationRequirement` items and traceability from an `ApplicationBrief`.
- [`planning.py`](planning.py): `ApplicationPlanningEngine`, `topological_sort_work_items()` — builds dependency-ordered `EngineeringWorkItem` DAGs.
- [`generation.py`](generation.py): `AutonomousGenerationEngine` — generates application artifacts and `GeneratedSourceManifest`.
- [`orchestrator.py`](orchestrator.py): `AutonomousEngineeringOrchestrator` — drives the checkpoint/resume FSM persisted to `.uniforge_engineering_run.json`, carrying forward inherited P10/P11 risks (`RISK-P11-FLAG-SECURE`, TalkBack risks).
- [`verification.py`](verification.py): `AutonomousVerificationEngine` — executes build gates, requirement-linked tests, and coverage reporting.
- [`visual_feedback.py`](visual_feedback.py): `VisualFeedbackController` (bounded `max_iterations=3`), `audit_uiautomator_xml()`, `capture_uiautomator_hierarchy()`, `audit_live_device_screen()` — closes the loop with P11 `RefinementEngine` over `_SAFE_AUTONOMOUS_KEYS` (`screen_horizontal_padding_dp`, `vertical_item_spacing_dp`, `min_touch_target_dp`, `min_contrast_ratio`).
- [`governance.py`](governance.py): `GovernanceController`, `GovernanceSecurityError` — enforces workspace path isolation, symlink blocking, allowed executable allowlists (`./gradlew`, `gradlew`, `gradle`, `adb`, `pytest`, `python3`, `python`), environment secret redaction, and explicit human approval gates for `_DISALLOWED_AUTONOMOUS_ACTIONS` (`git_commit`, `git_push`, `prod_deploy`, `app_store_publish`, `live_db_mutation`, `credential_creation`).

## Invariants & Limitations

- **Hard Autonomy Boundaries**: Autonomous runs cannot perform git commits/pushes, production deploys, store publishing, live DB mutations, or credential creation without an explicit `approved_by` identity.
- **Bounded Refinement**: `VisualFeedbackController` caps refinement loops at `max_iterations` (default `3`) and restricts autonomous mutations to safe layout/accessibility token keys.
- **Synthetic Previews**: `_render_screen_preview` in `VisualFeedbackController` is strictly for explicit non-device unit-test mode; live device audits require `adb` and `uiautomator`.
