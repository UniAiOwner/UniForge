# UV-C4 Persistent Replay Protection Report (`UV-C4.7`)

Implemented in `packages/univerify/src/univerify/evidence/replay_store.py`:
- `SqliteReplayStore` uses SQLite WAL + `BEGIN IMMEDIATE` atomic `INSERT` into `consumed_nonces(nonce PRIMARY KEY, ...)`.
- Verified across simulated process restart (new `SqliteReplayStore` + `IndependentAttestationVerifier` instance) and 4-thread concurrent duplicate submission (strictly 1 `PASS`, 3 `INVALID` `REPLAY_DETECTED`).
- Missing replay store under `require_persistent_replay=True` returns `INCOMPLETE` (`REPLAY_STORE_UNAVAILABLE`).
