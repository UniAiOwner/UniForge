# UniGov

**Sovereign Autonomous Project Governance Engine & Deterministic State Machine**

UniGov decouples probabilistic LLM reasoning from deterministic project state. Task status, dependency DAG edges, architectural invariants, verification evidence, and rollback checkpoints are stored in a local ACID SQLite WAL state machine (`.unigov/state.db`) rather than in model context.

## Architecture

```mermaid
flowchart TD
    A["Specs & Blueprints"] --> B["DAG & Invariants"]
    B --> C["State Machine"]
    C --> D["Path Confinement"]
    D --> E["Surgical Diff"]
    E --> F["UniVerify Adapter"]
    F --> G["Evidence Gate"]
    G --> H["DAG Auto-Unlock"]
```

### Core Subsystems & Invariants

1. **Deterministic Task State Machine & DAG Scheduling** ([`src/unigov/state_machine.py`](src/unigov/state_machine.py)):
   - Enforces `TaskStatus` transitions (`PENDING`, `READY`, `CLAIMED`, `RUNNING`, `IN_PROGRESS`, `VERIFYING`, `COMPLETED`, `FAILED`, `BLOCKED`, `CANCELLED`) inside `BEGIN IMMEDIATE` SQLite WAL transactions (`_immediate_tx`).
   - `add_task_dependency` checks for cycles (`DependencyCycleError`) before inserting edges.
   - `transition_task` blocks completion (`COMPLETED`) unless `_validate_completion_evidence` finds a matching `verification_runs` row with matching `task_revision`, `passed = 1`, and `exit_code = 0` (or all child tasks completed for `MODULE` / `MILESTONE` rollups).
   - `claim_task`, `release_claim`, and `recover_stale_claims` coordinate atomic worker ownership.
2. **SQLite WAL Dual-Zone Workspace & POSIX Store** ([`src/unigov/db.py`](src/unigov/db.py)):
   - Initializes `.unigov/` with Git-tracked zones (`docs/`, `adrs/`, `contracts/`, `reports/`) and Git-ignored runtime state (`state.db`, `backups/`, `cache/`).
   - Configures `PRAGMA busy_timeout = 5000`, `PRAGMA foreign_keys = ON`, and `PRAGMA journal_mode = WAL`.
   - Detects non-POSIX mounts (`fuseblk`, `ntfs`, `vfat`, `exfat`, `cifs`, `smb3`) via `/proc/mounts` and provides `migrate_state_to_posix_store` to store `state.db` and `turn_ledger.db` under `0o700`/`0o600` permissions.
3. **UG-004 Path Confinement & Kernel-Safe File Operations** ([`src/unigov/path_confinement.py`](src/unigov/path_confinement.py)):
   - Fail-closed workspace boundary enforcement (`resolve_confined_path`, `confined_read_text`) using `O_NOFOLLOW` / descriptor-relative traversal and rejecting `.git` / `.unigov` protected segments.
4. **Verification & `UniGovVerificationAdapter` Integration** ([`src/unigov/executor_sandbox.py`](src/unigov/executor_sandbox.py), [`src/unigov/verification_policy.py`](src/unigov/verification_policy.py)):
   - `_run_verify_with_univerify` delegates Gate 2 workspace verification to `univerify.integrations.unigov_adapter.UniGovVerificationAdapter.verify_task_workspace`, validates the response contract via `validate_univerify_response`, and maps `decision_status` through `map_decision_to_governance_action` (`ALLOW` / `ESCALATE` / `REJECT`).
   - Also supports `unigov verify <task_id> --use-univerify/--no-use-univerify` and `--auto-fix` self-healing loops.
5. **Host-Agent Reconciliation** (`src/unigov/reconciler.py`): `unigov reconcile` performs deterministic candidate discovery and Tier-1 checks by default; it makes no implicit LLM request. Candidate-only results remain `PARTIAL` and explicitly say semantic completion is unverified. Pass `--provider` or `--model` to opt into a structured LLM audit.
6. **Cryptographic Human Approval & Cedar Policy** ([`src/unigov/auth_provider.py`](src/unigov/auth_provider.py), [`src/unigov/credential_issuer.py`](src/unigov/credential_issuer.py), [`src/unigov/credential_verifier.py`](src/unigov/credential_verifier.py), [`src/unigov/cedar_policy.py`](src/unigov/cedar_policy.py)):
   - Ed25519 challenge-response human approval credentials (`HumanApprovalCredential`) with nonce consumption and operation binding verification.
   - `evaluate_tool_authorization` evaluates `PolicyRule` allow/forbid rules with optional Cedar engine probing (`probe_cedar_engine`).
