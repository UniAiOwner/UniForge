# UV-C4 Independent Signature Verification Report (`UV-C4.5`)

Implemented in `packages/univerify/src/univerify/evidence/independent_verifier.py`:
- `IndependentAttestationVerifier` holds **zero private key material**.
- Resolves public keys strictly from `TrustKeyRegistry`, reconstructs canonical `schema_version="2.0"` bytes via `canonical_json_bytes(...)`, verifies Ed25519 signatures, recomputes manifest & artifact digests, checks validity windows & clock tolerance, checks revocation, and enforces persistent replay via `SqliteReplayStore`.
- Distinguishes `INCOMPLETE` (missing registry/replay store/unsigned) from `INVALID` (tampered/bad signature/revoked/expired/replay).
