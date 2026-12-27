# UniForge 3.0 — Stage H5 Plan: Hardened Distributed Control Plane (`B3`, Infra-Gated)

**Status:** **HARDENED OPT-IN CONTRACTS + INFRA-GATED RUNTIME**  
(Multi-host NATS/Redis & KMS remain deferred until provisioned; only zero-dependency, fail-closed opt-in contracts + negative security tests are implemented locally.)

## 1. Architectural Invariants & DAG Compliance
- **Zero Duplicate Contracts:** Reuse existing [backend.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge%203.0/packages/uniexec/src/uniexec/backend.py) (`ExecutionBackend`, `BackendResult`); do **not** create `uniexec/backends.py`.
- **11-Pillar DAG & Coupling:** `unibus/transport.py`, `unigov/kms.py`, and `uniexec/backend.py` must import **zero** new cross-pillar packages (preserving 0 Tarjan SCC cycles and `_LEGACY_COUPLING_ALLOWLIST = {"unigov": 6}`) and have **zero** import-time side effects.
- **Zero Fake/Fallback Implementations:** Strictly forbidden to fall back to SQLite queues (`bus.py`), in-memory dicts, or local software/HMAC signing keys when distributed infra is unprovisioned.

## 2. Hardened Opt-In `[distributed]` Contracts

### 2.1 `ExternalKmsKeyProvider` (`packages/unigov/src/unigov/kms.py`)
- `KmsStatus(StrEnum)`: `UNPROVISIONED`, `ACTIVE`, `REVOKED`.
- `KmsUnprovisionedError(RuntimeError)`: raised on **every** call to `sign_digest(...)` and `verify_signature(...)` by `UnprovisionedKmsKeyProvider`.
- `key_status()` returns `KmsStatus.UNPROVISIONED` when no external KMS/HSM is configured.
- Signed context requires:
  - Pinned `algorithm` (`Ed25519` or `ECDSA-P256-SHA256`), `key_id`, `key_version`.
  - Authenticated context / AAD binding `tenant_id`, `workspace_id` (validated via `TenantContext` slug `^[a-z0-9][a-z0-9_-]{0,63}$`), and domain separator so signatures cannot replay across tenants or message types.
  - Sanitized exceptions/status strings (no credentials/tokens leaked).

### 2.2 `BusTransport` (`packages/unibus/src/unibus/transport.py`)
- `TransportUnavailableError(RuntimeError)`: raised by `UnprovisionedBusTransport` and whenever `UNIBUS_TRANSPORT_URL` is unset, unreachable, or uses cleartext (`nats://`, `redis://`) outside explicit loopback test mode.
- **URL Credential Redaction:** Strip embedded userinfo/passwords/tokens from transport URLs before logging or raising `TransportUnavailableError`.
- **Tenant-Locked Subject Isolation:** Require `tenant_id` & `workspace_id` (`^[a-z0-9][a-z0-9_-]{0,63}$`) on `publish`, `subscribe`, and `acquire_distributed_lease`. Enforce prefix-locked subjects `uniforge.<tenant_id>.<workspace_id>.<channel>` and reject wildcard (`*`, `>`) or cross-tenant subjects.
- **Monotonic Lease Fencing:** `DistributedLease` returns `lease_id`, `fencing_token: int` (strictly monotonic epoch), `ttl_ms`, `owner_id`.
- **Versioned Wire Envelopes & At-Least-Once Semantics:** `DistributedEnvelope` carries `schema_version: str = "1.0"`, `idempotency_key`, `nonce`, `issued_at`, `expires_at`, `kms_signature`, `key_id`, `key_version`; `BusTransport` defines `publish`, `subscribe`, `ack`, `nack` (with DLQ routing), and `acquire_distributed_lease`.

### 2.3 `ExecutionBackend` Extension (`packages/uniexec/src/uniexec/backend.py`)
- Keep `ExecutionBackend(Protocol)` & `BackendResult` in `backend.py` (single source of truth).
- Add `RemoteTaskEnvelope` (`schema_version="1.0"`, `tenant_id`, `workspace_id`, `fencing_token`, `nonce`, `issued_at`, `expires_at`, `artifact_sha256`, `kms_signature`, `key_id`, `key_version`).
- Enforce **verify-before-execute** semantics (validate non-expired TTL, valid `TenantContext` slugs, `fencing_token >= 1`, non-empty `artifact_sha256`, non-empty `nonce`) and redact `BackendResult` secrets before returning over `BusTransport`.

## 3. Two-Tier Verification Gates
1. **Local Fail-Closed & Adversarial Gate (Implemented & Run Now):**
   - `packages/unigov/tests/test_kms_fail_closed.py`: verify `UnprovisionedKmsKeyProvider.key_status() == UNPROVISIONED` and `sign_digest`/`verify_signature` raise `KmsUnprovisionedError` (no software fallback).
   - `packages/unibus/tests/test_transport_fail_closed.py`: verify `UnprovisionedBusTransport` raises `TransportUnavailableError`, URL credentials are redacted, cleartext `nats://`/`redis://` URLs are rejected, and cross-tenant/wildcard subject prefixes are rejected.
   - `packages/uniexec/tests/test_remote_envelope.py`: verify `RemoteTaskEnvelope` rejects expired TTL, invalid tenant slugs, missing `nonce`/`fencing_token`/`artifact_sha256`, and preserves `BackendResult` redaction.
   - `tests/test_pillar_gates.py`: 0 Tarjan SCC cycles, coupling allowlist respected, 0 import-time side-effects.
2. **Distributed Multi-Host Gate (Deferred — Infra-Gated):**
   - Two-host container integration test with real NATS/Redis + ephemeral Vault/KMS test container (never SQLite/in-memory stubs).
