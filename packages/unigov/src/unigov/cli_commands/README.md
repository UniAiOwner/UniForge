# `unigov.cli_commands` Sub-Package

Modular Typer command groups mounted into [`../cli.py`](../cli.py) (`unigov` / `antigravity-pm`).

## Command Modules

| Module | Registered Commands | Domain |
| :--- | :--- | :--- |
| [`__init__.py`](__init__.py) | — | Package marker for modular CLI command groups. |
| [`execution_and_watch.py`](execution_and_watch.py) | `next`, `execute`, `verify`, `rollback`, `check-drift`, `install-hook`, `audit`, `costs`, `contract-publish`, `contract-subscribe`, `contract-ack`, `adr`, `why`, `watch`, `companion`, `pill`, `ui`, `dashboard`, `dash`, `doctor`, `hud`, `hook`, `self-audit`, `introspect`, `self-upgrade`, `mcp-serve`, `auto-heal` | Task execution, Gate 2 verification (`--use-univerify`), rollback, drift checks, ecosystem contracts, ADRs, watcher/HUD/TUI, self-audit, and stdio MCP server. |
| [`workspace_and_proposals.py`](workspace_and_proposals.py) | `worktree-create`, `worktree-merge`, `worktree-cleanup`, `project`, `install-service`, `stress-test`, `audit-migration`, `init-ci`, `analyze`, `budget`, `propose`, `list-proposals`, `proposals`, `apply-proposal`, `repomap`, `blast-radius`, `version`, `audit-self`, `dead-code` | Ephemeral Git worktrees, active project switching, systemd service install, adversarial stress tests, SQL migration audits, CI workflow generation, proposals, repomap, blast radius, and dead-code scan. |
| [`evolution_and_cartography.py`](evolution_and_cartography.py) | `evolution-list`, `evolution-show`, `evolution-approve`, `evolution-rollback`, `cartography`, `screen-intel`, `vision-eval`, `auto-deliberate`, `learn-reflex`, `drift`, `errors`, `bug-bundle` | Sandbox evolution ledger, architecture cartography, screen intelligence, vision drift audit, auto-deliberation, reflexive learning, and error/bug bundle telemetry. |
| [`screen_and_ops.py`](screen_and_ops.py) | `research`, `screen-render`, `screen-diff`, `screen-setup`, `screen-verify`, `keygen`, `approve`, `invoke`, `screen-live` | Dependency freshness research, UI screen rendering/diffing/snapshot verification, Ed25519 operator keygen/approval (`keygen`, `approve`), and unified capability invocation (`invoke`). |

## Notes

- Core workspace lifecycle commands (`init`, `migrate-store`, `baseline`, `auto-index`, `ingest`, `task-update`, `reconcile`, `converge`, `blueprint`, `blueprint-reconcile`, `scaffold-docs`, `scaffold`, `plan-feature`, `scaffold-feature`, `list-features`, `features`, `verify-spec`, `status`, `graph`) live directly in [`../cli.py`](../cli.py).
- `screen_and_ops.py` exposes `register(app)` to attach its commands to the root Typer app, while the other three modules export a `sub = typer.Typer()` router.
