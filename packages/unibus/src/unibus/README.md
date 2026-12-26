# `unibus` Package Modules

Implementation reference for [`packages/unibus/src/unibus/`](.).

## Module Map

| Module | Key Symbols | Responsibility |
| :--- | :--- | :--- |
| [`__init__.py`](__init__.py) | `UniBus`, `UniBusEngine`, `UDSServer`, `publish_uds_sync`, `is_uds_server_alive` | Public package exports and Pydantic model re-exports. |
| [`config.py`](config.py) | `CANONICAL_SOCKET_PATH`, `CANONICAL_DB_PATH`, `DEFAULT_LEASE_TTL_SECONDS`, `MAX_LEASE_TTL_SECONDS`, `MAX_EVENT_BYTES`, `STALE_HEARTBEAT_THRESHOLD_SECONDS` | Canonical socket/DB paths and operational bounds (1 MiB max event, 3600s max lease TTL). |
| [`db.py`](db.py) | `DatabaseManager`, `SCHEMA_SQL` | SQLite WAL initialization, `BEGIN IMMEDIATE` transaction context manager, and 7-table schema. |
| [`models.py`](models.py) | `EventPriority`, `EventStatus`, `DecisionStatus`, `AgentStatus`, `ConstraintRecord`, `DecisionRecord`, `WorkLeaseRecord`, `EventRecord`, `AgentHeartbeatRecord`, `MeshEnvelope`, `BlackboardEntry`, `ViewClock` | Pydantic v2 schemas, UTC ISO normalization (`parse_utc_iso`), and vector-clock race detection (`ViewClock.has_write_race`). |
| [`bus.py`](bus.py) | `UniBus` | Core engine composing `_BusLeasesMixin`, `_BusEventsMixin`, and `_BusMeshMixin` with constraints, ADRs, heartbeats, `doctor()`, and `status()`. |
| [`bus_leases.py`](bus_leases.py) | `_BusLeasesMixin` | Atomic `acquire_lease`, deadlock-free `acquire_leveled_lease`, `renew_lease`, `release_lease`, `reap_expired_leases`, and `detect_concurrent_write_race`. |
| [`bus_events.py`](bus_events.py) | `_BusEventsMixin`, `_SQL_BATCH_SIZE`, `_batched`, `_topic_to_like_pattern` | Priority-ordered `publish_event`, `poll_events` (supports `*` wildcard), `claim_event`, `claim_next_event`, `nack_event`, `reap_stale_claimed_events`, `expire_old_events`, and `purge_resolved_events`. |
| [`bus_mesh.py`](bus_mesh.py) | `_BusMeshMixin` | Loop-bounded `publish_mesh_envelope` (`mesh_dedup` idempotency) and `upsert_blackboard` / `read_blackboard` / `reap_expired_blackboard`. |
| [`uds.py`](uds.py) | `UDSServer`, `publish_uds_sync`, `is_uds_server_alive`, `subscribe_uds_events`, `sign_ipc_payload`, `verify_ipc_payload` | Async UDS broadcast server (`0o177` socket umask), Windows TCP loopback fallback, and optional HMAC-SHA256 payload authentication. |
| [`contracts.py`](contracts.py) | `ContextCategory`, `LoadingStage`, `EpistemicKind`, `ContextProvenance`, `ContextCandidate`, `resolve_gov_dir`, `register_gov_dir_hook` | Layer-0 zero-dependency contracts shared across UniForge packages. |
| [`engine.py`](engine.py) | `UniBusEngine` | Compatibility alias for `UniBus`. |
| [`cli.py`](cli.py) | `app`, `get_bus`, `doctor`, `status` | Typer CLI (`unibus`) with `constraint`, `decision`, `lease`, `event`, `agent`, and `daemon` subcommands. |

## Key Invariants

1. **Atomic Lease Acquisition**: `acquire_lease` runs inside `BEGIN IMMEDIATE` so two agents cannot acquire the same `resource_id` simultaneously. `acquire_leveled_lease` rejects acquisitions where `level <= max(held_levels)`.
2. **Loop-Bounded Mesh**: `MeshEnvelope.can_propagate()` drops envelopes whose `hop_count > max_hops` (`1 <= max_hops <= 10`), and `mesh_dedup` prevents duplicate processing of identical `idempotency_key` values.
3. **Bounded Payloads**: Both `publish_event` and `UDSServer._handle_client` enforce `MAX_EVENT_BYTES` (1,048,576 bytes).
