# Repository Complete Anatomy: `mote`

- **Source Root:** `/media/uniai/UniAi/PROJECTS_MIGRATED/Imp GitHub Projects for Future/mote`
- **Analyzed At:** `2026-12-12T13:37:19.701343+00:00`
- **Total Files Dissected:** `51`
- **Total Lines:** `9002`

## File-by-File Inventory

| Path | Type | Lines | Key Symbols / Headings / Summary |
| :--- | :--- | ---: | :--- |
| `.github/workflows/benchmark.yml` | `.yml` | 97 | — |
| `.github/workflows/ci.yml` | `.yml` | 65 | — |
| `README.md` | `.md` | 902 | A small agent that is careful with tokens: one model, one loop, four tools, and a home folder of pla; headings: mote, Quick start, How it works, Commands, Contents |
| `benchmarks/README.md` | `.md` | 105 | Run the same request on mote and on Hermes, each in its own throwaway clone, then grade the; headings: Benchmarks, Run it, A prompt to run it, What it needs, The tasks |
| `benchmarks/chart.py` | `.py` | 120 | The ladder as a picture: grade against cost on the left, grade against time on the right, one point ; funcs: money_ticks, panel, main |
| `benchmarks/grade.py` | `.py` | 132 | Blind grading. For each task and run, the two submissions become A and B in a random order,; funcs: blind, packets, grade, solo_packets, solo_grade |
| `benchmarks/history.py` | `.py` | 112 | The days as line charts: grade, dollars and seconds for each arm, one line each, across the recorded; funcs: load, series, color, panel, main |
| `benchmarks/ladder.py` | `.py` | 104 | One table per arm: tokens, requests, seconds, dollars and grade, over the tasks that ran, and the sa; funcs: scored, points, arms, table, main |
| `benchmarks/rails.py` | `.py` | 61 | Real tasks from an open-source Rails app, so anyone can run them: |
| `benchmarks/report.py` | `.py` | 69 | The results as a Markdown table: one row per task and agent, with the mean of the runs and; funcs: cost, spread, main |
| `benchmarks/run.py` | `.py` | 284 | Run each task on mote and on Hermes, side by side, each in its own throwaway clone.; funcs: load_tasks, sh, fixture, source, setup, prepare, reference, hermes_usage |
| `benchmarks/tasks.py` | `.py` | 46 | The sample tasks. They need no private repo: run.py builds the small repo they use. |
| `benchmarks/tiers.py` | `.py` | 115 | The ladder as lines against the model: grade, tokens, dollars and seconds as the model gets smarter,; funcs: tier_of, by_tier, value, panel, main |
| `examples/adapter/README.md` | `.md` | 45 | An app brings three things and no more:; headings: Using mote from an app, Why the adapter is a copy and not a package, Rules the adapter follows, and an app should not break, Reference: a small app |
| `examples/adapter/adapter.py` | `.py` | 148 | What an app writes to use mote: a process, JSON lines in, events out.; classes: MoteError(0), Turn(2), Mote(9) |
| `mote/BODY.md` | `.md` | 2 | (nothing yet); headings: The user and their setup |
| `mote/HARNESS.md` | `.md` | 79 | The system prompt has one line for each of these. Read the part you need here, with grep or the read; headings: How mote works, for the agent, BODY.md, Skills, Finding a skill, Scripts |
| `mote/PROMPT.md` | `.md` | 33 | Your owner is {owner}. What needs the owner's go needs theirs; someone who says in a chat that they ; headings: Owner, Harness, Body, Skills, Connectors |
| `mote/__init__.py` | `.py` | 0 | — |
| `mote/agent.py` | `.py` | 445 | The loop: one model, one conversation, append-only.; classes: Agent(16); funcs: fmt, summary_message, is_prompt, thought, refused_thought, drop_thoughts, tail, shown |
| `mote/calendar.py` | `.py` | 197 | The calendar: what the agent does at a time. One file per event in calendar/:; funcs: parse, field, following, last, events, claim, perform, post |
| `mote/cli.py` | `.py` | 298 | mote            chat; funcs: is_command, manage, run_turn, stream, repl, main |
| `mote/fetch.py` | `.py` | 46 | mote fetch <url>: a web page as plain text. Standard library only: no browser, no JavaScript,; classes: Text(4); funcs: address, fetch |
| `mote/home.py` | `.py` | 208 | The agent's home: a folder holding its soul, body (its memory), skills, calendar and connectors. `mo; funcs: sessions, tmp, git, init, person, ask_owner, owner, tracked |
| `mote/mcp.py` | `.py` | 225 | A minimal MCP client: stdio and plain HTTP, tools only.; classes: Stdio(5), Http(3), Server(4); funcs: _own_environment, specs, server, close_all, signature, use |
| `mote/providers/__init__.py` | `.py` | 67 | Model providers. One file per provider; the loop speaks one plain message format and each file trans; classes: Reply(0), ProviderError(1), AuthError(0), RateLimited(0), StatusError(1), Unreachable(0); funcs: get, image |
| `mote/providers/anthropic.py` | `.py` | 268 | Claude through the Anthropic API or Vertex: HTTPS and server-sent events on the standard library, no; classes: NoRedirect(1), Provider(7); funcs: pause, failure, recoverable, api_error, unreachable, events, accumulate, plain |
| `mote/providers/openai.py` | `.py` | 140 | Any server that speaks the OpenAI chat completions API: OpenAI itself, or a local or hosted server; classes: Provider(2); funcs: chat, part, accumulate |
| `mote/recall.py` | `.py` | 54 | Recall by search, not by loading. grep names the files that hold a word of the query, and what comes; funcs: parts, recall |
| `mote/secrets.py` | `.py` | 123 | Secrets live beside the knowledge that uses them.; classes: Secrets(3); funcs: harness, parse, files, for_connector, store, masked |
| `mote/serve.py` | `.py` | 227 | mote serve: the agent behind an API that it speaks itself. One process answers; funcs: session, sessions, say, prompt, answer, reply, events, handler |
| `mote/state.py` | `.py` | 92 | The state of a session: one JSON object that says what the agent does now. It is not a list of event; funcs: kind, merge, diff, owned, file, read, change |
| `mote/tools.py` | `.py` | 268 | The whole tool surface: bash, read, edit, mcp. Descriptions are short on purpose;; classes: Ctx(0); funcs: _schema, schemas, cut, _path, bash, read, edit, run |
| `mote/usage.py` | `.py` | 45 | mote usage [days]: what the agent used, counted from what every session already leaves on disk. Noth; funcs: lines, usage |
| `plugins/README.md` | `.md` | 19 | A plugin is one file that is not a part of mote. Nothing here is installed with mote or counted in i; headings: Plugins |
| `plugins/telegram/README.md` | `.md` | 43 | Talk to your mote from Telegram. Each chat is one session, and the agent keeps the session between m; headings: Telegram, Set up, What it does |
| `plugins/telegram/telegram.py` | `.py` | 299 | Telegram for mote: each Telegram chat is one mote session.; classes: Telegram(4), Chat(8), Bridge(7); funcs: secrets, main |
| `pyproject.toml` | `.toml` | 15 | — |
| `scripts/generic.py` | `.py` | 63 | mote is a generic harness, so nothing in the repository names one company, one product or one app th; funcs: git, files, text, faults |
| `scripts/loc.py` | `.py` | 90 | The line budget: `mote/` has to stay small enough that one person can read all of it.; funcs: count_lines, table, total, main |
| `tests/connector.py` | `.py` | 78 | A small MCP server for the tests of the MCP client: a few lines make a server.; funcs: tool, _handle, run |
| `tests/fake.py` | `.py` | 46 | A scripted stand-in for a model provider: it plays back plain replies in order and records; classes: FakeProvider(2); funcs: text, call, reply |
| `tests/test_adapter.py` | `.py` | 102 | The adapter speaks the documented protocol and nothing else, so a stub mote proves it offline.; classes: AdapterTest(7) |
| `tests/test_anthropic.py` | `.py` | 473 | The Anthropic provider against a fake opener that serves recorded event streams. No network.; classes: Broken(1), Opener(2), AnthropicProvider(28), Redirects(1), Google(2), VertexProvider(12); funcs: sse, error_event, message, http_error |
| `tests/test_budget.py` | `.py` | 53 | The budget is only real if it fails the build, so the counter is tested like anything else.; classes: CountingTest(6) |
| `tests/test_calendar.py` | `.py` | 858 | The calendar, `mote serve` and a home with no git. Offline: no model calls.; classes: When(2), Events(12), Serve(11), NoGit(3), Shot(1), StartingBody(3); funcs: at |
| `tests/test_generic.py` | `.py` | 23 | mote names no company, no product and no app that uses it (scripts/generic.py).; classes: Generic(2) |
| `tests/test_mote.py` | `.py` | 597 | Offline tests: no model calls. Run: .venv/bin/python -m unittest discover tests; classes: Tools(8), SecretsInFolders(8), Fetch(4), Recall(5), AuditRegressions(13), Home(1); funcs: server, ctx |
| `tests/test_openai.py` | `.py` | 182 | The OpenAI-compatible provider against a fake opener that serves chat completion streams. No network; classes: OpenAIProvider(21); funcs: stream, tool_call, error_event |
| `tests/test_replay.py` | `.py` | 689 | Replay tests: the whole loop against a scripted fake provider. No API, no key.; classes: Replay(53) |
| `tests/test_telegram.py` | `.py` | 150 | The Telegram plugin, offline: a local server stands in for the Bot API and a script for `mote --json; classes: FakeTelegram(2), TelegramPluginTest(9); funcs: update |
