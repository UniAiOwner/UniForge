# UPIS Phase 6 Integration Architecture Specification (`Phase 6.0`)

**Protocol:** UADP v1.0  
**Status:** Frozen Contract Baseline for Phase 6 Implementation  
**Architecture Reference:** `UPIS_MASTER_ARCHITECTURE_V1.md` + `UPIS-ADR-013`

---

## 1. System Context & Ownership Boundaries
- **UniBus** owns inter-module event transport (`bus_events` WAL queue + UDS broadcast). UPIS consumes and publishes via `UniBus`, never building a second event transport.
- **UniWatch** owns filesystem monitoring & invariant reflex scanning (`FileWatchAuditResult`, `WatcherLoop`).
- **UniVerify** owns formal static/Z3/test gate verification (`GateResult`, `EvidenceManifest`, `AttestationEnvelope`).
- **UniExec** owns policy-gated sandbox execution (`ExecutionRequest`, `ExecutionResult`, `AuditRecord`).
- **UniGov** owns workspace governance & task DAG (`.unigov/state.db`); accessed strictly read-only via `UniGovReadOnlyAdapter`.
- **UniMemory / UM-PIE** owns per-project intelligence DBs (`.uniforge/projects/<project_id>/intelligence.db`), registry (`.uniforge/registry/project_registry.db`), and controlled Global Intelligence Layer (`.uniforge/registry/global_intelligence.db`).

## 2. Layered Component Architecture
```
[UniWatch / UniVerify / UniExec]
        |  (Signed EventEnvelope + payload_hash + key_id)
        v
[UniBus Transport Adapter]  <-- At-least-once delivery, correlation, bounded retries
        |
        v
[SignedEventVerifier & ReplayGuard]
  Lifecycle: RECEIVED -> AUTHENTICATED -> VALIDATED -> ACCEPTED -> PROCESSED
        |
        v
[Thin Domain Adapters: Watch / Verify / Exec]  (preserve source truth separation)
        |
        v
[KnowledgeProposalManager (UM-PIE)]  --> PENDING_APPROVAL (Human-only approve -> integrate)
        |
        +--> [Opt-In Allowlisted Export] --> [GlobalIntelligenceLayer (v2, >=3 projects, sanitized)]
```

## 3. Key Management & Trust Boundary
- **Zero Hardcoded Secrets:** Keys never reside in source code or Git-tracked config.
- **`EventKeyProvider` Abstraction:**
  - `KeyRegistry` (supports `Ed25519` asymmetric public keys and `HMAC-SHA256` symmetric shared keys for local IPC daemon), key expiry, rotation (`key_id`), and durable revocation (`event_key_revocations` table / `KeyRecord`).
  - `LocalFileKeyProvider` uses POSIX `0o600` regular file checks (`O_NOFOLLOW`, symlink rejection).
  - `InMemoryKeyProvider` explicitly isolated for automated dev/test suites.
  - Production requirement documented: external provisioned keypair / HSM / OS keyring required before activating unattended production trust across hosts.

## 4. Database Ownership & Schema Migration v10
- Migration v10 inside `packages/unimemory/src/unimemory/db.py` (additive, non-destructive) adds to project/UPIS DB:
  - `upis_event_log`: durable event envelope ledger (`event_id`, `idempotency_key`, `event_type`, `source_module`, `project_id`, `sequence_number`, `payload_hash`, `key_id`, `signature_status`, `processing_status`, `retry_count`, `correlation_id`, `causation_id`, `proposal_id`, `error_code`, `error_message`, `received_at`, `processed_at`).
  - `upis_replay_nonces`: sequence/nonce replay window tracker per `(source_module, source_instance, project_id)`.
- Registry & Global Intelligence DB additions in `ProjectRegistry`:
  - `global_sharing_policies`: deny-by-default per-project explicit opt-in/withdrawal governance (`project_id`, `authorized`, `authorized_by`, `authorized_at`, `withdrawn_at`, `retention_policy`).
  - `global_intelligence_contributions`: lifecycle tracking (`CANDIDATE -> CLASSIFIED -> SANITIZED -> VALIDATED -> APPROVED -> AGGREGATED -> INDEXED`, plus `REJECTED`/`WITHDRAWN`).
  - `global_architectural_patterns`: privacy-safe aggregated patterns (zero project IDs/paths/secrets, enforced `contributor_count >= min_contributors`, default `3`).

## 5. CLI Architecture
- Expose canonical `upis` Typer subgroup via `packages/unimemory/src/unimemory/project_intelligence/cli.py` (`upis_app`).
- Mount `upis_app` into existing `src/uniforge/cli.py` (`uniforge upis ...`) AND `packages/unimemory/src/unimemory/cli.py` (`unimemory upis ...`) — reusing existing Typer/Rich CLI without creating a competing framework.

## 6. Dependency DAG Strategy
- `packages/unimemory` preserves clean dependency graph (`typer`, `rich`, `pydantic` + Python stdlib + optional `cryptography`/`unibus`/`uniwatch`/`univerify`/`uniexec` runtime integration).
- **Zero new cycles introduced.** Pre-existing `uniexec <-> univerify` cycle remains isolated and documented.
