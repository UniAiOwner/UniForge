# `unigov` Core Package

Implementation reference for [`packages/unigov/src/unigov/`](.).

## Subsystem Architecture

### 1. Deterministic State, DAG & Workspace Storage
- [`db.py`](db.py): SQLite WAL connection factory (`get_db`), `.unigov/` dual-zone initialization (`init_workspace_folders`), legacy `.antigravity/` migration (`migrate_legacy_store`), global registry (`~/.unigov/registry.json`), and non-POSIX mount detection/migration (`detect_filesystem_type`, `migrate_state_to_posix_store`).
- [`state_machine.py`](state_machine.py): Authoritative `TaskStatus` FSM, `ALLOWED_TRANSITIONS`, `BEGIN IMMEDIATE` transaction guard (`_immediate_tx`), evidence-gated completion (`_validate_completion_evidence`), atomic claiming (`claim_task`, `release_claim`, `recover_stale_claims`), cycle-checked DAG edges (`add_task_dependency`), and parent rollup.
- [`models.py`](models.py): Pydantic schemas for tasks, multi-doc conflicts, patches, reconciliation, invariants, and spec verification reports.
- [`constants.py`](constants.py): Shared path normalization (`normalize_posix_path`), hashing (`compute_file_hash`), and file filtering (`is_code_file`).

### 2. Specs, Ingestion, Baseline & Reconciliation
- [`scaffolder.py`](scaffolder.py), [`scaffolder_dimensions_core.py`](scaffolder_dimensions_core.py), [`scaffolder_dimensions_ext.py`](scaffolder_dimensions_ext.py): 15-dimension architecture specification suite generator.
- [`invariants.py`](invariants.py), [`analyzer.py`](analyzer.py): Extracts `UNIGOV_INVARIANT` blocks, syncs invariants to SQLite, and applies topological phase locks (`apply_topological_phase_locks`).
- [`ingest.py`](ingest.py): Multi-document Markdown ingestion, conflict arbitration, and DAG construction with cycle detection (`detect_dag_cycles`).
- [`baseline.py`](baseline.py): Zero-LLM `M0-BASELINE` AST/package scanner (`scan_and_lock_baseline`) and baseline tripwire (`check_baseline_tripwire`).
- [`reconciler.py`](reconciler.py), [`reconciler_discovery.py`](reconciler_discovery.py): Reality reconciliation against physical source files (`reconcile_project`, `cascade_task_completions`).
- [`blueprint.py`](blueprint.py), [`feature_scaffolder.py`](feature_scaffolder.py), [`system_blueprint.py`](system_blueprint.py), [`system_blueprint_models.py`](system_blueprint_models.py), [`proposals.py`](proposals.py): Feature blueprints, system blueprints, and structured change proposals.

### 3. Execution, Sandboxed Verification & Git Isolation
- [`executor.py`](executor.py), [`executor_patching.py`](executor_patching.py): `pick_next_ready_task`, `execute_task_with_agent`, surgical search/replace patching (`_apply_surgical_patches`), and syntax validation.
- [`executor_sandbox.py`](executor_sandbox.py), [`executor_verify.py`](executor_verify.py), [`verification_policy.py`](verification_policy.py): `verify_and_unlock`, sandboxed test execution, and default delegation to `UniGovVerificationAdapter` (`_run_verify_with_univerify`) with `validate_univerify_response` and `map_decision_to_governance_action`.
- [`checkpoints.py`](checkpoints.py), [`worktree.py`](worktree.py): Task-scoped Git checkpoints (`create_task_checkpoint`, `rollback_task_checkpoint`) and ephemeral Git worktree sandboxing (`create_task_worktree`, `merge_task_worktree`, `cleanup_task_worktree`).
- [`reviewer.py`](reviewer.py), [`drift.py`](drift.py), [`migration_guard.py`](migration_guard.py), [`stress.py`](stress.py): Pre-execution plan review (`QualityGateResult`), staged diff drift/secret scanning (`run_drift_check`, `install_pre_commit_hook`), SQL migration auditing, and adversarial stress testing.

### 4. Security Confinement, Policy & Cryptographic Approvals
- [`path_confinement.py`](path_confinement.py): UG-004 fail-closed workspace boundary (`resolve_confined_path`, `confined_read_text`, `PROTECTED_PATH_SEGMENTS`).
- [`auth_provider.py`](auth_provider.py), [`credential_issuer.py`](credential_issuer.py), [`credential_verifier.py`](credential_verifier.py), [`operator_cli.py`](operator_cli.py): Ed25519 keygen, challenge-response signing, and `verify_approval_credential`.
- [`governance_approval_schema.py`](governance_approval_schema.py), [`governance_approval_requests.py`](governance_approval_requests.py), [`governance_approvals.py`](governance_approvals.py), [`aggregate_approvals.py`](aggregate_approvals.py): Persistent approval challenges, nonce consumption, and decision revocation.
- [`cedar_policy.py`](cedar_policy.py): `evaluate_tool_authorization` and `probe_cedar_engine`.

