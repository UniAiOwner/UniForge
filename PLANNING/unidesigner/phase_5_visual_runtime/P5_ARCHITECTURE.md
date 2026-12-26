# P5 Visual QA & Runtime Verification Architecture

- **Plane C Ownership:** `P5RuntimeOrchestrator` (`verification/orchestrator.py`) coordinates environment inspection, build-and-install gate, privacy/permission checks, ADB screenshot capture, visual baseline pixel-diff, and L01–L14 evidence separation.
- **Non-Mutation Rule:** Static `PASS` from P2 never promotes `runtime_status=UNVERIFIED` to `PASS`.
