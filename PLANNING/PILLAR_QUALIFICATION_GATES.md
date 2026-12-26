# UniForge Pillar Qualification Gates (10/10 Standard)

**Status:** LOCKED CONSTITUTIONAL STANDARD
**Scope:** All 11 current pillars and every future (`11 + N`) pillar in the UniForge Sovereign Monorepo.

---

## 1. The 11 + N Future-Proof Rule

Every current (**11**) and future (**12+**) sovereign pillar **MUST** live as an isolated, installable package under `packages/<pillar>/`:

1. `unigov` — Governance, Task DAG, Invariant Locking
2. `uniskill` — Surgical Skills Router & Learning Lifecycle
3. `unimemory` — 5-Tier Cognitive Memory & Graph Intelligence
4. `univerify` — Z3 SMT & Law-000 Verification Gatekeeper
5. `uniexec` — Sandboxed Bubblewrap / Cgroup v2 Micro-Execution
6. `unibus` — Real-Time Unix Domain Socket IPC & Blackboard
7. `uniwatch` — Inotify Sentinel & AST Syntax Watchdog
8. `councils` — Unified Sovereign Councils (Specialists, Structural AST/Taint, 5 Living Councils, MCTS & Sandbox PoC Verifier — merged from legacy `triad` + `deliberation`)
9. `ui_designer` — Sovereign UI/UX Intelligence & Android Compose Compiler
10. `unireview` — Multi-Dimensional Code Quality Review & Auto-Fix Loop
11. `unitie` — Temporal Intelligence & Software Evolution Engine (promoted after `UF-TIE-00`..`UF-TIE-08`)

`src/uniforge/` is strictly the **composition & CLI shell** (`cli.py`, `doctor.py`, adapters, and backward-compatibility shims). New domain engines must never be added directly into `src/uniforge/`.

---

## 2. The 7 Core Pillar Qualification Gates

A capability qualifies as a UniForge Pillar **only** if it passes all 7 gates:

| Gate | Requirement | Enforcement |
| :--- | :--- | :--- |
| **Gate 1: Orthogonal Domain** | Owns a single, non-overlapping responsibility with clear boundaries against all existing pillars. | Architecture review + ADR |
| **Gate 2: Standalone Package & Typed Contract** | Lives in `packages/<pillar>/` with `pyproject.toml`, `README.md`, `src/<pkg>/`, and typed Pydantic/dataclass contracts. | `tests/test_pillar_gates.py` |
| **Gate 3: Acyclic DAG / Zero `uniforge` Imports** | **ZERO** `from uniforge` or `import uniforge` inside `packages/<pillar>/src/` (or package source). Cross-cutting integrations use dependency injection / protocols. | `tests/test_pillar_gates.py` + `check_dependency_dag()` |
| **Gate 4: Independent Offline Test & Lint Suite** | `packages/<pillar>/tests/` contains `test_*.py` runnable standalone with `PYTHONPATH=packages/<pillar>/src` and passes `ruff check --select E9,F63,F7,F82`. | `tests/test_pillar_gates.py` + CI |
| **Gate 5: Law-000 & Scope/Security Boundary** | Zero `@Suppress`, zero `# type: ignore`, zero mock passes, explicit project/workspace scope isolation. | `univerify` + `unireview` |
| **Gate 6: Graceful Degradation / Safe Fallback** | Missing optional tools (e.g. Android SDK, external MCP servers, cgroup v2) fail closed or degrade honestly without crashing callers. | Unit & integration tests |
| **Gate 7: Monorepo CI + README + ADR Registration** | Dynamically discovered and tested in `.github/workflows/monorepo-ci.yml`, documented in `packages/<pillar>/README.md`, and registered in monorepo docs/ADRs. | `.github/workflows/monorepo-ci.yml` + `tests/test_pillar_gates.py` |

---

## 3. Incubation -> Promotion Gate (Rule of Three)

New capabilities **MUST NOT** be promoted to `packages/<pillar>/` prematurely:
1. Incubate inside an explicitly ADR-authorized `research/<candidate>/` directory or an existing pillar while the domain boundary is still evolving (preserving `src/uniforge/` strictly as the composition & CLI shell).
2. Graduate to a standalone `packages/<pillar>/` package only after being proven across **>= 2 real workflows or projects** with a stable, typed public contract.

---

## 4. Automated Size, Coupling & Blast-Radius Thresholds

1. **Minimum Size & Surface**: Non-test Python source inside `packages/<pillar>/src/` must be **>= 150 LOC** and export **>= 2 public symbols** (classes or functions). No 100-line helper packages.
2. **Maximum Cross-Pillar Coupling**: A single pillar's non-test source may import from **<= 4 other `packages/*` pillars** (`unigov`, `unimemory`, etc.). Higher fan-out belongs in `src/uniforge/` orchestration, not inside a pillar.
3. **Failure-Blast-Radius Isolation**: Failure or unavailability of one pillar must never crash unrelated callers without graceful fallback (enforced via dependency injection, optional runtime probes, and fail-closed contracts).
4. **Minimum Justification Threshold**: Must own **distinct persistent state / lifecycle** OR serve **2+ independent consumers** across the monorepo.

---

## 5. Sunset / Merge-Back Rule

When a pillar is superseded, redundant, or falls below the justification threshold:
1. Mark the package `DEPRECATED` in its `README.md` and `pyproject.toml` with a target removal version.
2. Migrate all callers to the canonical replacement (Anti-Khichdi Single Source of Truth).
3. Remove `packages/<pillar>/` and its compatibility shims in a single atomic commit once `grep -rn "<pillar>" src/ packages/ tests/` is clean.
