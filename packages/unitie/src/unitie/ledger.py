"""SQLite WAL derived TemporalEvidenceLedger for UniTIE (`UF-TIE-02`)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from unitie.contracts import ArtifactRef, EvidenceRef, TemporalSystemSnapshot


def _iso_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def _artifact_id(project_scope: str, path: str) -> str:
    digest = hashlib.sha256(f"{project_scope}:{path}".encode("utf-8")).hexdigest()[:16]
    return f"art-{digest}"


class TemporalEvidenceLedger:
    """Derived content-addressed store in `.uniforge/unitie.db` (never mutates UPIS/UniGov)."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS watermarks (
                    project_scope TEXT PRIMARY KEY,
                    last_indexed_commit_sha TEXT NOT NULL,
                    is_shallow INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS blobs (
                    sha256 TEXT PRIMARY KEY,
                    byte_size INTEGER NOT NULL,
                    first_seen_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS commits (
                    project_scope TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    commit_sha TEXT NOT NULL,
                    author_hash TEXT NOT NULL,
                    event_time TEXT NOT NULL,
                    tx_from TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    PRIMARY KEY (project_scope, commit_sha)
                );
                CREATE TABLE IF NOT EXISTS commit_deltas (
                    project_scope TEXT NOT NULL,
                    commit_sha TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    path TEXT NOT NULL,
                    renamed_from TEXT,
                    artifact_sha256 TEXT NOT NULL,
                    FOREIGN KEY (artifact_sha256) REFERENCES blobs(sha256)
                );
                CREATE TABLE IF NOT EXISTS evidence (
                    evidence_id TEXT PRIMARY KEY,
                    source_kind TEXT NOT NULL,
                    source_uri TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    authority TEXT NOT NULL,
                    event_time TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    project_scope TEXT NOT NULL
                );
                """
            )

    def get_watermark(self, project_scope: str) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT last_indexed_commit_sha FROM watermarks WHERE project_scope = ?",
                (project_scope,),
            ).fetchone()
            return str(row["last_indexed_commit_sha"]) if row else None

    def next_commit_seq(self, project_scope: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) AS max_seq FROM commits WHERE project_scope = ?",
                (project_scope,),
            ).fetchone()
            return int(row["max_seq"]) + 1

    def record_commit_deltas(
        self,
        *,
        project_scope: str,
        seq: int,
        commit_sha: str,
        author_hash: str,
        event_time: datetime,
        tx_from: datetime,
        subject: str,
        deltas: List[Tuple[str, str, Optional[str], str, int]],
        is_shallow: bool = False,
    ) -> None:
        event_iso = _iso_utc(event_time)
        tx_iso = _iso_utc(tx_from)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO commits
                (project_scope, seq, commit_sha, author_hash, event_time, tx_from, subject)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (project_scope, seq, commit_sha, author_hash, event_iso, tx_iso, subject),
            )
            for status, path, renamed_from, blob_sha, byte_size in deltas:
                conn.execute(
                    "INSERT OR IGNORE INTO blobs (sha256, byte_size, first_seen_at) VALUES (?, ?, ?)",
                    (blob_sha, byte_size, tx_iso),
                )
                conn.execute(
                    """
                    INSERT INTO commit_deltas
                    (project_scope, commit_sha, seq, status, path, renamed_from, artifact_sha256)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (project_scope, commit_sha, seq, status, path, renamed_from, blob_sha),
                )
            conn.execute(
                """
                INSERT INTO watermarks (project_scope, last_indexed_commit_sha, is_shallow, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(project_scope) DO UPDATE SET
                    last_indexed_commit_sha = excluded.last_indexed_commit_sha,
                    is_shallow = excluded.is_shallow,
                    updated_at = excluded.updated_at
                """,
                (project_scope, commit_sha, int(is_shallow), tx_iso),
            )

    def record_evidence(self, ev: EvidenceRef) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO evidence
                (evidence_id, source_kind, source_uri, sha256, authority, event_time, observed_at, project_scope)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev.evidence_id,
                    ev.source_kind,
                    ev.source_uri,
                    ev.sha256,
                    ev.authority,
                    _iso_utc(ev.event_time),
                    _iso_utc(ev.observed_at),
                    ev.project_scope,
                ),
            )

    def reconstruct_snapshot(
        self,
        project_scope: str,
        *,
        as_of_commit_sha: Optional[str] = None,
        as_of_time: Optional[datetime] = None,
    ) -> TemporalSystemSnapshot:
        """Reconstruct `TemporalSystemSnapshot` as of a commit or event_time (no future leakage)."""
        with self._connect() as conn:
            wm = conn.execute(
                "SELECT is_shallow FROM watermarks WHERE project_scope = ?",
                (project_scope,),
            ).fetchone()
            is_shallow = bool(wm["is_shallow"]) if wm else True

            target_seq: Optional[int] = None
            target_commit = as_of_commit_sha
            target_time = as_of_time

            if as_of_commit_sha is not None:
                row = conn.execute(
                    "SELECT seq, event_time FROM commits WHERE project_scope = ? AND commit_sha = ?",
                    (project_scope, as_of_commit_sha),
                ).fetchone()
                if row is None:
                    raise KeyError(f"Unknown commit_sha {as_of_commit_sha} for {project_scope}")
                target_seq = int(row["seq"])
                target_time = datetime.fromisoformat(str(row["event_time"]))
            elif as_of_time is not None:
                as_of_iso = _iso_utc(as_of_time)
                row = conn.execute(
                    """
                    SELECT seq, commit_sha, event_time FROM commits
                    WHERE project_scope = ? AND event_time <= ?
                    ORDER BY seq DESC LIMIT 1
                    """,
                    (project_scope, as_of_iso),
                ).fetchone()
                if row is not None:
                    target_seq = int(row["seq"])
                    target_commit = str(row["commit_sha"])
                    target_time = datetime.fromisoformat(str(row["event_time"]))
            else:
                row = conn.execute(
                    """
                    SELECT seq, commit_sha, event_time FROM commits
                    WHERE project_scope = ? ORDER BY seq DESC LIMIT 1
                    """,
                    (project_scope,),
                ).fetchone()
                if row is not None:
                    target_seq = int(row["seq"])
                    target_commit = str(row["commit_sha"])
                    target_time = datetime.fromisoformat(str(row["event_time"]))

            if target_seq is None or target_time is None:
                return TemporalSystemSnapshot(
                    snapshot_id=f"snap-{project_scope}-empty",
                    project_scope=project_scope,
                    commit_sha=None,
                    as_of_time=as_of_time or datetime.now(timezone.utc),
                    partial_history=True,
                    coverage_ratio=0.0,
                    missing_domains=["git_history", "ui_design", "runtime", "ci"],
                )

            rows = conn.execute(
                """
                SELECT status, path, renamed_from, artifact_sha256
                FROM commit_deltas
                WHERE project_scope = ? AND seq <= ?
                ORDER BY seq ASC
                """,
                (project_scope, target_seq),
            ).fetchall()

            state: Dict[str, ArtifactRef] = {}
            for r in rows:
                status = str(r["status"])
                path = str(r["path"])
                renamed_from = str(r["renamed_from"]) if r["renamed_from"] else None
                sha256 = str(r["artifact_sha256"])

                if status.startswith("D"):
                    state.pop(path, None)
                    continue
                if status.startswith("R") and renamed_from:
                    prev = state.pop(renamed_from, None)
                    state[path] = ArtifactRef(
                        artifact_id=prev.artifact_id if prev else _artifact_id(project_scope, path),
                        artifact_kind="code",
                        project_scope=project_scope,
                        path=path,
                        sha256=sha256,
                        renamed_from=renamed_from,
                        supersedes=prev.sha256 if prev else None,
                    )
                    continue
                prev = state.get(path)
                state[path] = ArtifactRef(
                    artifact_id=prev.artifact_id if prev else _artifact_id(project_scope, path),
                    artifact_kind="code",
                    project_scope=project_scope,
                    path=path,
                    sha256=sha256,
                    renamed_from=prev.renamed_from if prev else None,
                    supersedes=prev.sha256 if prev and prev.sha256 != sha256 else None,
                )

            return TemporalSystemSnapshot(
                snapshot_id=f"snap-{project_scope}-{(target_commit or 'none')[:12]}",
                project_scope=project_scope,
                commit_sha=target_commit,
                as_of_time=target_time,
                partial_history=is_shallow,
                coverage_ratio=0.5 if is_shallow else 1.0,
                artifacts=sorted(state.values(), key=lambda a: a.path),
                missing_domains=["ui_design", "runtime", "ci"],
                evidence_ids=[f"git:{target_commit}"] if target_commit else [],
            )
