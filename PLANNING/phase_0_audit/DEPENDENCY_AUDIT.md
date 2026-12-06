# DEPENDENCY AUDIT — Packaging Declarations, Import Graph & Clean-Env Install

| Audit Method | Scope | Outcome |
| :--- | :--- | :--- |
| **`pyproject.toml` Inspection** | Root + 9 packages (`tomllib`) | **6 of 10 manifests omit internal sibling deps** |
| **AST Cross-Package Import Graph** | All non-test `.py` files under `src/` & `packages/` | **1 circular cycle confirmed (`unigov <-> uniskill`)** |
| **Isolated Offline `uv venv` Install** | `uniexec`, `uniwatch`, root `uniforge` | **3/3 failed offline without pre-cached `hatchling`/wheels** |

---

## 1. Declared vs Actual Package Dependency Table

| Package | Version | Declared `dependencies` (`pyproject.toml`) | Actual AST Cross-Package Imports | Match? |
| :--- | :---: | :--- | :--- | :---: |
| `uniforge` (root) | `1.0.0` | `typer>=0.9.0`, `rich>=13.0.0`, `pydantic>=2.0.0` | `unibus`, `unigov`, `unimemory`, `univerify`, `uniwatch` | **NO** |
| `unigov` | `0.9.4` | `typer`, `rich`, `textual`, `pydantic`, `google-genai`, `pytest` | `unibus`, `uniexec`, `unimemory`, `uniskill`, `univerify`, `uniwatch` | **NO (Cycle)** |
| `uniskill` | `2026.1.0` | `typer`, `rich`, `pyyaml`, `pydantic` | `unigov` (`cli.py:301`) | **NO (Cycle)** |
| `unimemory` | `2026.1.0` | `typer`, `rich`, `pydantic` | `[]` | **YES** |
| `univerify` | `2026.1.0` | `typer`, `rich`, `pydantic` | `[]` | **YES** |
| `uniexec` | `2.0.0` | `[]` (intentionally dependency-free) | `unibus`, `unimemory`, `univerify` (lazy in `adapters.py`) | **Optional** |
| `unibus` | `2026.1.0` | `typer`, `rich`, `pydantic` | `[]` | **YES** |
| `uniwatch` | `2026.1.0` | `typer`, `rich`, `pydantic`, `univerify`, `unimemory`, `unibus` | `unibus`, `unimemory`, `univerify` | **YES** |
| `triad` | `2026.1.0` | `typer`, `rich`, `pydantic`, `z3-solver` | `unibus`, `uniexec`, `unimemory`, `univerify`, `uniwatch` | **NO** |
| `deliberation` | `2026.1.0` | `typer`, `rich`, `pydantic` | `unibus`, `uniexec`, `unimemory`, `univerify` | **NO** |

---

## 2. Dependency Graph & Circular Import Evidence

```text
                        +------------------+
                        |    uniforge      |
                        +--------+---------+
                                 |
         +-----------------------+-----------------------+
         v                                               v
  +--------------+  31 cross-imports (uniskill.*) +--------------+
  |    unigov    | =============================> |   uniskill   |
  |              | <============================= |              |
  +------+-------+   1 import: cli.py:301         +--------------+
         |              (from unigov.doctor)
         +------------+-------------+--------------+
                      v             v              v
              +-----------+  +------------+  +-----------+
              | unimemory |  | univerify  |  |  unibus   |
              |  (Leaf)   |  |   (Leaf)   |  |  (Leaf)   |
              +-----------+  +------------+  +-----------+
```

```mermaid
flowchart TD
    R["uniforge"] --> G["unigov"]
    G -->|"cli/executor/mcp/sentinel"| S["uniskill"]
    S -->|"cli.py:301 (CYCLE)"| G
    G --> M["unimemory (Leaf)"]
    G --> V["univerify (Leaf)"]
    G --> B["unibus (Leaf)"]
    G --> W["uniwatch"]
    G --> X["uniexec v2"]
    W --> M
    W --> V
    W --> B
```

---

## 3. Exact Call Sites of Undeclared Imports & Cycle

### 3.1 Circular Dependency (`unigov <-> uniskill`)
- **`uniskill -> unigov` (Single Breaking Site):**
  - `packages/uniskill/src/uniskill/cli.py:301` (`from unigov.doctor import ...`)
- **`unigov -> uniskill` (Sample Sites out of 31 `unigov` cross-imports):**
  - `packages/unigov/src/unigov/cli.py:642` (`uniskill.sync`), `:1809` (`uniskill.cli`)
  - `packages/unigov/src/unigov/doctor.py:118` (`uniskill.sync`)
  - `packages/unigov/src/unigov/executor.py:510,511,624,625,668,669,683` (`uniskill.router`, `economizer`, `registry`, `learner`)
  - `packages/unigov/src/unigov/mcp.py:320,328,335,342,350,351,358,366`
  - `packages/unigov/src/unigov/sentinel.py:111,169` (`uniskill.invariants`, `upgrader`)

### 3.2 Root `src/uniforge/` Undeclared Sibling Imports (24 sites)
- `src/uniforge/activator.py:140,145,150,151,188,208,223` -> `unigov.*`, `unimemory.engine`, `univerify.gatekeeper`, `uniwatch.engine`
- `src/uniforge/android_engine.py:327` -> `univerify.invariants`
- `src/uniforge/cli.py:430,824,852,870,886,909` -> `unigov.researcher`, `unigov.screen_renderer`
- `src/uniforge/design_engine.py:374,777` -> `unimemory.engine`, `unigov.screen_renderer`
- `src/uniforge/doctor.py:133` -> `unigov.doctor`
- `src/uniforge/invention_engine.py:169` -> `unigov.researcher`
- `src/uniforge/planner.py:292` -> `unigov.db`
- `src/uniforge/review_engine.py:11` -> `univerify.invariants`
- `src/uniforge/task_engine.py:306,365,408` -> `unibus.bus`
- `src/uniforge/workspace.py:17` -> `unigov.db`

---

## 4. Clean Isolated Environment Install Test Results

Executed in an ephemeral directory using `uv venv --python 3.12` and `uv pip install --offline --no-build-isolation`:
```text
[uniexec]  install_rc=1 import_rc=1 err=or `uv pip install hatchling` into the environment and re-run with `--no-build-isolation`.
[uniwatch] install_rc=1 import_rc=1 err=hint: Packages were unavailable because the network was disabled.
[root]     install_rc=1 import_rc=1 err=hint: Packages were unavailable because the network was disabled.
```
Also tested `python -m venv` + `pip install --no-deps --no-build-isolation`:
- `uniexec clean install rc: 2` (`BackendUnavailable: Cannot import 'hatchling.build'`).
- `root clean install (--no-deps) rc: 2`.

**Root Cause Analysis:**
1. All `pyproject.toml` files rely on `hatchling>=1.25,<2` (`build-system`), which is absent from a fresh Python stdlib `venv` in offline mode.
2. Root `pyproject.toml` and `unigov`/`triad`/`deliberation` omit internal sibling packages, so even in an online clean `venv`, installing `uniforge` alone will not install `unigov`, `unimemory`, `univerify`, `unibus`, `uniwatch`, `uniexec`, `triad`, or `deliberation`.

---

## 5. Remediation Targets for Phase 1
1. Remove `packages/uniskill/src/uniskill/cli.py:301` dependency on `unigov.doctor` (invert or move shared parity helper into `uniskill`) to restore a strict **package DAG**.
2. Add explicit workspace/optional dependency groups in root `pyproject.toml` and sibling `pyproject.toml` files, plus a monorepo lockfile / `uv` workspace or offline wheelhouse script.
