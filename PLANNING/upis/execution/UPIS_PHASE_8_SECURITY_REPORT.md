# UPIS Phase 8 Security Report

**Protocol:** UADP v1.0  
**Scope:** Option B Fail-Closed Gate + Single-Host Pilot Key & Governance Controls

---

## 1. Security Invariants Verified
- **Unwired Gate Fail-Closed:** Calling `verify.code_gate` in `uniexec.adapters` without composition-layer registration or explicit override raises `RuntimeError("VERIFY_GATE_NOT_WIRED")`, never silently passing verification.
- **Pilot Key Isolation:** `LocalFileKeyProvider` enforces `0o700` directory + `0o600` private/HMAC file modes, `O_NOFOLLOW`, and symlink rejection; zero secrets appear in `upis doctor` outputs, test logs, or Git-tracked files.
- **Signed Event Authenticity & Replay Protection:** Both `HMAC-SHA256` (`UniWatch`, `UniExec`) and `Ed25519` (`UniVerify`) signed envelopes verified; tampered/forged envelopes rejected (`INVALID_SIGNATURE`); duplicate redeliveries short-circuited (`duplicate=True`).
- **Authority Separation:** `UniExec` execution success (`SUCCESS`) never marks requirements `VERIFIED`; `adapter:univerify` / agent actors are rejected (`ApprovalGovernanceError`) on proposal approval.
- **Global Privacy:** `GlobalIntelligenceLayer` remains deny-by-default (`authorized=False`), blocking cross-project candidate submissions (`GlobalGovernanceError`).
