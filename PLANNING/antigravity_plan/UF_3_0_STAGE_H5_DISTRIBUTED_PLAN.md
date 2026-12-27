# UniForge 3.0 — Stage H5 Plan: Distributed Control Plane (`B3`, Infra-Gated)

**Status:** **PLANNED / INFRA-GATED** (Do not mark implemented until real multi-host NATS/Redis + KMS infrastructure is provisioned.)

## 1. Objective
Extend UniForge 3.0 from single-host local-first engineering (**Stages H1–H4, 100% verified**) to multi-host distributed execution, bus transport, and KMS-backed signing without introducing in-process or SQLite mocks pretending to be distributed infrastructure.

## 2. Architecture & Opt-In `[distributed]` Contracts
1. **Transport Interface (`packages/unibus/src/unibus/transport.py` — planned `[distributed]` extra):**
   - Define `BusTransport` `Protocol` (`publish`, `subscribe`, `acquire_distributed_lease`).
   - Implement `NatsJetStreamTransport` / `RedisStreamsTransport` behind optional extras (`nats-py`, `redis`), failing closed (`TransportUnavailableError`) when `UNIBUS_TRANSPORT_URL` is unset or unreachable.
2. **Execution Backend (`packages/uniexec/src/uniexec/backends.py` — planned `[distributed]` extra):**
   - Define `ExecutionBackend` `Protocol` alongside `LinuxBubblewrapBackend`.
   - Remote worker scheduling via signed task envelopes + artifact SHA-256 verification.
3. **External KMS Key Provider (`packages/unigov/src/unigov/kms.py` — planned `[distributed]` extra):**
   - Define `ExternalKmsKeyProvider` `Protocol` (`sign_digest`, `verify_signature`, `key_status`).
   - Fail closed with `UNPROVISIONED` until real KMS endpoint / HSM credentials are configured.
4. **Multi-Tenant Control Plane:**
   - Reuse already-implemented `unigov.tenancy.TenantContext` (`tenants/<tenant_id>/<workspace_id>`) backed by per-tenant PostgreSQL/RDS schemas or isolated volumes.

## 3. Acceptance Gate (Before Promoting H5)
- Two-host integration test with real NATS/Redis container + real KMS/Vault dev server (no SQLite/in-memory stubs).
- Cross-tenant isolation verification under concurrent load (`test_tenancy.py` extended to PostgreSQL/KMS).
