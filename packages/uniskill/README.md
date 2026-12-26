# UniSkill

Autonomous skill lifecycle manager, intent-driven router, token economizer, multi-skill composer, deterministic trust engine, and durable promotion pipeline for the Antigravity ecosystem.

**Package metadata**: [pyproject.toml](pyproject.toml) · **Source overview**: [src/uniskill/README.md](src/uniskill/README.md) · **Contracts**: [src/uniskill/contracts/README.md](src/uniskill/contracts/README.md) · **Test suite**: [tests/](tests/)

---

## Core Architecture

1. **Catalog & Semantic Routing (`registry.py`, `router.py`)** — Indexes `SKILL.md` manifests into SQLite (`skills_catalog`) and ranks skills for a task via `route_skills_for_task()` using weighted token overlap across skill slug/name, description, category, and exact multi-word phrase matches.
2. **Token Economizer & Multi-Skill Composer (`economizer.py`, `composer.py`)** — `extract_code_blueprints()` and `extract_invariants_and_rules()` strip narrative prose from `SKILL.md` files (`economize_skill()`). `compose_skills()` merges multiple skills under a `max_tokens` budget (default `2500`) while deduplicating Gradle/NPM dependency lines (`deduplicate_dependency_blocks()`).
3. **Contracts, Trust & Lifecycle (`contracts/`, `trust.py`, `trust_checks.py`)** — Enforces canonical `SkillManifest` schemas, SHA-256 artifact/manifest digests, an 11-state `SkillLifecycleMachine`, `T0`–`T4` trust classification (`TrustTier`), and 7-dimension deterministic trust assessment (`TrustAssessmentReport`).
4. **Durable Promotion & Triple-Environment Sync (`promotion_engine.py`, `sync.py`)** — `DurablePromotionEngine` manages `skill_promotion_journal` and `skill_env_sync_status` in `.unigov/state.db` with per-skill locking, atomic `os.replace()`, TOCTOU artifact rechecks, crash recovery (`reconcile_incomplete_promotions`), and rollback. `audit_triple_env_parity()` verifies SHA-256 bit-parity across `~/.gemini/config/skills/`, `~/.gemini/antigravity/skills/`, and `~/.gemini/antigravity-ide/skills/`.
5. **Fail-Closed Script Execution (`runner.py`)** — `run_skill_script()` confines execution strictly inside a skill's `scripts/` directory (`_resolve_confined_script_path()`, blocking path traversal and absolute paths) and delegates exclusively to a `UniExecAdapter` (`UniExecEngineAdapter` / `create_bwrap_uniexec_adapter()`). Direct unsandboxed `subprocess` execution is removed.
6. **Learning, Synthesis & Diagnostics (`learner.py`, `learning_lifecycle.py`, `elevate.py`, `forge.py`, `upgrader.py`, `cli_ops.py`)** — Supports lesson distillation, learning proposal ledgers, convergence gating (`elevate_skill_to_100_percent`), new skill synthesis, and `doctor` diagnostics.

---

## Key Invariants & Honest Limitations

- **Law-000 & Frontmatter Invariants (`invariants.py`, `linter.py`)**: Enforces YAML 1.2 frontmatter validity, canonical skill IDs (`^[a-z0-9][a-z0-9_-]{1,127}$`), and SemVer (`validate_semver`).
- **Human-Only Governance Approval (`contracts/lifecycle.py`)**: `GOVERNANCE_APPROVED` transitions reject machine/bot approver IDs (`_MACHINE_APPROVER_IDS`: `unigov-policy-engine`, `policy-engine`, `system`, `auto`, `bot`, `agent`).
- **Fail-Closed Script Sandbox**: If `uniexec` or Bubblewrap (`bwrap`) / delegated cgroup isolation is unavailable (`create_bwrap_uniexec_adapter()` returns `None` and no adapter is configured via `configure_uniexec_adapter()`), `run_skill_script()` refuses to execute scripts.
- **Keyword-Based Routing**: `route_skills_for_task()` uses deterministic keyword/slug overlap and stop-word filtering rather than dense vector embeddings; queries with zero lexical overlap against skill names, descriptions, or categories return `[]`.

---

## Installation & CLI Usage

```bash
cd packages/uniskill
pip install -e .
```

CLI entrypoint `uniskill` ([src/uniskill/cli.py](src/uniskill/cli.py)):

```bash
# Catalog & health
uniskill status
uniskill doctor

# Routing & token economizing
uniskill route "Barcode scanning with CameraX"
uniskill extract camera1-to-camerax --blueprint-only
uniskill extract camera1-to-camerax --invariants-only

# Dynamic convergence & multi-skill composition
uniskill ensure "Barcode scanning with CameraX" --skill camera1-to-camerax
uniskill compose edge-to-edge camera1-to-camerax --max-tokens 2500

# Trust & parity audit
uniskill sync
uniskill trust --help
```

---

## Tests

```bash
PYTHONPATH=packages/uniskill/src pytest packages/uniskill/tests -q
```

Test suites live under [tests/](tests/), including [tests/contracts/](tests/contracts/), [tests/regression/](tests/regression/), and [tests/security/](tests/security/).
