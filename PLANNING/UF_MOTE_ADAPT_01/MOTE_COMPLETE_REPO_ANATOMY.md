# Mote (`slavingia/mote`) — Complete File-by-File Anatomy & UniForge Adaptation Blueprint

**Source Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/Imp GitHub Projects for Future/mote` (`https://github.com/slavingia/mote`)  
**Scope:** 100% of `mote/mote/` source files + `README.md` read and dissected line-by-line.  
**Target Campaign:** `UF-MOTE-ADAPT-01` (UniForge 2.0)

---

## 1. File-by-File Anatomy Inventory

| File | Lines | Core Responsibility | Key Primitives & Invariants |
| :--- | :--- | :--- | :--- |
| `mote/PROMPT.md` | 33 | Dynamic system prompt template | `{owner}`, `{home}`, `{memory}` (top 4k chars of `BODY.md`), `{skills}` count only (never listed), `{connectors}`, `{cwd}`, `{date}`. Built once per session and frozen for provider prompt-cache stability. |
| `mote/HARNESS.md` | 79 | Agent self-documentation | On-demand reference (not injected into every prompt). Covers `BODY.md`, thick `skills/<name>/SKILL.md` (100k–500k chars max), `problems/<name>.md`, `calendar/`, `mote state`, `.env` secrets, `users/<id>.md`, multi-writer `[SILENT]`, `mote` sub-calls, and `Reflection`. |
| `mote/BODY.md` | 2 | Initial empty memory | `# The user and their setup\n(nothing yet)` — durable cross-session facts owned by the agent, separate from `SOUL.md` (owned by user). |
| `mote/home.py` | 208 | Home directory, config, git tracking, prompt assembly | `DEFAULTS`, `init()`, `person(user, most=2000)`, `owner(cfg)` (fails without owner), `track()` / `commit(label)` with `INERT` git flags (`core.fsmonitor=false`, `core.hooksPath=/dev/null`, `commit.gpgSign=false`), `choose()`, `system_prompt()`. |
| `mote/agent.py` | 445 | Single-loop agent execution, compaction, aside reflection | `Agent.turn()`, append-only `.jsonl` transcript with byte offsets (`shown()` + `mote result <byte.idx>`), `SUMMARISE` compaction at `compact_at=100k` keeping `keep_recent=20k` via `tail()`, `drop_thoughts()` on `refused_thought()`, `LEARN` aside turn when `calls >= learn_after (8)`, background command tracking (`_later()`, `_wait()`), `_inbox()` for mid-turn `mote sessions say`. |
| `mote/tools.py` | 268 | Minimal 4-tool surface (`bash`, `read`, `edit`, `mcp`) | `bash()` with `pwd -P` marker + `background_after=120s` promotion, `read()` with `output_cap=8k` line-bounded paging + `.env` masking + image magic-byte check, `edit()` with directory `fcntl.flock` + `os.replace()` + `MOST=500_000` warning, `batch()` parallel execution (sequential if any `edit` present). |
| `mote/recall.py` | 54 | Zero-index windowed Markdown search | `grep -rliIE` across `.md` in `HOME` (excluding `SOUL.md`, `calendar/`, `sessions/`, `.git/`), `parts()` merging nearby hits (`BEFORE=2, AFTER=6`), ranked by distinct term count + density, prepending file header (`HEAD=400` chars). |
| `mote/state.py` | 92 | RFC 7396 merge-patch live state | `.state.json` beside session `.jsonl`, `fcntl.flock` + `os.replace()`, `merge()`, `diff()`, `owned()` (`{"client": ...}` isolation), monotonic `at` timestamp, ACP-aligned `kind()` and `status`. |
| `mote/cli.py` | 298 | CLI dispatcher, `--json` streaming, REPL | `is_command()` disambiguation (prevents prompt words like `mote git push fails` from firing commands), `manage()` subcommands, `stream()` JSONL protocol (`prompt`, `message`, `stop`, `state`), `repl()`. |
| `mote/serve.py` | 227 | OpenAI-compatible HTTP server & session router | `ThreadingHTTPServer`, `POST /v1/chat/completions` (SSE + sync, `TURN` lock), `GET /v1/state` (long-poll `wait`), `PATCH /v1/state` (`client` key only), `sessions()`, `say()`, `hmac.compare_digest` `MOTE_KEY` auth (>=16 chars). |
| `mote/mcp.py` | 225 | Lazy-schema MCP client (Stdio & HTTP) | `_own_environment()` strips `KEY`/`TOKEN`/`SECRET`, `connectors/<name>.env` substitution, `specs()` puts only server names in prompt, `signature()` lists tools on demand, full schema returned only on missing args or call. |
| `mote/secrets.py` | 123 | Scoped `.env` vault & output scrubbing | Hierarchical `.env` (`~/.mote/.env` -> `skills/<name>/.env`), `connectors/<name>.env` isolated to MCP server, mtime-cached `files()`, `Secrets.scrub()` replaces secret values with `$NAME` before model/transcript sees them. |
| `mote/calendar.py` | 197 | Cron / interval / one-shot scheduler | Markdown event files (`when:`, `run:`, `to:`, `model:`), `following()` cron parser, `claim()` with `fcntl.flock` preventing double-runs, `perform()` + `[SILENT]` suppression, `NoRedirect` webhook `post()`. |
| `mote/fetch.py` | 46 | Stdlib HTML-to-text fetcher | `HTMLParser` stripping `script`/`style`/`svg`, 2MB read limit, `https://` scheme enforcement. |
| `mote/usage.py` | 45 | Zero-cost disk usage aggregator | Scans `*-*.jsonl` + `.usage` files for tokens, model latency, tool counts, `mote <cmd>` shell usage, and MCP server calls. |
| `mote/providers/__init__.py` | 67 | Provider-agnostic `Reply` & block contract | `Reply(content, stop, usage)`, opaque block passthrough (thinking signatures), `AuthError`/`RateLimited`/`StatusError`/`Unreachable`. |
| `mote/providers/anthropic.py` | 268 | Stdlib Anthropic & Vertex SSE client | `NoRedirect` (prevents key leakage on 301), `cache_control: ephemeral` on system + conversation tail, adaptive thinking, Google ADC token refresh without `gcloud`, mid-stream retry before first shown token. |
| `mote/providers/openai.py` | 140 | Stdlib OpenAI chat-completions SSE client | Translates opaque loop blocks <-> OpenAI `tool_calls`/`tool` messages, splits image tool results into trailing `user` message, parses `reasoning_content`/`reasoning`. |

