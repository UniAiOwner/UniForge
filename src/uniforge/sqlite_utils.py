"""Shared SQLite connection helpers with WAL mode, busy_timeout, and safe closing."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def connect_sqlite(
    db_path: str | Path,
    *,
    readonly: bool = False,
    timeout: float = 5.0,
    busy_timeout_ms: int = 5000,
    row_factory: type[sqlite3.Row] | None = None,
    wal: bool = True,
) -> sqlite3.Connection:
    """Open a SQLite connection configured with busy_timeout and optional WAL mode."""
    path_str = str(db_path)
    if readonly:
        uri = path_str if path_str.startswith("file:") else f"file:{Path(db_path)}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=timeout)
    else:
        conn = sqlite3.connect(path_str, timeout=timeout)
    try:
        if row_factory is not None:
            conn.row_factory = row_factory
        conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
        if wal and not readonly:
            conn.execute("PRAGMA journal_mode = WAL")
    except Exception:
        conn.close()
        raise
    return conn


@contextmanager
def sqlite_connection(
    db_path: str | Path,
    *,
    readonly: bool = False,
    timeout: float = 5.0,
    busy_timeout_ms: int = 5000,
    row_factory: type[sqlite3.Row] | None = None,
    wal: bool = True,
) -> Iterator[sqlite3.Connection]:
    """Context manager that always closes the SQLite connection in a finally block."""
    conn = connect_sqlite(
        db_path,
        readonly=readonly,
        timeout=timeout,
        busy_timeout_ms=busy_timeout_ms,
        row_factory=row_factory,
        wal=wal,
    )
    try:
        yield conn
    finally:
        conn.close()
