# UniBus

**Sovereign Real-Time Unix Domain Socket IPC & Shared Blackboard Subsystem**

UniBus provides conflict-free multi-agent coordination, distributed work-mutex leases, priority event pub/sub, architectural constraints, decision records, and Layer-0 shared contracts across the UniForge monorepo.

## Architecture

UniBus combines two complementary planes in [`UniBus`](src/unibus/bus.py) (aliased as `UniBusEngine` in [`src/unibus/engine.py`](src/unibus/engine.py)):

1. **Persistent Shared State (SQLite WAL)**: [`DatabaseManager`](src/unibus/db.py) manages `~/.unicortex/unibus.db` (`CANONICAL_DB_PATH`) with `PRAGMA journal_mode = WAL`, `PRAGMA busy_timeout = 5000`, `PRAGMA synchronous = NORMAL`, and `BEGIN IMMEDIATE` transactions across 7 tables (`architectural_constraints`, `architectural_decisions`, `work_leases`, `bus_events`, `agent_heartbeats`, `mesh_blackboard`, `mesh_dedup`).
2. **Real-Time IPC Broadcast (`UDSServer`)**: [`src/unibus/uds.py`](src/unibus/uds.py) runs an async Unix Domain Socket server (`$XDG_RUNTIME_DIR/unibus.sock` / `/run/user/<uid>/unibus.sock` with `0o177` umask, falling back to `/tmp/unibus.sock`) for sub-0.1ms fan-out. When `UNIBUS_IPC_SECRET` (or `secret_token`) is configured, packets are signed and verified with HMAC-SHA256 (`sign_ipc_payload`, `verify_ipc_payload`).

## Core Capabilities & Invariants

- **Distributed Work Mutex Leases** ([`src/unibus/bus_leases.py`](src/unibus/bus_leases.py)):
  - `acquire_lease` atomically claims `resource_id` with TTL clamped to `[1, 3600]` seconds (`MAX_LEASE_TTL_SECONDS`).
  - `acquire_leveled_lease` enforces strict lock-order hierarchy (`level > max(held_levels)`) to prevent deadlocks (`LEASE_ORDER_VIOLATION`).
  - `detect_concurrent_write_race` uses [`ViewClock`](src/unibus/models.py) vector clocks to detect happens-before write races.
- **Priority Event Pub/Sub** ([`src/unibus/bus_events.py`](src/unibus/bus_events.py)):
  - `publish_event` enforces `MAX_EVENT_BYTES` (1 MiB), persists to `bus_events`, and broadcasts via `publish_uds_sync`.
  - Events are ordered by `EventPriority` (`CRITICAL` > `HIGH` > `NORMAL` > `LOW`) and support `claim_event`, `claim_next_event`, `nack_event` (transitions to `DEAD_LETTER` after `max_retries`), `reap_stale_claimed_events`, and `resolve_event`.
- **Loop-Bounded Mesh & Shared Blackboard** ([`src/unibus/bus_mesh.py`](src/unibus/bus_mesh.py)):
  - `publish_mesh_envelope` enforces `MeshEnvelope.can_propagate()` (`hop_count <= max_hops`) and deduplicates via `mesh_dedup` (`idempotency_key`).
  - `upsert_blackboard` / `read_blackboard` maintain TTL-backed `BlackboardEntry` records per `(mission_id, pillar)`.
- **Constraints, ADRs & Heartbeats** ([`src/unibus/bus.py`](src/unibus/bus.py)):
  - Versioned `ConstraintRecord` tuple space (`set_constraint`, `get_constraint`, `list_constraints`).
  - `DecisionRecord` ledger (`log_decision`, `supersede_decision`, `revoke_decision`).
  - `AgentHeartbeatRecord` liveness tracking (`record_heartbeat`, `list_agents`, `reap_stale_agents`).
- **Layer-0 Shared Contracts** ([`src/unibus/contracts.py`](src/unibus/contracts.py)):
  - Zero cross-package imports; defines `ContextCategory`, `LoadingStage`, `EpistemicKind`, `ContextProvenance`, `ContextCandidate`, and `resolve_gov_dir` / `register_gov_dir_hook`.

## CLI Usage

Entrypoint defined in [`pyproject.toml`](pyproject.toml) (`unibus = "unibus.cli:main"`):

```bash
unibus doctor
unibus status

unibus constraint set MAX_TOKEN_LIMIT 8192 --domain PERFORMANCE --unit tokens
unibus constraint get MAX_TOKEN_LIMIT
unibus constraint list

unibus decision log "Enforce Zero Suppress" --status ACCEPTED --rationale "Law-000 invariant"
unibus decision list

unibus lease acquire file:src/engine.py --owner python_engineer --ttl 120
unibus lease list
unibus lease release file:src/engine.py --owner python_engineer

unibus event publish security.alert '{"type": "secret_leak"}' --priority CRITICAL
unibus event poll
unibus event claim <event_id> --agent security_prime
unibus event resolve <event_id>

unibus agent heartbeat python_engineer --task "Refactoring engine"
unibus agent list
```

## Runtime Requirements & Honest Limitations

- **Requirements**: Python `>=3.10`, `typer>=0.12.0`, `rich>=13.7.0`, `pydantic>=2.7.0`.
- **Platform Transport**: Native `AF_UNIX` UDS requires a POSIX OS. On `win32`, `UDSServer` falls back to a `127.0.0.1:0` TCP loopback socket and writes `host:port` to `socket_path`; set `UNIBUS_IPC_SECRET` to authenticate loopback traffic.
- **Daemon Optionality**: If no `UDSServer` daemon is running, `publish_uds_sync` is a no-op; subscribers must poll SQLite WAL (`poll_events` / `claim_next_event`).
- **Concurrency Ceiling**: SQLite WAL serializes writers via `BEGIN IMMEDIATE` with a `5000 ms` `busy_timeout`; sustained multi-process write contention beyond that window will raise `sqlite3.OperationalError`.

## Further Documentation

- [`src/unibus/README.md`](src/unibus/README.md) — Module-by-module implementation reference.
- [`tests/`](tests/) — Unit and hardening test suites (`pytest`).