---

## 2. Direct Architectural Mapping to UniForge (`UF-MOTE-ADAPT-01`)

| Mote Mechanism | What UniForge Must Adopt (Governed) | Target UniForge Workstream |
| :--- | :--- | :--- |
| `LEARN` aside turn (`learn_after=8`) + `problems/<name>.md` + `users/<id>.md` separation | High-bar reflection threshold (no noise on trivial turns), durable `ErrorEpisode` + `CandidateInvariantRule` SQLite WAL persistence with restart recovery, keeping user preferences separate from project rules. | **`UF-MA-03`** (Durable Reflection Persistence) |
| Frozen `PROMPT.md` + `HARNESS.md` pointer + `recall.py` windowed grep + `mcp.py` lazy schemas | Progressive Context Contract: fixed cache-stable prefix, task-scoped skill/memory windows (no full-vault dump), lazy tool/skill schemas, explicit token budget & retrieval provenance. | **`UF-MA-05`** (Progressive Context Contract) |
| Append-only `.jsonl` + `.usage` + `.state.json` RFC 7396 merge-patch + `mote result <byte.idx>` | Agent Turn Ledger: full turn trace (`Task -> Agent -> Decisions -> Tool Calls -> File Changes -> Tests -> Evidence -> Approval -> Final Status`), whole tool outputs on disk with bounded model view. | **`UF-MA-06`** (Agent Turn Ledger) |
| `mote --json` stream (`prompt`/`message`/`stop`/`state`) + `mote serve` (`/v1/chat/completions`, `/v1/state`) | Unified Invocation Contract across CLI, structured JSON, and MCP with clean `state` patch boundaries. | **`UF-MA-07`** (Unified Invocation Contract) |
| `Secrets.scrub()` + `NoRedirect` + `INERT` git flags | Defense-in-depth secret scrubbing before model/transcript persistence and inert git invocation for workspace isolation. | **`WP-3 P4–P8` / Security Hardening** |
