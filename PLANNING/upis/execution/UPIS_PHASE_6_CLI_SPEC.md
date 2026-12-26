# UPIS Phase 6 Operational CLI Specification

**Mount Points:**
- `uniforge upis ...` (`src/uniforge/cli.py`)
- `unimemory upis ...` (`packages/unimemory/src/unimemory/cli.py`)
- Shared implementation: `packages/unimemory/src/unimemory/project_intelligence/cli.py`

---

## Implemented Command Families
| Command | Purpose & Flags | Verified Exit / Output |
| :--- | :--- | :--- |
| `uniforge upis register <project_id> <project_root> [--name] [--storage] [--json]` | Register project & bootstrap isolated DB | Exit `0`, JSON tested |
| `uniforge upis impact <project_id> <input_type> <input_reference> [--raw-text] [--max-depth] [--storage] [--json]` | Deterministic `I0`–`I5` blast radius across 10 dimensions | Exit `0`, JSON tested |
| `uniforge upis simulate <project_id> <simulation_input> [--storage] [--json]` | Dry-run architecture simulation (`persistent_mutation=false`) | Exit `0` valid, Exit `2` invalid input |
| `uniforge upis trace <project_id> [--project-root] [--state] [--storage] [--json]` | 9-state requirement traceability & orphan audit | Exit `0`, JSON tested |
| `uniforge upis context recall <project_id> <query> [--top-k] [--as-of-valid] [--as-of-tx] [--storage] [--json]` | 7-layer scoped `ProjectContext` recall | Exit `0`, `selected_entities` JSON tested |
| `uniforge upis proposal list <project_id> [--status] [--storage] [--json]` | List project proposals | Exit `0` |
| `uniforge upis proposal show/review <project_id> <proposal_id> [--storage] [--json]` | Inspect proposal details, diff, blockers | Exit `0` (`2` if missing) |
| `uniforge upis proposal validate <project_id> <proposal_id> [--storage] [--json]` | Check integration readiness gates | Exit `0` valid, Exit `1` blocked |
| `uniforge upis proposal approve/reject/defer <project_id> <proposal_id> --actor-id ... [--actor-type] [--rationale] --yes [--storage] [--json]` | Human-only governance transitions (`--yes` confirmation mandatory; agent IDs rejected) | Exit `0` valid, Exit `2` missing `--yes`, Exit `3` unauthorized actor |
| `uniforge upis proposal integrate <project_id> <proposal_id> [--project-root] --yes [--storage] [--json]` | Atomic approved integration into `project_knowledge` | Exit `0`, `INDEXED` JSON tested |
| `uniforge upis doctor <project_id> [--storage] [--bus-db] [--json]` | Read-only diagnostics across DB, isolation, engines, UniBus, events, and Global layer | Exit `0` healthy, Exit `2` missing DB/project |
