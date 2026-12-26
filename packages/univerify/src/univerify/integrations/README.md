# `univerify.integrations`

Ecosystem bridges connecting UniVerify to UniGov, UniBus, and UniWatch (`UVM-R6` & `UV-C3`).

## Modules

| File | Responsibility |
|---|---|
| [`__init__.py`](__init__.py) | Exports `UniGovVerificationAdapter`, `UniBusLifecyclePublisher`, `UniWatchReverificationAdapter` |
| [`unigov_adapter.py`](unigov_adapter.py) | `VerificationRequest`, `VerificationResponse`, `validate_verification_response`, `UniGovVerificationAdapter` (`verify_request` with workspace digest verification, idempotency key caching, `Gatekeeper` + `TestRunner`, and optional UniBus/UniWatch hooks) |
| [`unibus_publisher.py`](unibus_publisher.py) | `UniBusLifecyclePublisher` (`publish_gate_started`, `publish_gate_result` emitting `univerify.gate.started`, `univerify.gate.completed`, and `univerify.gate.passed` / `failed` / `incomplete`, with optional `unibus.uds.sign_ipc_payload` HMAC signing) |
| [`uniwatch_adapter.py`](uniwatch_adapter.py) | `UniWatchReverificationAdapter` (`requires_reverification`, `record_verified`, `validate_cached_evidence` invalidating stale `PASS` certificates on file edits and tracking `seen_nonces`) |

## Key Invariants

- **Non-circular governance bridge**: `UniGovVerificationAdapter.verify_request` binds `VerificationResponse` to `request.request_id`, `request.artifact_digest`, and `evidence_digest` (`validate_verification_response`), ensuring UniGov cannot accept mismatched or unsigned `PASS` responses.
- **Change-triggered invalidation**: `UniWatchReverificationAdapter.requires_reverification` recomputes SHA-256 over `current_code` so any edit invalidates prior cached verification.

## Limitations

- `UniBusLifecyclePublisher._get_bus()` imports `unibus.bus.UniBus` lazily at runtime when no `bus` instance is injected; if `unibus` is not installed in the active environment, callers must inject a compatible bus or omit `bus_publisher`.
- `UniGovVerificationAdapter._idempotency_cache` and `UniWatchReverificationAdapter._verified_digests` / `_seen_nonces` are in-process dictionaries (per-instance lifetime).
