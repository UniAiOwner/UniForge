# UV-C4 Artifact & Evidence Binding Report (`UV-C4.8`)

- `sign_manifest` (`attestation.py`) binds `schema_version="2.0"`, `attestation_id`, `artifact` (`artifact_id`, `digest_algorithm`, `digest`), `evidence.manifest_digest`, `verification` (`verification_id`, `decision`, `policy_id`), `signer` (`signer_id`, `key_id`, `algorithm`), `validity` (`issued_at`, `expires_at`), and `replay.nonce` inside `canonical_json_bytes(signed_payload)`.
- Modifying `expires_at`, `nonce`, `manifest_digest`, or `artifact_sha256` fails verification (`INVALID`).
