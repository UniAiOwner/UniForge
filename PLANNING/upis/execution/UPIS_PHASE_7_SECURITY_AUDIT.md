# UPIS Phase 7 Security & Key Lifecycle Audit

**Protocol:** UADP v1.0  
**Module Scope:** `packages/unimemory/src/unimemory/project_intelligence/event_security.py`  
**Status:** Verified with Automated Adversarial & Lifecycle Tests (`test_upis_phase7_production_readiness.py`)

---

## 1. Key Lifecycle State Machine (`CREATED -> ACTIVE -> ROTATION_PENDING -> ROTATED -> REVOKED`)
- **State Enforcement (`ALLOWED_KEY_TRANSITIONS`):**
  - `CREATED`: Provisioned metadata/material prior to cutover. `sign_event_envelope()` and `EventSecurityProcessor.process_event()` strictly reject `CREATED` keys (`KEY_NOT_ACTIVE`).
  - `ACTIVE`: Authorized for signing new envelopes and verifying incoming envelopes within `[not_before, expires_at]`.
  - `ROTATION_PENDING`: Overlap window initiated by `begin_rotation(old_key_id, new_key_id)`. Private `signing_material` is stripped from the retiring key so new events sign with the replacement `ACTIVE` key, while in-flight events signed with `ROTATION_PENDING` continue verifying until overlap closes.
  - `ROTATED`: Overlap closed via `complete_rotation(old_key_id)`. Private signing material stripped; both signing and verification fail closed (`KEY_ROTATED`).
  - `REVOKED`: Terminal state (`revoke_in_memory` / `upis_event_key_revocations` DB persistence). Rejected fail-closed (`KEY_REVOKED`).

## 2. Vendor-Neutral KMS Boundary (`ExternalKmsKeyProvider`)
- `ExternalKmsKeyProvider` provides a vendor-neutral abstraction (`get_key()`, `list_key_metadata()`, `provider_health()`) without hardcoding any cloud vendor SDK or embedding credentials.
- **Unprovisioned Default:** Returns `KeyProviderHealth(status="UNPROVISIONED", available=False)` and raises `KeyProviderUnavailableError` on `get_key()`.
- **Provider Outage Fail-Closed Behavior:** `EventSecurityProcessor.process_event()` catches `KeyProviderUnavailableError` / `KeyProviderError` / `OSError` / `RuntimeError` and transitions the event to `RETRY_PENDING` -> `PROCESSING_FAILED` with `authenticated=False`, `signature_status="PROVIDER_UNAVAILABLE"`, `error_code="KEY_PROVIDER_UNAVAILABLE"`. Unsigned or unverified events are **never** accepted during KMS downtime.

## 3. Zero Secret Exposure & File Permission Guarantees
- `KeyMetadata` and `KeyProviderHealth` expose strictly non-secret fields (`key_id`, `source_module`, `algorithm`, `lifecycle_state`, `not_before`, `expires_at`, `revoked`, `rotated_to_key_id`). Private PEM keys and HMAC shared secrets are never serialized or logged in `upis doctor` or `inspect_event_log`.
- `LocalFileKeyProvider` enforces `O_NOFOLLOW`, rejects symlinks, rejects non-regular files, and rejects private/HMAC files with POSIX permissions wider than `0o600`.
- `safe_replay_event` rejects replaying `INVALID_SIGNATURE`, `REJECTED`, `INVALID_SCHEMA`, `UNAUTHORIZED_PROJECT`, and `PROCESSED` events, and always re-runs full cryptographic signature, revocation, and schema checks before dispatching.
