# UPIS Phase 6 Versioned Event Contracts & Registry (`Phase 6.0`)

**Schema Version Default:** `1.0`

---

## 1. Signed Event Envelope (`UpisEventEnvelope`)
| Field | Type | Constraints / Semantics |
| :--- | :--- | :--- |
| `event_id` | `str` | Unique event ID (e.g. `evt_<hex>`) |
| `event_type` | `str` | Registered canonical type from §2 |
| `schema_version` | `str` | Semver/version string (`"1.0"`) |
| `source_module` | `str` | `uniwatch` \| `univerify` \| `uniexec` \| `unibus` \| `upis` |
| `source_instance` | `str` | Emitter instance/host/session identifier |
| `project_id` | `str` | Validated project scope (`^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$`) |
| `aggregate_id` | `str` | Affected artifact, task, requirement, or module ID |
| `occurred_at` | `str` | ISO-8601 UTC timestamp |
| `emitted_at` | `str` | ISO-8601 UTC timestamp |
| `sequence_number` | `int \| None` | Monotonic per `(source_module, source_instance, project_id)` when supplied |
| `correlation_id` | `str` | End-to-end trace ID |
| `causation_id` | `str` | Parent event ID or trigger ID |
| `idempotency_key` | `str` | Unique deterministic deduplication key |
| `payload` | `dict[str, Any]` | Strictly validated per-event-type payload |
| `payload_hash` | `str` | SHA-256 hex digest of canonical JSON (`sort_keys=True, separators=(",", ":")`) |
| `key_id` | `str` | Registered signing key identifier |
| `signature_algorithm` | `str` | `Ed25519` \| `HMAC-SHA256` \| `none` |
| `signature` | `str` | Base64 (`Ed25519`) or hex (`HMAC-SHA256`) signature over canonical signing preimage |
| `provenance` | `dict[str, Any]` | Source module metadata, file path/commit/run context |

## 2. Registered Event Types
- **UniWatch:** `watch.source_discovered`, `watch.source_changed`, `watch.source_deleted`, `watch.hash_changed`, `watch.syntax_violation`, `watch.monitoring_error`
- **UniVerify:** `verify.started`, `verify.completed`, `verify.passed`, `verify.failed`, `verify.evidence_invalidated`, `verify.unavailable`
- **UniExec:** `exec.started`, `exec.completed`, `exec.failed`, `exec.blocked`, `exec.cancelled`, `exec.evidence_produced`
- **UniBus:** `bus.event_published`, `bus.event_delivered`, `bus.event_rejected`, `bus.retry_exhausted`, `bus.processing_failed`
- **UPIS Governance / Global:** `upis.proposal_staged`, `upis.proposal_integrated`, `upis.global_pattern_aggregated`

## 3. Event Processing Lifecycle States
- Forward happy path: `RECEIVED -> AUTHENTICATED -> VALIDATED -> ACCEPTED -> PROCESSED`
- Terminal/Failure outcomes:
  - `REJECTED`
  - `DUPLICATE`
  - `INVALID_SIGNATURE`
  - `INVALID_SCHEMA`
  - `UNAUTHORIZED_PROJECT`
  - `PROCESSING_FAILED`
  - `RETRY_PENDING`
