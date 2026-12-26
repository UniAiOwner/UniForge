# UV-C4 Key Lifecycle Policy (`UV-C4.6`)

- States: `GENERATED`, `REGISTERED`, `ACTIVE`, `EXPIRED`, `ROTATED`, `REVOKED`.
- Rotation (`TrustKeyRegistry.rotate_key`): transitions old key to `ROTATED` with `rotated_to_key_id`, activates new key, and preserves historical signature verification (`allow_historical_rotated=True`).
- Revocation & Compromise Recovery (`TrustKeyRegistry.revoke_key`): records reason + timestamp, rejects future attestations from compromised key (`KEY_REVOKED`), and verifies transition to rotated replacement key (`test_c4_key_rotation_revocation_expiry_and_compromise_recovery`).
