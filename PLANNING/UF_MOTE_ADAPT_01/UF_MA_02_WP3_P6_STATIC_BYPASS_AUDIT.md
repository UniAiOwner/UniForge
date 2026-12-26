# UF-MA-02 WP-3 P6 — Repository-Wide Static Bypass Closure Audit

**Directive:** `UF-MA-02-WP3-P4-P8-MASTER-EXEC-01`  
**Campaign:** `UF-MOTE-ADAPT-01`  
**Execution Timing:** Executed **after** final P4/P5 source edits (`sentinel.py`, `cli.py`)  
**Phase Status:** `PASS` (`0` unauthorized direct-write or auto-sync bypasses found)

---

## 1. Scan Scope & Methodology

- **Roots Scanned:** `src/` and `packages/` (all `.py` production files; excluded `tests/`, `__pycache__/`, `.venv/`, `build/`, `dist/`).
- **Method:** Python `ast.parse()` + `ast.walk()` call-site classification for `write_text`, `write_bytes`, `replace` (`os.replace`), `rename`, `copy`, `copytree`, `move`, `confined_write_text`, `sync_skill_to_all_environments`, `sync_all_skills_across_environments`, and `request_environment_sync`, cross-checked with `rg`.
- **Total AST Hits Evaluated:** `40` hits across `src/` and `packages/`.

## 2. Classified Write & Sync Inventory

| File & Line | Operation | Classification | Authority / Closure |
| :--- | :--- | :--- | :--- |
| `packages/uniskill/src/uniskill/promotion_engine.py:168` | `os.replace(tmp_path, target)` | **WP-2 authorized canonical promotion / candidate staging / rollback** | Sole canonical promotion authority (`DurablePromotionEngine`) |
| `packages/uniskill/src/uniskill/forge.py:137, 161` | `skill_file.write_text(...)`, `val_script.write_text(...)` | **Initial skill creation with target-absence guard** | Blocked on existing skill (`EXISTING_SKILL_OVERWRITE_PROHIBITED`) |
| `packages/uniskill/src/uniskill/forge.py:204` | `sync_skill_to_all_environments(...)` | **Governed environment sync** | Explicit opt-in `sync=True` only; fails closed without `state_db_path` + `authorization_decision_id` |
| `packages/uniskill/src/uniskill/sync.py:117, 124, 127, 135, 279, 319` | `shutil.copytree`, `os.replace`, `request_environment_sync` | **Governed environment sync** | Requires canonical SHA-256 + UniGov DB decision + TOCTOU re-hash |
| `packages/uniskill/src/uniskill/cli.py:116` | `request_environment_sync(...)` | **Governed environment sync** | Requires `--skill` & `--decision-id` |
| `packages/unigov/src/unigov/sentinel.py:252, 323, 333` | `confined_write_text(...)`, `state_file.write_text(...)` | **Explicitly documented unrelated behavior** | Non-`SKILL.md` workspace `@Suppress`/Devanagari heal & `.unigov/sentinel_state.json`; `SKILL.md` routes to governed `upgrade_skill_file()` proposal staging |
| `packages/unigov/src/unigov/executor.py:435` | `confined_write_text(...)` | **Explicitly documented unrelated behavior** | Task file mutation under UniGov task engine; never writes canonical skills |
| `packages/unigov/src/unigov/cli.py:72, 490, 1098, 1185, 1417, 1828` | `write_text` / `write_bytes` | **Explicitly documented unrelated behavior** | Diagrams, systemd unit, workflow YAML, JSON export, PNG screenshot |
| Remaining 21 hits (`str.replace`, `datetime.replace`) | In-memory string/datetime transforms | **Non-filesystem operation** | Zero disk mutation |

## 3. Automatic Sync Closure Confirmation

- `packages/unigov/src/unigov/sentinel.py`: `0` calls to `sync_skill_to_all_environments` (alert-only `_record_skill_drift()`).
- `packages/unigov/src/unigov/cli.py`: `0` calls to `sync_all_skills_across_environments` (alert-only `PARITY_DRIFT_OBSERVED`).
- `upgrader.py`, `elevate.py`, `learner.py`: `0` calls to `sync_skill_to_all_environments` and `0` direct writes to canonical `SKILL.md` or `LESSONS_LEARNED.md`.
