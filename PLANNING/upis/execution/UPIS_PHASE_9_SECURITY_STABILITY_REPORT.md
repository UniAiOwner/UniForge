# UPIS Phase 9 Security Stability & KMS Assessment Report (Stage 3)

**Date:** 2026-12-09  
**Protocol:** UADP v1.0  
**Test Suite:** `packages/unimemory/tests/test_upis_phase9_security_and_recovery.py::test_p9_cryptographic_security_and_secret_hygiene`

---

## 1. Security Checks Verified
- `HMAC-SHA256` and `Ed25519` envelope signing and verification.
- Key expiry (`KEY_EXPIRED`), rotation overlap (`ROTATION_PENDING` + `ACTIVE`), retirement (`KEY_ROTATED`), and durable revocation (`KEY_REVOKED`).
- `LocalFileKeyProvider` enforcement of `<= 0o600` regular non-symlink files, short-key rejection (`< 16` bytes), and symlink rejection.
- Forged signature (`BAD_SIGNATURE`), tampered payload (`PAYLOAD_HASH_MISMATCH`), replay window (`EXPIRED_OR_FUTURE_EVENT`), monotonic sequence replay (`SEQUENCE_REPLAY`), and idempotent deduplication (`DUPLICATE`).
- Zero secret leakage in `inspect_failed_events()`, `KeyMetadata`, `KeyProviderHealth`, and `upis doctor` outputs.

## 2. Operational Risk Assessment: `LocalFileKeyProvider` vs. External KMS
- **Single-Host Pilot (`LocalFileKeyProvider`):** Adequate for single-host Linux operation with `0o700` directory and `0o600` key files; residual risk is local root/user compromise or manual key rotation error.
- **External KMS Decision:** `ExternalKmsKeyProvider` remains **UNPROVISIONED** (`fail-closed` with `KeyProviderUnavailableError`). Production KMS / OS keyring integration is recommended only when scaling to multi-host or unattended production deployments with explicit Founder authorization.
