# UniMemory 10/10 Cognitive Upgrade Plan (`UniForge 3.0`)

**Target Workspace:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0`
**Scope:** Pure `UniMemory` (`packages/unimemory/`) + `src/uniforge/` cross-pillar wiring & auto-recall. **Zero HTML/SVG/canvas visual bloat.**

---

## 1. Pure `UniMemory` Upgrade (`packages/unimemory/src/unimemory/prompt_memory.py`)
*(Zero `unigov`/`uniforge` imports — preserves `tests/test_pillar_gates.py` 100%)*

- **Streaming `transcript.jsonl` Ingestion:**
  - Line-by-line streaming (`try/except JSONDecodeError` skip-and-count), extracts `<USER_REQUEST>` strictly (strips `<ADDITIONAL_METADATA>` / `<USER_SETTINGS_CHANGE>`), and extracts `tool_calls` subagent prompts (`Prompt`, `Role`, `TypeName`).
- **Noise Folding & Multi-Project Episode Splitting:**
  - `< 10` word turns: `APPROVAL` (`haan|approved|proceed|karo|banao|execute`) folded as `approved_at` edge; `PIVOT/IDEA` (`idea|pivot|ek kaam kro|aisa kr|switch`) retained; `NOISE` (`resume|status|check|test kro`) folded into `ack_count`.
  - Splits episodes on `> 30 min` gap OR tool-call path project change (`/PROJECTS_MIGRATED/<Project>/`).
- **Strict `memory_fts` Namespaces (Zero Duplicate DB):**
  - Indexes into existing `memory_fts(doc_id, tier_name, entity_key, content_text, project)` using isolated `tier_name`s:
    - `unimind_founder_prompt` (Founder prompts & episodes)
    - `unimind_subagent_prompt` (AI-crafted Swarm/subagent prompts — strictly separated)
    - `unimind_plan_node` (deduplicated `PLANNING/` + `dev_logs.txt` plans with lifecycle)
    - `unimind_rejected_pivot` (explicitly rejected ideas/pivots with rationale)
    - `unimind_founder_dna` (distilled Founder working-style & prompting patterns)
- **Deterministic Plan Lifecycle & DNA Extraction:**
  - Accepts optional `completed_tasks` + `dev_logs` + `git_commits` evidence from caller -> marks `IMPLEMENTED` / `APPROVED` (negation-guarded) / `PROPOSED` / `SUPERSEDED` (slug-normalized).
  - Weighted BM25 recall: `recall_prompt_memory(query, role="founder|subagent|plan|pivot|dna|all", project=None, limit=10)` (`IMPLEMENTED 2.0x > dev_logs 1.8x > APPROVED 1.4x > Episode 1.0x > PROPOSED 0.6x > SUPERSEDED 0.2x`).

---

## 2. `UniForge 3.0` Wiring, CLI & Auto-Recall (`src/uniforge/`)
- **`src/uniforge/unimemory_prompt_sync.py`:**
  - Reads `.unigov/state.db` (`readonly=True`), `git log`, `PLANNING/`, `dev_logs.txt`, and `transcript.jsonl` via `rag_ingestion_watermarks` (`content_sha256`/offset so unchanged files are skipped) + `EvidenceIntelligenceEngine.redact_secrets()`.
- **CLI Commands (`unimemory/cli.py` + `src/uniforge/cli_subapps/android_rag_design.py` / `rag`):**
  - `uniforge rag ingest-memory` (or `unimemory sync-prompts`): incremental watermarked ingestion.
  - `uniforge rag recall-memory "<query>" --role founder|subagent|plan|pivot|dna|all --project <name>`
- **Auto-Recall in `src/uniforge/task_engine_runtime.py` (`prepare_antigravity_handoff`):**
  - Automatically attaches matching `rejected_pivots`, `approved_plans`, `founder_dna`, and top `subagent_archetypes` from `UniMemory` into every task handoff packet!

---

## 3. Verification (`pytest`)
- `packages/unimemory/tests/test_prompt_memory.py`:
  - Streaming multi-project transcript, `<USER_REQUEST>` extraction, `< 10` word folding, strict `unimind_founder_prompt` vs `unimind_subagent_prompt` isolation, negation-guarded plan lifecycle, and DNA/rejected-pivot recall.
- `tests/test_unimemory_prompt_sync.py`:
  - Watermark idempotency (`0` re-ingested bytes on repeat), `EvidenceIntelligenceEngine.redact_secrets()`, and `prepare_antigravity_handoff` auto-recall of rejected pivots & approved plans.
- `tests/test_pillar_gates.py`: `0` cycles, `0` `uniforge` imports in `packages/unimemory`.
