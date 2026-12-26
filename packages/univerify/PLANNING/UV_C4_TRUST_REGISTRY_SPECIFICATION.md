# UV-C4 Trusted Public-Key Registry Specification (`UV-C4.4`)

Implemented in `packages/univerify/src/univerify/evidence/trust_registry.py`:
- `TrustedKeyEntry`: `key_id`, `signer_id`, `algorithm="Ed25519"`, `public_key_pem`, `public_key_fingerprint` (SHA-256 of raw 32-byte public key), `not_before`, `expires_at`, `status`, `allowed_scope`, `revoked_at`, `revocation_reason`, `rotated_to_key_id`, `provenance`.
- `TrustKeyRegistry` rejects unknown keys (`UNKNOWN_SIGNER_KEY`), duplicate IDs (`DUPLICATE_KEY_ID`), key substitution (`KEY_SUBSTITUTION_REJECTED`), fingerprint mismatches, algorithm/signer mismatches, and verifies `registry_sha256` on `load()`.
