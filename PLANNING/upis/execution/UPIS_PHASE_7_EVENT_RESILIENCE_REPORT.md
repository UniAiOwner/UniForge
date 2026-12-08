# UPIS Phase 7 Event Resilience, Crash Recovery & Concurrency Report

**Protocol:** UADP v1.0  
**Modules:** `event_security.py`, `adapters.py`, `db.py`  
**Verified By:** `test_p7_event_crash_recovery_wal_concurrency_and_dead_letter_replay` & `test_p7_key_lifecycle_kms_outage_and_rotation`

---

## 1. Crash & Transient Outage Semantics
- **Event State Machine:** `RECEIVED -> AUTHENTICATED -> VALIDATED -> ACCEPTED -> PROCESSED`, with explicit non-success states `RETRY_PENDING`, `PROCESSING_FAILED`, `INVALID_SIGNATURE`, `INVALID_SCHEMA`, `UNAUTHORIZED_PROJECT`, `REJECTED`, and `DUPLICATE`.
- **Bounded Retry Escalation:** Handler exceptions or `KeyProviderUnavailableError` increment `retry_count` in `upis_event_log`. While `retry_count < max_retries`, status is `RETRY_PENDING` (`retryable=True`, triggering `UniBus.nack_event()`). Once `retry_count >= max_retries`, status transitions to terminal `PROCESSING_FAILED` (`retryable=False`).
- **Idempotency & Sequence Monotonicity:** Committed `PROCESSED` events short-circuit duplicate redeliveries as `DUPLICATE` without re-invoking handlers or creating duplicate proposals. `upis_replay_nonces` enforces monotonic `sequence_number` per `(source_module, source_instance, project_id)`.

## 2. Dead-Letter Triage & Safe Replay Governance
- `EventSecurityProcessor.inspect_event_log()` and `inspect_failed_events()` return sanitized diagnostic rows including `error_code`, `retry_count`, `received_at`, and computed `age_seconds`.
- `EventSecurityProcessor.dead_letter_stats()` aggregates per-status counts (`retry_pending`, `processing_failed`, `dead_letter_total`, `processed_total`) plus `oldest_pending_received_at` and `oldest_pending_age_seconds` for `upis doctor`.
- **`safe_replay_event(event_id)` Invariants:**
  - Strictly permits replay ONLY for `RETRY_PENDING` and `PROCESSING_FAILED` rows.
  - Raises `PermissionError` for `INVALID_SIGNATURE`, `REJECTED`, `INVALID_SCHEMA`, `UNAUTHORIZED_PROJECT`, or `PROCESSED`.
  - Always re-executes full `process_event()` validation (payload hash, key revocation, key lifecycle, cryptographic signature, schema, project bounds); verified that revoking a key prior to replay causes `safe_replay_event` to fail closed with `KEY_REVOKED`.

## 3. SQLite WAL Concurrency Stress Verification
- `ThreadPoolExecutor(max_workers=4)` concurrently dispatched `24` distinct signed `exec.completed` events across independent `UniMemoryEngine` SQLite WAL connections targeting the same isolated project DB.
- Result: `24/24` `PROCESSED` (`0` `database is locked` uncaught exceptions, `0` dropped events).
