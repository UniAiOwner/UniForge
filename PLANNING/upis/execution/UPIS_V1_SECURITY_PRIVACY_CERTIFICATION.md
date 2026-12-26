# UPIS v1.0 Security, Privacy & Operational Certification (Phase 10)

**Version:** `1.0.0`  
**Status:** **CERTIFIED FOR SINGLE-HOST ON-DEMAND PRODUCTION USE**

---

## 1. Certified Security Controls
- **Cryptographic Event Authenticity:** `Ed25519` and `HMAC-SHA256` signed `UpisEventEnvelope` with canonical preimage, SHA-256 `payload_hash`, monotonic sequence guard (`upis_replay_nonces`), and idempotent deduplication (`upis_event_log`).
- **Key Lifecycle & Fail-Closed Boundaries:** `CREATED -> ACTIVE -> ROTATION_PENDING -> ROTATED -> REVOKED` enforced; `ExternalKmsKeyProvider` fails closed (`KEY_PROVIDER_UNAVAILABLE`) when unprovisioned; `LocalFileKeyProvider` enforces `<= 0o600` regular non-symlink files on POSIX filesystems (`ext4`).
- **Human-Only Governance:** `ApprovalGovernanceError` blocks agent/adapter self-approval; execution (`UniExec`) never promotes requirement verification (`UniVerify`).
- **Global Privacy:** `GlobalIntelligenceLayer` remains **DISABLED** (`authorized=False`, `min_contributors >= 3`, cross-separator & internal ID/hash sanitization).
- **Backup, Recovery & Diagnostics:** Online `backup_database()` + staged atomic `restore_database()` (`PRAGMA quick_check` verified, original target preserved on failure) + strictly read-only `upis doctor --verbose --json` (`0` bytes mutated).

## 2. Explicitly Accepted Deployment Boundaries
1. Single Linux host, on-demand CLI/library execution (no 24x7 network daemon).
2. Local key files must reside on POSIX-permission-enforcing filesystems (`ext4`, not NTFS/exFAT `/media/...`).
3. External KMS / OS keyring and cross-project Global Intelligence opt-in remain deferred until separate explicit Founder provisioning.
