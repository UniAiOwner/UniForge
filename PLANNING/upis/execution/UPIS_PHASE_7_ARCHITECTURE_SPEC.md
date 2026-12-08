# UPIS Phase 7 Production Readiness Architecture Specification (`Phase 7.0`)

**Protocol:** UADP v1.0  
**Status:** Production Readiness & Trust Operations Design Baseline  
**Architecture Reference:** `UPIS_MASTER_ARCHITECTURE_V1.md` + `UPIS-ADR-013` + `UPIS_PHASE_6_ARCHITECTURE_SPEC.md`

---

## 1. Phase 7 Scope & Founder-Gated Activation Boundary
Phase 7 transitions UPIS from an operationally integrated subsystem (Phases 1–6) into a production-hardened, recoverable, independently auditable system while enforcing strict founder activation gates:
- **Included:**
  1. Key lifecycle hardening (`CREATED -> ACTIVE -> ROTATION_PENDING -> ROTATED -> REVOKED`), vendor-neutral `EventKeyProvider` extensions (`provider_health()`, `list_key_metadata()`, `KeyProviderUnavailableError` fail-closed handling), zero-secret-exposure guarantees.
  2. Global Intelligence re-identification & metadata-leakage defense verification + non-mutating Founder Decision Package.
  3. Event pipeline crash recovery, concurrency safety (SQLite WAL), bounded retry escalation, dead-letter inspection (`inspect_failed_events`), and cryptographically gated `safe_replay_event`.
  4. Verified online SQLite WAL backup and disposable restore drills reusing `unimemory.db.backup_database` and `unimemory.db.restore_database`.
  5. Truly non-mutating, read-only `upis doctor` enhancements (`--verbose`, provider health, key metadata counts, dead-letter / oldest pending age, global sharing policies, adapter readiness, dependency DAG status).
  6. Architectural investigation & Founder Decision Package for the pre-existing root `uniexec <-> univerify` dependency cycle (`UPIS_PHASE_7_DEPENDENCY_CYCLE_DECISION.md`).
  7. Expanded deterministic 1,000- and 10,000-scale benchmarks, 8 end-to-end operational drills (Workflows A–H), sequential monorepo regression certification, and operational runbooks.
- **Strictly Deferred to Explicit Founder Provisioning / Approval:**
  - Selecting and binding a production external KMS / OS keyring / HSM backend.
  - Generating or storing production signing keys / secrets.
  - Enabling `authorize_project_sharing` on any real workspace project.
  - Refactoring `packages/uniexec` / `packages/univerify` to resolve the pre-existing root AST import cycle.

---

## 2. Vendor-Neutral Key Management & Lifecycle State Machine
```
[CREATED] --(activate)--> [ACTIVE] --(begin_rotation)--> [ROTATION_PENDING] --(complete_rotation)--> [ROTATED]
    |                        |                                  |                                        |
    +------------------------+--(revoke)------------------------+----------------------------------------+--> [REVOKED]
```

### State Invariants
- **`CREATED`**: Key exists in provider inventory before cutover (`sign` and `verify` DENIED fail-closed with `KEY_NOT_ACTIVE`).
- **`ACTIVE`**: Authorized to sign new outgoing envelopes and verify incoming signatures within `[not_before, expires_at]`.
- **`ROTATION_PENDING`**: Overlap window during key rotation. New events sign with the superseding `ACTIVE` key; in-flight events signed with the `ROTATION_PENDING` key continue to verify within `[not_before, expires_at]`.
- **`ROTATED`**: Overlap window closed; key retired (`sign` and `verify` DENIED with `KEY_ROTATED` / no silent grace bypass).
- **`REVOKED`**: Immediately terminated locally (`upis_event_key_revocations`) and/or at provider (`sign` and `verify` DENIED with `KEY_REVOKED`).

