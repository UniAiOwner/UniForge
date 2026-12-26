# UV-C3 Failure, Retry & Idempotency Policy (`UV-C3.8`)

- **Idempotency:** `UniGovVerificationAdapter.verify_request` keys `_idempotency_cache` on `f"{idempotency_key}:{artifact_digest}"`, returning the identical `VerificationResponse` without duplicate execution (`C3-ADV-09`).
- **Fail-Closed Failure Matrix:** Adapter missing -> `SANDBOX_UNAVAILABLE` (`C3-ADV-02/03`); UniExec unavailable -> `INCOMPLETE`/`HOLD` (`C3-ADV-11`); malformed/fabricated response -> `INVALID`/`ESCALATE` (`C3-ADV-04/05`); request ID or digest mismatch -> `INVALID` (`C3-ADV-06/07`); task revision drift during run -> `STALE_EVIDENCE`.
