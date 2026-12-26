# UniForge Antigravity App Optimization Plan (v2)

> **Goal:** Upgrade UniForge from a CLI-centric toolset into a first-class **Antigravity App** integration with an interactive MCP App UI (`ui://uniforge/dashboard`), unified MCP tools, clean plugin packaging, and zero stale `PYTHONPATH` drift.

---

## Plan Self-Rating Evolution

| Version | Score | Assessment |
| :--- | :---: | :--- |
| **Draft 1** | 7.4 / 10 | Missing `@modelcontextprotocol/ext-apps` SDK, `aux_pane`/`global` entrypoints, `{}` input contract, `visibility: ["app"]` split, `1 MiB` payload cap, and `unigov-sovereign-mcp` deduplication. |
| **Plan v2** | **9.8 / 10** | Addresses all 5 architectural gaps with SEP-1865 MCP App compliance, clean plugin packaging, and full verification. (`-0.2` residual risk: live Antigravity UI iframe rendering requires manual visual check in Antigravity App after headless JSON-RPC verification.) |

---

## Phase 1: Fix Stale MCP Paths & Preserve `uniforge doctor` (Zero-Breakage Baseline)
1. Audit `~/.gemini/config/mcp_config.json` where `unigov-sovereign-mcp` currently points to legacy standalone `/media/uniai/UniAi/PROJECTS_MIGRATED/unigov/src` instead of `UniForge/packages/*/src`.
2. Update `unigov-sovereign-mcp` `PYTHONPATH` in `~/.gemini/config/mcp_config.json` to point to `UniForge/packages/*/src` and `UniForge/src` (keeping all `32` existing `unigov` tools and `uniforge doctor` 20/20 green).

## Phase 2: Native UniForge MCP Server (`src/uniforge/mcp_server.py`)
Create a dedicated stdio MCP server for UniForge (`python -m uniforge.mcp_server`) exposing:

1. **Dashboard Tool (App Entrypoint):**
   - `uniforge_dashboard(workspace: str | None = None)`
   - `_meta`:
     - `"ui": {"resourceUri": "ui://uniforge/dashboard"}`
     - `"com.google.antigravity/ui": {"entrypoints": [{"type": "aux_pane", "title": "UniForge"}, {"type": "global", "title": "UniForge"}]}`
   - Supports empty `{}` input (defaults to active workspace), returning both `content` (concise summary for model) and `structuredContent` (compact JSON `< 1 MiB` for UI: 20-pillar doctor summary, Task DAG counts, UniReview UQI, active constraints).
2. **Model-Callable Tools:**
   - `uniforge_activate(workspace: str | None = None)`
   - `uniforge_doctor(workspace: str | None = None)`
   - `uniforge_unireview(target: str = ".", workspace: str | None = None)` (returns compact summary `< 1 MiB` in `structuredContent`)
   - `uniforge_resume(workspace: str | None = None)`
   - `uniforge_web_audit(workspace: str | None = None)`
   - `uniforge_design_audit(workspace: str | None = None)`
3. **App-Only Action & Drill-Down Tools (`_meta: {"ui": {"visibility": ["app"]}}`):**
   - `app_run_doctor(workspace: str | None = None)`
   - `app_run_unireview(target: str = ".", workspace: str | None = None)`
   - `app_activate_workspace(workspace: str | None = None)`
   - `app_get_unireview_details(target: str = ".", offset: int = 0, limit: int = 50)` (prevents hitting the `1 MiB` trajectory cap on large repos)

## Phase 3: SEP-1865 MCP App UI (`ui://uniforge/dashboard`)
1. Build the UI using the official `@modelcontextprotocol/ext-apps` SDK (`App` + host theme integration) — **never** a hand-written `postMessage` bridge.
2. Bundle into a single self-contained HTML document (`src/uniforge/mcp_app_assets/dashboard.html`, `< 10 MiB`, zero external CDN scripts/styles) served at `ui://uniforge/dashboard` with MIME type `text/html;profile=mcp-app` and `_meta={"ui": {"prefersBorder": False}}`.
3. **UI Panels:**
   - **Health Banner:** 20-Pillar Doctor status + `unigov-watcher.service` + `UNIFORGE_NORTH_STAR` status.
   - **Task DAG:** `COMPLETED` / `READY` / `BLOCKED` counts + ready task list.
   - **Quality (UniReview):** Package UQI + paginated findings drill-down via `app_get_unireview_details`.
   - **1-Click Actions:** `Activate`, `Run Doctor`, `Run UniReview` wired to `visibility: ["app"]` tools.

## Phase 4: Native Antigravity Plugin Packaging (`~/.gemini/config/plugins/uniforge/`)
1. Create `~/.gemini/config/plugins/uniforge/`:
   - `plugin.json` (Antigravity v1 plugin schema: `name`, `displayName`, `version`, `suggestedPrompts`, `keywords`).
   - `mcp_config.json` (pointing to UniForge `.venv`/Python using `${PLUGIN_ROOT}` or dynamic resolution, zero hardcoded user-specific clutter).
   - `skills/uniforge/SKILL.md` & `rules/uniforge-always-active.md` (deduplicated with `~/.gemini/config/rules/uniforge-always-active.md` so Antigravity does not load duplicate conflicting rules).

## Phase 5: Verification
1. **Automated Tests (`tests/test_uniforge_mcp_app.py`):**
   - Stdio JSON-RPC `initialize` -> `tools/list` -> `resources/list` -> `resources/read` (`ui://uniforge/dashboard`, `text/html;profile=mcp-app`).
   - Verify `uniforge_dashboard({})` empty-input contract, `_meta.ui.resourceUri`, `entrypoints`, `visibility: ["app"]`, and `< 1 MiB` payload size guard.
2. **Suite & Health Gates:**
   - `UNICORTEX_BRAIN_MEMORY_DB=/tmp/uniforge_test_brain.db uniforge test`
   - `uniforge doctor` (`20/20` PASS)
   - `uniforge unireview src/uniforge/mcp_server.py` (`0` CRITICAL/HIGH findings)
3. **Live UI Check:** Open `UniForge` from Antigravity App's side pane (`+` menu) / left sidebar to confirm iframe render & host theme alignment.