### Provider Health & Zero-Secret Introspection
- `EventKeyProvider` implementations (`InMemoryKeyProvider`, `LocalFileKeyProvider`, vendor-neutral `ExternalKmsKeyProvider`) expose:
  - `provider_health() -> KeyProviderHealth` (`provider_type`, `status`: `HEALTHY | DEGRADED | UNPROVISIONED | UNAVAILABLE`, `available: bool`, `key_count: int`, `details: str`).
  - `list_key_metadata() -> list[KeyMetadata]` returning `key_id`, `source_module`, `algorithm`, `lifecycle_state`, `not_before`, `expires_at`, `revoked`, `rotated_to_key_id` — **never** exposing raw secrets or private keys.
- **Provider Outage Fail-Closed Rule:** If `key_provider.get_key()` raises `KeyProviderUnavailableError` (or any provider I/O error), `EventSecurityProcessor.process_event()` NEVER authenticates or accepts unsigned events; it transitions cleanly to `RETRY_PENDING` (or `PROCESSING_FAILED` once `retry_count >= max_retries`) with `authenticated=False` and `error_code="KEY_PROVIDER_UNAVAILABLE"`.

---

## 3. Event Recovery, Dead-Letter Inspection & Safe Replay
- **Failure States:** `INVALID_SIGNATURE`, `INVALID_SCHEMA`, `UNAUTHORIZED_PROJECT`, `REJECTED`, `RETRY_PENDING`, `PROCESSING_FAILED`.
- **Dead-Letter Diagnostics:** `EventSecurityProcessor.inspect_event_log()` and `inspect_failed_events()` return sanitized summaries (`event_id`, `event_type`, `project_id`, `signature_status`, `processing_status`, `retry_count`, `max_retries`, `error_code`, `received_at`, `age_seconds`, oldest pending event age).
- **Safe Replay (`safe_replay_event`):**
  - Strictly eligible ONLY for events currently in `RETRY_PENDING` or `PROCESSING_FAILED`.
  - Refuses replay (`PermissionError`/`ValueError`) for `INVALID_SIGNATURE`, `REJECTED`, `INVALID_SCHEMA`, `UNAUTHORIZED_PROJECT`, or already-`PROCESSED` events.
  - Re-executes the FULL `process_event()` pipeline (payload SHA-256 verification -> key lifecycle & revocation check -> cryptographic signature check -> timestamp/sequence guard -> schema/project guard -> handler), guaranteeing failed replays cannot bypass authentication or duplicate idempotent proposals.

---

## 4. Global Intelligence Privacy & Re-Identification Controls
- Strengthened sanitization inside `GlobalIntelligenceLayer.sanitize_and_validate()` blocks:
  - Cross-separator project token variants (e.g., `proj_alpha` -> `proj alpha`, `proj-alpha`).
  - Internal artifact / event / entity / hash identifiers (`evt_...`, `prop-...`, `kn-...`, 32–64 hex digests).
  - Existing strict gates: paths, raw code, emails/IPs, secrets, disallowed categories, short/vague text, `<3` distinct contributors, human-only approval/withdrawal.
- All findings and policy options are packaged in `UPIS_PHASE_7_GLOBAL_PRIVACY_AUDIT.md` without modifying real project policies.

---

## 5. Strictly Read-Only `upis doctor` Observability
- `upis doctor` opens `.uniforge/registry/project_registry.db`, `.uniforge/projects/<id>/intelligence.db`, `.uniforge/registry/global_intelligence.db`, and optional `.unigov/state.db` / `unibus` strictly read-only (`ConnectionMode.READ_ONLY` / URI `?mode=ro` when files exist; zero directory/DB creation on missing paths).
- `--verbose` expands diagnostics with:
  - Key provider health summary and non-secret key lifecycle counts (`ACTIVE`, `ROTATION_PENDING`, `ROTATED`, `REVOKED`, expired).
  - Event retry/dead-letter breakdown and `oldest_pending_age_seconds`.
  - Global sharing policy status for the inspected project (`authorized` default `False`).
  - Adapter readiness indicators (`UniWatch`, `UniVerify`, `UniExec`, `UniBus`).
  - Monorepo dependency DAG check summary (without mutating `uniforge`/`uniexec`/`univerify`).
