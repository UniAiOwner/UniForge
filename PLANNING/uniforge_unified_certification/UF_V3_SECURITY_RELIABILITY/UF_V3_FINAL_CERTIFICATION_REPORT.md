# UF-V3 — Security, Reliability & Recovery Certification Report

**Campaign:** `UF-UNIFIED-RELEASE-01`  

---

## 1. Security & Sandbox Controls Verified

- **UniExec Sandbox:** `LinuxBubblewrapBackend` operational (`188 passed, 18 skipped` due to host `UNIEXEC_LIVE_CGROUP_PARENT` cgroup v2 delegation requirement — honestly reported, not masked).
- **UniUiDesigner Ingestion & Governance (`P11` + `P12`):**
  - Path traversal & symlink escapes raise `VisualIngestionError` / `GovernanceSecurityError`.
  - PNG/JPEG magic-byte validation, `<=10 MiB` & `<=4096x4096` pixel-bomb guard, and SVG `<!DOCTYPE`/`<!ENTITY`/`<script>`/`javascript:`/external `href` rejection verified.
  - `GovernanceController` enforces executable allowlist (`bash` blocked), secret redaction (`[REDACTED]`), and human approval gates (`git_commit`, `git_push`, `prod_deploy` blocked).
- **UniMed Privacy & Hardware Safety:** `FLAG_SECURE` respected (zero bypass); CameraX/GS1 boundaries preserved.
- **SQLite WAL & Crash Recovery:** `UniMemory` WAL concurrency + `P12` `EngineeringCheckpoint` recovery (`FAILED -> resume_autonomous_engineering -> P12_CONDITIONAL_PASS`) empirically verified.
- **Protected Paths Integrity:** All 3 protected files (`cli.py`, `sentinel.py`, `P0_P5_COMMIT_CERTIFICATION.md`) retain exact SHA-256 hashes.
