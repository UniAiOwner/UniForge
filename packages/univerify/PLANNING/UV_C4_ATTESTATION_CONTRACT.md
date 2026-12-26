# UV-C4 Canonical Attestation Contract (`UV-C4.2`)

**Campaign:** `UV-C4 — Production Attestation Setup`  
**Phase:** `Phase 2 — Canonical Attestation Contract`  

## 1. Canonical Signed Payload (`envelope_version="2.0"`)
Using `canonical_json_bytes(...)` (`sort_keys=True`, `separators=(",", ":")`, `ensure_ascii=True`, `allow_nan=False`):
```json
{
  "schema_version": "2.0",
  "attestation_id": "<uuid>",
  "artifact": {
    "artifact_id": "<id>",
    "digest_algorithm": "sha256",
    "digest": "<artifact_sha256>"
  },
  "evidence": {
    "manifest_digest": "<manifest_sha256>"
  },
  "verification": {
    "verification_id": "<verification_id>",
    "decision": "PASS",
    "policy_id": "<policy_version>"
  },
  "signer": {
    "signer_id": "<signer_id>",
    "key_id": "<key_id>",
    "algorithm": "Ed25519"
  },
  "validity": {
    "issued_at": "<iso8601-utc>",
    "expires_at": "<iso8601-utc>"
  },
  "replay": {
    "nonce": "<csprng-hex>"
  }
}
```
Backward compatibility: `verify_evidence_bundle` supports `schema_version="1.0"` (legacy `manifest_digest` signature) for existing v1 manifests/tests while new v2 attestations sign the full canonical payload bytes (`canonical_json_bytes(signed_payload)`) so tampering any field (`expires_at`, `nonce`, `signer_id`, `key_id`, `decision`, `manifest_digest`, `artifact_digest`) invalidates the Ed25519 signature.