### 5. AST Intelligence, Context & Quality Organs
- [`ast_graph.py`](ast_graph.py), [`ast_graph_parsers.py`](ast_graph_parsers.py): Multi-language symbol graph (`build_project_ast_graph`), `calculate_blast_radius`, and `generate_repomap`.
- [`context_bundler.py`](context_bundler.py), [`progressive_context.py`](progressive_context.py), [`tia.py`](tia.py): 1-hop dependency context bundling, token-budgeted progressive context packaging, and Test Impact Analysis (`find_impacted_tests`).
- [`cartography.py`](cartography.py), [`dead_code.py`](dead_code.py), [`screen_intel.py`](screen_intel.py), [`screen_blueprint.py`](screen_blueprint.py), [`screen_renderer.py`](screen_renderer.py), [`screen_snapshot_engines.py`](screen_snapshot_engines.py), [`vision_anchor.py`](vision_anchor.py), [`vision_plan_sync.py`](vision_plan_sync.py): Architecture cartography, dead-code scanning, UI screen intelligence, snapshot verification, and vision drift auditing.
- [`auto_deliberation.py`](auto_deliberation.py), [`reflexive_learner.py`](reflexive_learner.py), [`evolution.py`](evolution.py), [`introspect.py`](introspect.py), [`self_audit.py`](self_audit.py): Risk-tiered deliberation, error-to-invariant learning, sandboxed evolution ledger (`AntiRogueSentinel`), and self-audit/self-upgrade.

### 6. MCP Server, Unified Invocation & Ecosystem Integration
- [`mcp.py`](mcp.py), [`mcp_core_handlers.py`](mcp_core_handlers.py), [`mcp_lifecycle_schema.py`](mcp_lifecycle_schema.py), [`mcp_lifecycle_sessions.py`](mcp_lifecycle_sessions.py), [`mcp_lifecycle_execution.py`](mcp_lifecycle_execution.py), [`mcp_lifecycle_verification.py`](mcp_lifecycle_verification.py), [`mcp_lifecycle_handlers.py`](mcp_lifecycle_handlers.py): JSON-RPC 2.0 stdio MCP server and U3 governed agent lifecycle handlers.
- [`unified_invocation.py`](unified_invocation.py), [`unified_invocation_models.py`](unified_invocation_models.py), [`unified_invocation_dispatcher.py`](unified_invocation_dispatcher.py), [`unified_invocation_executors.py`](unified_invocation_executors.py), [`invocation_middleware.py`](invocation_middleware.py): Capability registry and CLI/JSON/MCP unified invocation adapters with step checkpoints.
- [`organ_contracts.py`](organ_contracts.py), [`organ_registry.py`](organ_registry.py), [`organ_adapters_base.py`](organ_adapters_base.py), [`organ_adapters.py`](organ_adapters.py), [`organ_orchestrator.py`](organ_orchestrator.py), [`organ_orchestrator_auth.py`](organ_orchestrator_auth.py), [`_pillar_ports.py`](_pillar_ports.py): U4 governed organ registry and orchestrator.
- [`turn_ledger.py`](turn_ledger.py), [`turn_ledger_models.py`](turn_ledger_models.py), [`turn_ledger_queries.py`](turn_ledger_queries.py), [`error_telemetry.py`](error_telemetry.py), [`telemetry.py`](telemetry.py): Hash-chained agent turn ledger (`AgentTurnLedger`), PII-scrubbed error telemetry, and Gemini cost tracking.
- [`operational_lifecycle.py`](operational_lifecycle.py), [`sentinel.py`](sentinel.py), [`sentinel_invariants.py`](sentinel_invariants.py), [`ecosystem.py`](ecosystem.py), [`auditor.py`](auditor.py), [`adr.py`](adr.py), [`researcher.py`](researcher.py), [`doctor.py`](doctor.py), [`companion.py`](companion.py), [`tui.py`](tui.py), [`llm.py`](llm.py): Cross-pillar UniBus/UniWatch lifecycle coordination, ecosystem contract registry, TUI/companion HUD, and LLM provider client (`gemini` / `ollama`).
- [`cli.py`](cli.py) and [`cli_commands/README.md`](cli_commands/README.md): Typer CLI entrypoint and modular command groups.
