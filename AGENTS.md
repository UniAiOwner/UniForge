# UniForge 2.0 Repository Engineering Standards

## Codex + Antigravity Workspace Workflow
- Codex and Antigravity share this repository's `AGENTS.md`; use the same UniForge governance and verification commands from the repository root.
- For project work, first inspect `git status --short`, then run `uniforge activate <project-root>` only when the workspace is not already initialized. Preserve unrelated and untracked user files.
- Prefer focused package checks while iterating (`python -m pytest -q <package>/tests`), then run the root suite and `uniforge evolve docs --strict` before reporting completion.
- Use `uniforge doctor --json` for runtime health and report its checks separately from test results. Do not claim tests ran from doctor status alone.
- Run installed CLI smoke checks against the active Python environment. If a global wrapper points to a stale checkout, repair the wrapper/link to the current environment; do not weaken the repository smoke test to hide it.
- Treat commands that require interactive Codex-only tools (such as `Skill` or `Task`) as unavailable unless the current runtime actually provides them; use repository files and supported CLI tools instead.

## Mandatory README-After-Improvement Invariant
After **any** feature addition, architectural refactor, bug fix, or release gate closure in this repository:
1. **Update Root Documentation**: Update [README.md](README.md) with any changed metrics, CLI commands, capabilities, or release status.
2. **Update Affected Pillar & Sub-Module READMEs**: Every pillar package (`packages/*/README.md`), core orchestrator directory (`src/uniforge/`), and every Python sub-module directory containing `.py` sources must maintain an accurate, honest `README.md` describing:
   - What is **actually implemented and verified** (with exact symbol/file names and test suites),
   - Any **environment gates, external dependencies, or explicit limitations** (no marketing fluff or overclaiming),
   - Direct relative links to sibling/child modules and relevant test suites.
3. **Verify Before Push**: Run `uniforge evolve docs --strict` to confirm 100% README coverage and zero broken relative links, alongside `ruff check` and `pytest`.
