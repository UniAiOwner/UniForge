# `uniskill` Source Package

Implementation of the UniSkill CLI, router, economizer, composer, trust engine, durable promotion journal, and fail-closed script runner. See [../../README.md](../../README.md) for package overview and CLI usage.

## Sub-Packages

- [`contracts/`](contracts/README.md) — Canonical `SkillManifest`, `SkillLifecycleMachine`, `EvidenceRecord`, `TrustTier` (`T0`–`T4`), and `ContractPersistenceStore`.

## Module Map

### CLI & Operations
- [`cli.py`](cli.py) — Primary Typer app (`uniskill`), shell autocompletion (`complete_skill_name`), `status`, `sync`, `audit`, `index`, `forge`, `upgrade`, `route`, `run`, `eval`, `learn`, `feedback`.
- [`cli_ops.py`](cli_ops.py) — `extract_cmd`, `compose_cmd`, `ensure_cmd`, `doctor_cmd`, `outdated_cmd`.
- [`cli_trust.py`](cli_trust.py) — `trust` subcommand group (`trust_verify_cmd`, `trust_inspect_cmd`, `trust_explain_cmd`, `trust_history_cmd`), `effectiveness_cmd`, `hygiene_cmd`, `lifecycle_audit_cmd`.

### Discovery, Routing & Token Economy
- [`registry.py`](registry.py) — SQLite `skills_catalog` indexing (`index_all_skills`, `get_skill`, `list_skills`, `get_catalog_stats`, `compute_file_sha256`).
- [`discovery.py`](discovery.py) & [`ecosystem.py`](ecosystem.py) — Skill discovery and ecosystem metadata.
- [`router.py`](router.py) — `tokenize` and `route_skills_for_task` (weighted name/description/category/phrase matching).
- [`economizer.py`](economizer.py) — `extract_code_blueprints`, `extract_invariants_and_rules`, `economize_skill`.
- [`composer.py`](composer.py) & [`composition.py`](composition.py) — `compose_skills`, `deduplicate_dependency_blocks`, and dependency-aware composition.
- [`dependencies.py`](dependencies.py) — Skill dependency resolution.

### Validation, Trust & Execution
- [`invariants.py`](invariants.py) & [`linter.py`](linter.py) — Frontmatter YAML validation (`parse_and_validate_frontmatter`, `validate_skill_file`) and rule linting.
- [`trust.py`](trust.py), [`trust_checks.py`](trust_checks.py), [`trust_models.py`](trust_models.py) — 7-dimension deterministic trust assessment (`TrustAssessmentReport`, `TrustPolicy`, `EnvironmentProfile`, `IntegrityState`).
- [`runner.py`](runner.py) — Fail-closed skill script execution (`UniExecAdapter`, `UniExecEngineAdapter`, `create_bwrap_uniexec_adapter`, `_resolve_confined_script_path`, `list_skill_scripts`, `run_skill_script`).

### Evolution, Promotion & Sync
- [`promotion_engine.py`](promotion_engine.py), [`promotion_models.py`](promotion_models.py), [`promotion_tx.py`](promotion_tx.py), [`promotion_recovery.py`](promotion_recovery.py) — `DurablePromotionEngine` with `.unigov/state.db` journal (`skill_promotion_journal`, `skill_env_sync_status`), crash recovery, and rollback.
- [`sync.py`](sync.py) — `audit_triple_env_parity` across `config`, `antigravity`, and `antigravity_ide` skill directories.
- [`learner.py`](learner.py), [`learning_lifecycle.py`](learning_lifecycle.py), [`learning_models.py`](learning_models.py), [`learning_telemetry.py`](learning_telemetry.py) — Lesson distillation (`distill_lesson_into_skill`), `LearningProposalLedger`, and learning telemetry.
- [`evaluator.py`](evaluator.py), [`elevate.py`](elevate.py), [`evolution.py`](evolution.py), [`forge.py`](forge.py), [`upgrader.py`](upgrader.py), [`orchestration.py`](orchestration.py), [`lifecycle_inspector.py`](lifecycle_inspector.py) — Skill evaluation, 100% convergence elevation, synthesis, and upgrade workflows.