7. **Git Checkpoints, Worktrees, AST Graph & TIA** ([`src/unigov/checkpoints.py`](src/unigov/checkpoints.py), [`src/unigov/worktree.py`](src/unigov/worktree.py), [`src/unigov/ast_graph.py`](src/unigov/ast_graph.py), [`src/unigov/tia.py`](src/unigov/tia.py)):
   - Task-scoped Git checkpoints (`create_task_checkpoint`, `rollback_task_checkpoint`) and ephemeral Git worktree sandboxes (`create_task_worktree`, `merge_task_worktree`).
   - Cross-language AST graph (`build_project_ast_graph`, `calculate_blast_radius`, `generate_repomap`) and Test Impact Analysis (`find_impacted_tests`).
8. **Native MCP Server & Unified Invocation** ([`src/unigov/mcp.py`](src/unigov/mcp.py), [`src/unigov/unified_invocation.py`](src/unigov/unified_invocation.py), [`src/unigov/organ_orchestrator.py`](src/unigov/organ_orchestrator.py)):
   - Stdio JSON-RPC 2.0 MCP server (`unigov mcp-serve`) exposing `unigov_*` and `uniskill_*` tools, plus U3 lifecycle session/claim/evidence handlers (`mcp_lifecycle_handlers.py`).

## Installation & CLI

Entrypoints defined in [`pyproject.toml`](pyproject.toml): `unigov = "unigov.cli:app"` and legacy alias `antigravity-pm = "unigov.cli:app"`.

```bash
pip install -e .
unigov --help
```

Common workflows:

```bash
unigov init
unigov baseline
unigov ingest PLANNING/
unigov status
unigov next
unigov execute <task_id>
unigov verify <task_id> --use-univerify
unigov check-drift --staged --skip-llm
unigov mcp-serve
```

## Runtime Requirements & Honest Limitations

- **Python & Sibling Packages**: Requires Python `>=3.11` and UniForge sibling packages (`unibus`, `uniexec`, `unimemory`, `uniskill`, `univerify`, `uniwatch`) alongside `typer`, `rich`, `textual`, `pydantic`, `google-genai`, `pillow`, and `pytest` (see [`pyproject.toml`](pyproject.toml)).
- **LLM Provider Configuration**: [`src/unigov/llm.py`](src/unigov/llm.py) defaults `ANTIGRAVITY_PROVIDER` to `gemini` (requires `GEMINI_API_KEY` or `~/.agents/secrets/gemini_api_key.env`); set `ANTIGRAVITY_PROVIDER=ollama` (`OLLAMA_HOST`, `OLLAMA_MODEL`) for offline local structured generation. Deterministic commands (`init`, `baseline`, `status`, `verify`, `check-drift --skip-llm`, `mcp-serve`) work without an LLM key.
- **Sandbox & OS Features**: Sandboxed execution and POSIX `0o700`/`0o600` store migration rely on Linux `/proc/mounts` and `univerify`/`uniexec` runtime availability; when `UniGovVerificationAdapter` or sandbox preflight is unavailable, `_run_verify_with_univerify` raises `SandboxUnavailableError` rather than silently passing.
- **Verification**: Run the package test suite with `pytest -v tests/`.

## Further Documentation

- [`src/unigov/README.md`](src/unigov/README.md) — Core `unigov` module map and subsystem index.
- [`src/unigov/cli_commands/README.md`](src/unigov/cli_commands/README.md) — Modular CLI command groups.
- [`src/antigravity_pm/README.md`](src/antigravity_pm/README.md) — Backward-compatibility alias shim.
- [`tests/`](tests/) — Governance, security confinement, state machine, MCP, and verification test suites.
