# `univerify.evidence`

Cryptographic provenance, canonical manifest serialization, Ed25519 attestation, key lifecycle management, and persistent replay protection (`UVM-R4` & `UV-C4`).

## Modules

| File | Responsibility |
|---|---|
| [`__init__.py`](__init__.py) | Public exports for identity, canonicalization, manifest, attestation, and verification |
| [`canonicalization.py`](canonicalization.py) | `canonical_json_bytes` (sorted keys, compact UTF-8, `allow_nan=False`) and `canonical_sha256` |
| [`artifact_identity.py`](artifact_identity.py) | Frozen `ArtifactIdentity` model, `compute_artifact_identity_from_code`, `compute_artifact_identity_from_dir` (rejects symlink escapes `SYMLINK_ESCAPE`) |
| [`manifest.py`](manifest.py) | `EvidenceManifest` (`schema_version="2.0"`, binds `original_digest`, `tested_digest`, `final_digest`, Level 1–4 evidence, and `manifest_digest`) |
| [`attestation.py`](attestation.py) | `AttestationEnvelope` (`schema_version="2.0"`, `Ed25519`), `KeyRecord`, `load_private_key_from_env` (`UNIVERIFY_SIGNING_KEY_PEM`), `build_canonical_attestation_payload`, `sign_manifest` |
| [`key_provider.py`](key_provider.py) | `RestrictedFileKeyProvider` (enforces `0o700` dir / `0o600` file, owner UID, no symlinks/hardlinks, rejects `/media/` non-POSIX mounts via `KeyStorageError`), `AttestationAuditLogger`, `sanitize_audit_text` |
| [`trust_registry.py`](trust_registry.py) | `TrustKeyRegistry`, `TrustedKeyEntry`, `KeyLifecycleStatus` (`GENERATED`, `REGISTERED`, `ACTIVE`, `EXPIRED`, `ROTATED`, `REVOKED`), `compute_public_key_fingerprint` |
| [`replay_store.py`](replay_store.py) | `SqliteReplayStore` (SQLite WAL `BEGIN IMMEDIATE` atomic nonce consumption + `prune_expired`), `ReplayStoreUnavailableError` |
| [`independent_verifier.py`](independent_verifier.py) | `IndependentAttestationVerifier` (zero private-key access; verifies manifest digest, artifact identity, `TrustKeyRegistry`, expiry/clock tolerance, Ed25519 signature, and `SqliteReplayStore` nonce uniqueness) |
| [`verification.py`](verification.py) | Lightweight `verify_evidence_bundle` helper for in-memory `KeyRecord` + `seen_nonces` verification |

## Security Invariants & UV-C4 Status

- **Zero hardcoded private keys**: `sign_manifest` returns an explicit unsigned envelope (`signed=False`) when no private key is supplied.
- **Authority separation**: `IndependentAttestationVerifier` never accesses private keys and resolves public keys strictly from `TrustKeyRegistry` (preventing key substitution via SHA-256 raw key fingerprints).
- **Fail-closed storage**: `RestrictedFileKeyProvider` rejects non-POSIX `/media/` mounts, symlinks, hardlinks (`st_nlink > 1`), and group/world-accessible permissions.
- **C4-AC-03 Production Key Status (`15/15 PASS`)**: All 15 UV-C4 criteria are verified, including Founder-authorized production Ed25519 key provisioning at `~/.local/share/univerify/keys/univerify_prod_ed25519.pem` (`0o700`/`0o600`, `key_id="univerify-prod-ed25519-v1"`), activated in `~/.local/share/univerify/trust_registry.json`, and validated via `IndependentAttestationVerifier` + `SqliteReplayStore` round-trip.

## Limitations

- `verify_evidence_bundle` in [`verification.py`](verification.py) uses caller-supplied in-memory `trusted_keys` and `seen_nonces`; production/release verification should use `IndependentAttestationVerifier` with `TrustKeyRegistry` and `SqliteReplayStore`.
