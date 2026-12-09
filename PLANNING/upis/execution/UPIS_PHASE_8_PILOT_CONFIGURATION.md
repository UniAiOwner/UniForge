# UPIS Phase 8 Controlled Single-Host Pilot Configuration

**Protocol:** UADP v1.0  
**Scope:** Single-host Linux pilot using isolated storage and local cryptographic keys.

---

## 1. Pilot Environment Boundaries
- **Host Topology:** Single Linux host (no network listener, no multi-host sync).
- **Pilot Project:** Isolated internal sandbox project (`pilot_proj` over local repo with `SPEC.md` and `ledger.py`). Real customer/proprietary repos are NOT enrolled.
- **Storage Isolation:** Dedicated `.uniforge/phase8_pilot/` directory (completely separate from `.unigov/state.db` and `~/.unicortex/brain_memory.db`).
- **Key Provider:** `LocalFileKeyProvider` with `0o700` keys directory and `0o600` regular non-symlink key files (`pilot_watch.key`, `pilot_exec.key`, `pilot_verify_priv.pem` + `0o644` `pilot_verify_pub.pem`).
- **External KMS:** **UNPROVISIONED** (`ExternalKmsKeyProvider().provider_health().status == "UNPROVISIONED"`).
- **Global Intelligence Sharing:** **DISABLED** (`authorized = False`, deny-by-default enforced).
