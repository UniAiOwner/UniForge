"""
UV-C4 Persistent SQLite WAL Replay Protection Store.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Tuple


class ReplayStoreUnavailableError(RuntimeError):
    """Raised fail-closed when the persistent replay store cannot be accessed."""


class SqliteReplayStore:
    """
    Crash-safe, multi-process atomic nonce replay protection backed by SQLite WAL.
    """

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            with self._connect() as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("PRAGMA busy_timeout=5000;")
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS consumed_nonces (
                        nonce TEXT PRIMARY KEY,
                        attestation_id TEXT NOT NULL,
                        artifact_digest TEXT NOT NULL,
                        expires_at TEXT NOT NULL,
                        consumed_at TEXT NOT NULL
                    )
                    """
                )
        except sqlite3.Error as exc:
            raise ReplayStoreUnavailableError(f"Replay store unavailable: {exc}") from exc

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=5.0, isolation_level=None)

    def consume_nonce(
        self,
        nonce: str,
        *,
        attestation_id: str,
        artifact_digest: str,
        expires_at: str = "",
    ) -> Tuple[bool, Optional[str]]:
        """Atomically register `nonce`. Returns `(False, reason)` if already consumed."""
        if not nonce or not nonce.strip():
            return False, "INVALID_NONCE: empty nonce rejected."
        now_iso = datetime.now(timezone.utc).isoformat()
        try:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    """
                    INSERT INTO consumed_nonces (nonce, attestation_id, artifact_digest, expires_at, consumed_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (nonce, attestation_id, artifact_digest, expires_at, now_iso),
                )
                conn.execute("COMMIT;")
                return True, None
            except sqlite3.IntegrityError:
                conn.execute("ROLLBACK;")
                return False, f"REPLAY_DETECTED: nonce '{nonce}' already consumed."
            finally:
                conn.close()
        except sqlite3.Error as exc:
            raise ReplayStoreUnavailableError(f"Replay store write failed: {exc}") from exc

    def prune_expired(self, *, now: Optional[datetime] = None) -> int:
        cur_iso = (now or datetime.now(timezone.utc)).isoformat()
        try:
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM consumed_nonces WHERE expires_at != '' AND expires_at < ?",
                    (cur_iso,),
                )
                return cur.rowcount or 0
        except sqlite3.Error as exc:
            raise ReplayStoreUnavailableError(f"Replay store prune failed: {exc}") from exc
