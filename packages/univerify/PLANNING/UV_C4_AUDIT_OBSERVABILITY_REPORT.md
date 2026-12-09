# UV-C4 Audit & Observability Report (`UV-C4.9`)

- `AttestationAuditLogger` (`key_provider.py`) records sanitized audit events (`VERIFICATION_PASSED`, `VERIFICATION_FAILED`, `KEY_OR_ATTESTATION_EXPIRED`, `REPLAY_REJECTED`, etc.) and metric counters (`event_type:outcome`).
- `sanitize_audit_text` strips any `-----BEGIN ... PRIVATE KEY-----...-----END ... PRIVATE KEY-----` block to `[REDACTED_PRIVATE_KEY]`.
