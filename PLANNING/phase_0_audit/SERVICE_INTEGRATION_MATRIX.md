# SERVICE INTEGRATION MATRIX — Nine Sovereign Pillars & Root Engines

| Audit Dimension | Observed Reality |
| :--- | :--- |
| **Root Orchestrator** | `src/uniforge/` (15 files, 6,735 lines, 24 cross-package imports) |
| **Nine Sovereign Pillars** | `unigov`, `uniskill`, `unimemory`, `univerify`, `uniexec`, `unibus`, `uniwatch`, `triad`, `deliberation` |
| **`uniforge doctor --json`** | `15/15` passed (`unigov-watcher.service` PID `2301`, `136,772` watches, `7,260` facts, `20,404` symbols) |
| **`uniexec doctor --json`** | `is_healthy: true` (`LinuxBubblewrapBackend`, latency `54.42ms`) |

---

## 1. Cross-Service Integration Architecture

```text
+-----------------------------------------------------------------------+
|                    ROOT ORCHESTRATOR (src/uniforge)                   |
|  activator.py -> unigov, unimemory, univerify, uniwatch               |
|  task_engine.py -> unibus | android/review -> univerify               |
+----------------------------------+------------------------------------+
                                   |
       +---------------------------+---------------------------+
       v                           v                           v
+-------------+             +-------------+             +---------------+
|   unigov    | <--cycle--> |  uniskill   |             |    uniexec    |
|  doctor.py  |  cli.py:301 |  router.py  |             |    v2.0.0     |
+------+------+             +-------------+             +-------+-------+
       |                                                        ^
       +----> uniexec.runtime.build_default_compat_engine() <---+
       |                                                        |
       |              +------------------+                      |
       +------------> | triad (python /  | ---------------------+
       |              | orchestrator)    |
       |              +------------------+
       |              +------------------+
       +------------> | deliberation     | ---------------------+
                      | (mcts_planner)   |
                      +------------------+
```

```mermaid
flowchart TD
    D["unigov.doctor"] -->|compat| X["uniexec.runtime"]
    TR["triad"] -->|compat| X
    DL["deliberation"] -->|compat| X
    X -->|RPC Adapter| M["unimemory"]
    X -->|RPC Adapter| V["univerify"]
    X -->|RPC Adapter| B["unibus"]
    W["uniwatch"] -->|direct| B
    W -->|direct| M
    W -->|direct| V
```

---

## 2. Pairwise Service Integration Matrix (Verified Call Sites)

| Source Service | Target Service | Exact Call Sites | Mechanism | Verification State |
| :--- | :--- | :--- | :--- | :--- |
| `unigov` | `uniexec` | `packages/unigov/src/unigov/doctor.py:318` | `build_default_compat_engine(allow_unverified_for_testing=True)` | **Live-verified** (`uniforge doctor --json`, `73.98ms`) |
| `triad` | `uniexec` | `packages/triad/sovereign_triad/triad_orchestrator.py:45`, `python_specialist.py:29,195` | `build_default_compat_engine(allow_unverified_for_testing=True)` | **Tested** (`9/9` triad tests) |
| `deliberation` | `uniexec` | `packages/deliberation/mcts_planner.py:19,60` | `build_default_compat_engine(allow_unverified_for_testing=True)` | **Tested** (`8/8` deliberation tests) |
| `uniexec` | `unimemory` | `packages/uniexec/src/uniexec/adapters.py:24,35,59,68` | Capability-gated RPC `HostAction` (`memory.recall`, `memory.store_fact`, `beacon.*`) | **RPC round-trip tested** (overridable in tests) |
| `uniexec` | `univerify` | `packages/uniexec/src/uniexec/adapters.py:48` | Capability-gated RPC `HostAction` (`verify.code_gate`) | **Action registered & unit-tested** |
| `uniexec` | `unibus` | `packages/uniexec/src/uniexec/adapters.py:149,158,165,180` | Capability-gated RPC `HostAction` (`bus.*`) | **Action registered & unit-tested** |
| `uniwatch` | `unibus`, `unimemory`, `univerify` | `packages/uniwatch/src/uniwatch/sentinel.py:19,36,49,67` | Direct Python import | **Tested** (`24/24` uniwatch tests) |
| `triad` | `uniwatch`, `unibus`, `univerify`, `unimemory` | `kotlin_specialist.py:24`, `triad_orchestrator.py:26,32,33,39` | Direct Python import | **Tested** (`9/9` triad tests) |
| `deliberation` | `unibus`, `univerify`, `unimemory` | `frontal_lobe.py:25,31,32,38` | Direct Python import | **Tested** (`8/8` deliberation tests) |
| `unigov` | `uniskill` | `cli.py:642,1809`, `doctor.py:118`, `executor.py:510+`, `mcp.py:320+`, `sentinel.py:111+` | Direct Python import | **Tested (`92/92`) — part of cycle** |
| `uniskill` | `unigov` | `packages/uniskill/src/uniskill/cli.py:301` | Direct Python import (`from unigov.doctor`) | **Cycle defect (`DEF-02`)** |

