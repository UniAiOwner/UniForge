# UNISKILL Evidence Contract & Persistence (WS-05)

- **Implementation:** `packages/uniskill/src/uniskill/contracts/evidence.py`
- **Evidence Schema:** `EvidenceRecord` binds `evidence_id`, `(skill_id, skill_version)`, `evidence_type`, `issuer_id`, `verifier_id`, `purpose`, `issued_at`, `expires_at`, `artifact_digest`, `payload_digest`, and revocation fields.
- **Trust Tiers (`T0`–`T4`):** `evaluate_trust_tier()` deterministically derives `TrustTier` from fresh, non-revoked, integrity-verified evidence matching `artifact_digest` against `TIER_MINIMUM_EVIDENCE`. Marking a skill `AVAILABLE` requires `T4_GOVERNANCE_VERIFIED`.
- **Transactional Persistence:** `ContractPersistenceStore` uses SQLite WAL (`BEGIN IMMEDIATE`), enforces append-only `skill_audit_history` via SQLite `BEFORE UPDATE` and `BEFORE DELETE` triggers, and provides `backup_to()` / `restore_from()` with `PRAGMA integrity_check`.
