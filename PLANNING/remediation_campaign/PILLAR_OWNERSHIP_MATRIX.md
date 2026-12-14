# Pillar Ownership Matrix (`UF-REM-S0-T2`)

| Pillar / Layer | Package / Path | Files (Py / Tests) | Primary Owner Scope | Assurance Status |
| :--- | :--- | :---: | :--- | :--- |
| **Pillar 1: UniGov** | `packages/unigov/` | 88 / 31 | Governance, Task DAG, Sentinel, Approvals | `IMPLEMENTED` (F-03 Stage 2) |
| **Pillar 2: UniSkill** | `packages/uniskill/` | 43 / 17 | Skill discovery, routing, trust, manifests | `IMPLEMENTED` (Stage 4) |
| **Pillar 3: UniMemory** | `packages/unimemory/` | 50 / 18 | 5-tier SQLite WAL, FTS5, VFS, HippoRAG | `IMPLEMENTED` (Stage 4) |
| **Pillar 4: UniVerify** | `packages/univerify/` | 50 / 16 | Z3 bounds, Law-000, Ed25519 key gate | `IMPLEMENTED` (Stage 4) |
| **Pillar 5: UniExec** | `packages/uniexec/` | 43 / 23 | Bubblewrap sandbox, RPC, capability grants | `IMPLEMENTED` (Stage 3) |
| **Pillar 6: UniBus** | `packages/unibus/` | 15 / 7 | UDS IPC, work mutex leases, events | `IMPLEMENTED` (Stage 5) |
| **Pillar 7: UniWatch** | `packages/uniwatch/` | 14 / 6 | Inotify sentinel, syntax guard, diff telemetry | `TESTED` (Stage 5 full concurrency) |
| **Pillar 8: Sovereign Triad** | `packages/triad/` | 8 / 1 | Python/Kotlin/Security specialist council | `PARTIAL` (Stage 6 F-05) |
| **Pillar 9: Deliberation** | `packages/deliberation/` | 7 / 1 | MCTS search tree & deliberations | `PARTIAL` (Stage 6 F-05) |
| **Root Orchestrator** | `src/uniforge/` | — | CLI, activator, doctor, firebase_audit, change_tracker, kotlin_wiring | `IMPLEMENTED` (Stage 1 & Stage 7) |
| **UniUiDesigner P0-P11** | `src/uniforge/ui_designer/` | — | Design intelligence, Android compiler, integrations (`F-04`) | `IMPLEMENTED` (Stage 1 & Stage 7) |
| **UniUiDesigner P12** | `src/uniforge/ui_designer/autonomous/` | — | Real APK visual validation (`F-02`) — strictly Stage 8 | `BLOCKED_BY_STAGE_ORDER` (Stage 8) |
