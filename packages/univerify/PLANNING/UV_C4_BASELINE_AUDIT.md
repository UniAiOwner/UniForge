# UV-C4 Baseline Audit Report (`UV-C4.1`)

**Campaign:** `UV-C4 — Production Attestation Setup`  
**Phase:** `Phase 1 — Existing Attestation Forensic Audit`  
**Date:** `2026-12-09`  
**Branch / HEAD:** `feature/univerify-2.0` (`b0c6880c5ee291ebe4d780863a3635d4d6a6a7c2`)  

## 1. Verified Cryptographic Baseline
- **Library:** `cryptography==50.0.2` (`Ed25519PrivateKey`, `Ed25519PublicKey`)
- **Canonicalization (`packages/univerify/src/univerify/evidence/canonicalization.py`):** Deterministic UTF-8 JSON (`sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False`).
- **Production Key Env (`UNIVERIFY_SIGNING_KEY_PEM`):** `False` (NOT provisioned).

## 2. Verified Forensic Gaps in Existing Code
1. **Partial Signed Payload (`attestation.py:81`):** `sign_manifest` currently signs only `manifest.manifest_digest.encode("utf-8")` — envelope metadata (`nonce`, `issued_at`, `expires_at`, `signer_id`, `key_id`, `algorithm`) is not authenticated inside the signed bytes.
2. **In-Memory Replay Only (`verification.py:54-58`):** `seen_nonces` is a process-local `Optional[Set[str]]`; replay protection does not survive process restarts or concurrent multi-instance verifiers.
3. **Minimal `KeyRecord` (`attestation.py:23-29`):** Missing `public_key_fingerprint`, lifecycle `status`, `allowed_scope`, `revoked_at`, `revocation_reason`, duplicate-key/key-substitution defense, and `not_before`/`expires_at` enforcement in `verification.py`.
4. **Key Storage:** Only `load_private_key_from_env` exists; no POSIX `0o700`/`0o600` `RestrictedFileKeyProvider` or non-POSIX (`/media/...`) rejection.
5. **Audit & Observability:** No structured attestation audit log or sanitized metrics.
