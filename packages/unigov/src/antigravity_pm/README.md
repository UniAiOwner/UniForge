# `antigravity_pm` Compatibility Shim

Backward-compatibility alias package in [`packages/unigov/src/antigravity_pm/`](.).

## Purpose

[`__init__.py`](__init__.py) preserves legacy imports from `antigravity_pm` after the package was renamed to [`unigov`](../unigov/README.md).

## Mechanism

- Re-exports public attributes from `unigov` onto the `antigravity_pm` namespace.
- Registers `sys.modules["antigravity_pm.<submodule>"]` aliases for 25 core modules (`db`, `cli`, `executor`, `ingest`, `models`, `reconciler`, `reviewer`, `scaffolder`, `invariants`, `baseline`, `introspect`, `auditor`, `drift`, `ecosystem`, `llm`, `telemetry`, `tui`, `worktree`, `context_bundler`, `tia`, `mcp`, `blueprint`, `stress`, `migration_guard`, `adr`) so imports such as `from antigravity_pm import db` resolve directly to `unigov.db`.
- [`pyproject.toml`](../../pyproject.toml) also exposes `antigravity-pm = "unigov.cli:app"` as a console script alias.

## Limitations

- New code should import from `unigov` directly; submodules not listed in [`__init__.py`](__init__.py) (such as newer U3/U4 modules) are not registered in `sys.modules` under `antigravity_pm.*`.