---

## 3. Operational Health Inspection (`uniforge doctor --json`)

Observed raw results from `uniforge doctor --json` (`15/15` checks passing):

| # | Check Name | Status | Observed Details | Gap / Observation |
| :-: | :--- | :---: | :--- | :--- |
| 1 | UniForge Monorepo | PASS | `9 sub-packages & 14 core engines verified` | Presence check only; does not validate staged behavioral contracts |
| 2 | Global Antigravity Binary Links | PASS | `All 11 tool binaries linked in /home/uniai/.gemini/antigravity/bin` | Machine-specific path verification |
| 3 | Systemd Daemon (`unigov-watcher.service`) | PASS | `Active (running, PID 2301)` | Linux systemd specific |
| 4 | Linux Inotify Watches | PASS | `136,772 watches allocated` | Healthy |
| 5 | SQLite State Database (`state.db`) | PASS | `Integrity Check Passed (WAL Mode)` | Healthy |
| 6 | Triple-Environment Bit-Parity | PASS | `100.0% SHA-256 Parity (212/212 skills in parity)` | Healthy |
| 7 | Native MCP Server (`unigov-sovereign-mcp`) | PASS | `Serving 14 JSON-RPC tools over stdio` | Handshake metadata verified |
| 8 | UniCortex Brain MCP (`unicortex-brain`) | PASS | `17 Tools, HippoRAG & 54 Primes` | Active |
| 9 | UniMemory Substrate (`brain_memory.db`) | PASS | `7260 facts, 20404 symbols` + active Beacon | Healthy |
| 10 | UniVerify Gatekeeper | PASS | `Z3 SMT Bounds + Law-000 Guard + Artifact Scorer: 1.11ms` | Active |
| 11 | UniExec Sandbox (Code Mode) | PASS | `Active (LinuxBubblewrapBackend, latency: 73.98ms)` | Uses explicit `allow_unverified_for_testing=True` in `doctor.py:318` |
| 12 | UniBus IPC & Work Mutex Bus | PASS | `DB: True, Constraints: 1, Leases: 1` | Healthy (test suite emits asyncio `__del__` warning) |
| 13 | UniWatch Filesystem Watchdog | PASS | `inotify: True, max_watches: 136,772` | Linux-specific inotify |
| 14 | Git Staged Drift & Secrets | PASS | `Clean (Zero secrets, zero shortcuts detected)` | Active |
| 15 | Desktop Notification Bus (`notify-send`) | PASS | `Available` | Healthy |

---

## 4. Disconnected / Incomplete Integration Findings

1. **`doctor.py` Shallow Package Health (`DEF-04`):** Check #1 counts folders/files rather than verifying `DISCOVERED -> INSTALLED -> IMPORTABLE -> CONNECTED -> FUNCTIONALLY_VERIFIED` per package.
2. **Experimental Flag Propagation (`SEC-03`):** `unigov/doctor.py`, `triad`, and `deliberation` must explicitly pass `allow_unverified_for_testing=True` until `LinuxBubblewrapBackend` graduates from experimental status.
3. **Unverified Host Adapter Defaults:** `adapters.py` default handlers (`verify.code_gate`, `bus.*`, `research.*`, `council.*`) are registered and unit-tested with overrides; live Bubblewrap E2E tests verified `memory.recall`, `beacon.get`, `workspace.read`, and `workspace.write` (`test_runtime_and_cli.py`, `test_adapters_and_compat.py`), whereas live E2E calls into `council.convene` / `research.consult_scientist` remain unexercised under `bwrap`.
