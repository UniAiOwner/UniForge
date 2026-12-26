# Remediation Dependency DAG (`UF-REM-S0-T3`)

```text
STAGE 0: Forensic Baseline (UF-REM-S0) [COMPLETE]
   │
   ▼
STAGE 1: CI & Test Infrastructure (UF-REM-S1 | F-01) [READY]
   │
   ▼
STAGE 2: UniGov Fail-Closed Hardening (UF-REM-S2 | F-03 + adversarial tests)
   │
   ▼
STAGE 3: UniExec Security Assurance (UF-REM-S3)
   │
   ▼
STAGE 4: UniMemory, UniSkill & UniVerify (UF-REM-S4)
   │
   ▼
STAGE 5: UniBus & UniWatch Operational Reliability (UF-REM-S5)
   │
   ▼
STAGE 6: Triad & Deliberation Assurance (UF-REM-S6 | F-05 closure)
   │
   ▼
STAGE 7: Cross-Pillar Integration & HEAD Certification (UF-REM-S7 | F-04, F-06, refs F-05)
   │
   ▼
STAGE 8: P12 Real APK Visual Validation (UF-REM-S8 | F-02)
```

## P12 Dependency Map (Inspected in Stage 0; Implementation Deferred to Stage 8)
- `src/uniforge/ui_designer/autonomous/visual_feedback.py` depends on:
  - **Upstream:** P11 visual intelligence (`numpy`, `PIL`), `IntegrationOrchestrator` (`F-04` durable idempotency in Stage 7), `UniGov` fail-closed gate (`F-03` in Stage 2), `UniExec` safe command execution (`Stage 3`).
  - **External Runtime:** Gradle Android build toolchain + `adb` connected device/emulator (`screencap` + `am start`).

## Follow-On Workstream (Explicitly Separate from `UF-REM-2026-01`)
- **`UF-RAG-01` — Evidence Intelligence Integration:** After `UF-REM-2026-01` Stage 7/8 closes, ingest `state.db` task DAGs, stage completion reports, `.unigov/wiring_graph.json`, and `.unigov/change_log.jsonl` into `UniMemory` (`brain_memory.db`) with explicit provenance and contradiction detection.
