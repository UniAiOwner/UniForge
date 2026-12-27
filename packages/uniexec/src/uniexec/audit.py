"""Development and durable tamper-evident audit sinks."""
from __future__ import annotations
import contextlib
import hashlib
import hmac
import json
import logging
import os
import re
import sqlite3
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any, Iterator, Protocol
from uuid import uuid4
from uniexec.models import AuditRecord

if sys.platform != "win32":
    import fcntl
else:  # pragma: no cover
    fcntl = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


class AuditSink(Protocol):
    def append(self, record: AuditRecord) -> None: ...


class AuditIntegrityError(RuntimeError):
    """Raised when the durable audit chain fails integrity verification."""


@dataclass(frozen=True, slots=True)
class AuditHead:
    sequence: int
    record_hash: str


class InMemoryAuditSink:
    """Thread-safe development sink. Not durable and not tamper-evident."""

    def __init__(self) -> None:
        self._records: list[AuditRecord] = []
        self._lock = Lock()

    def append(self, record: AuditRecord) -> None:
        with self._lock:
            self._records.append(record)

    def snapshot(self) -> tuple[AuditRecord, ...]:
        with self._lock:
            return tuple(self._records)


class SQLiteAuditSink:
    """SQLite WAL ledger with a SHA-256 chain and host-keyed HMAC signatures.

    Keep the signing key outside the database. For truncation detection, callers
    must persist AuditHead checkpoints outside the database being audited.
    """

    _GENESIS = "0" * 64

    def __init__(
        self,
        database_path: str,
        signing_key: bytes,
        *,
        checkpoint_path: Path | str | None = None,
    ) -> None:
        if not isinstance(database_path, str) or not Path(database_path).is_absolute():
            raise ValueError("audit database path must be an absolute path")
        if not isinstance(signing_key, bytes) or len(signing_key) < 32:
            raise ValueError("audit signing key must contain at least 32 bytes")
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._signing_key = signing_key
        self._checkpoint_path = Path(checkpoint_path) if checkpoint_path is not None else None
        self._lock = Lock()
        self._connection = sqlite3.connect(
            str(self.database_path),
            timeout=5.0,
            isolation_level=None,
            check_same_thread=False,
        )
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA synchronous=FULL")
        self._connection.execute("PRAGMA foreign_keys=ON")
        self._connection.execute("PRAGMA busy_timeout=5000")
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_records (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                payload TEXT NOT NULL,
                previous_hash TEXT NOT NULL,
                record_hash TEXT NOT NULL,
                signature TEXT NOT NULL
            )
            """
        )
        try:
            os.chmod(self.database_path, 0o600)
        except OSError:
            self.close()
            raise

    @staticmethod
    def _payload(record: AuditRecord) -> str:
        if not isinstance(record, AuditRecord):
            raise TypeError("audit sink accepts AuditRecord values only")
        fields = (
            record.event_id,
            record.task_id,
            record.actor_id,
            record.event_type,
            record.policy_version,
            record.outcome,
        )
        if any(not isinstance(value, str) or not value for value in fields):
            raise ValueError("audit record identity and event fields must be non-empty strings")
        if record.decision_id is not None and not isinstance(record.decision_id, str):
            raise ValueError("audit decision_id must be text or None")
        sensitive_tokens = (
            "secret",
            "token",
            "password",
            "passwd",
            "apikey",
            "authorization",
            "privatekey",
            "accesstoken",
            "refreshtoken",
            "clientsecret",
            "credential",
            "sessioncookie",
        )

        def _is_sensitive_key(k: str) -> bool:
            norm = re.sub(r"[^a-z0-9]", "", k.lower())
            return any(tok in norm for tok in sensitive_tokens)

        def _redact_obj(obj: Any) -> Any:
            if isinstance(obj, dict):
                return {
                    k: ("[REDACTED]" if isinstance(k, str) and _is_sensitive_key(k) else _redact_obj(v))
                    for k, v in obj.items()
                }
            if isinstance(obj, list):
                return [_redact_obj(item) for item in obj]
            return obj

        def _redact_value(k: str, v: str) -> str:
            if _is_sensitive_key(k):
                return "[REDACTED]"
            stripped = v.strip()
            if (stripped.startswith("{") and stripped.endswith("}")) or (stripped.startswith("[") and stripped.endswith("]")):
                try:
                    parsed = json.loads(stripped)
                    if isinstance(parsed, (dict, list)):
                        return json.dumps(_redact_obj(parsed), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
                except json.JSONDecodeError as exc:
                    logger.debug("Audit detail value for %s is non-JSON text: %s", k, exc)
            return v

        details = {
            key: _redact_value(key, value)
            for key, value in record.details.items()
        }
        if any(
            not isinstance(key, str)
            or not isinstance(value, str)
            or not key
            for key, value in details.items()
        ):
            raise ValueError("audit details must contain non-empty text keys and text values")
        document = {
            "event_id": record.event_id,
            "task_id": record.task_id,
            "actor_id": record.actor_id,
            "event_type": record.event_type,
            "policy_version": record.policy_version,
            "decision_id": record.decision_id,
            "outcome": record.outcome,
            "details": details,
        }
        return json.dumps(
            document,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )

    def _record_hash(self, sequence: int, previous_hash: str, payload: str) -> str:
        material = f"{sequence}:{previous_hash}:{payload}".encode()
        return hashlib.sha256(material).hexdigest()

    def _signature(self, sequence: int, previous_hash: str, record_hash: str) -> str:
        material = f"{sequence}:{previous_hash}:{record_hash}".encode("ascii")
        return hmac.new(self._signing_key, material, hashlib.sha256).hexdigest()

    @contextlib.contextmanager
    def _file_lock(self) -> Iterator[None]:
        if self._checkpoint_path is None or fcntl is None:
            yield
            return
        lock_path = self._checkpoint_path.parent / "audit.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with open(lock_path, "a+", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)

    def append(self, record: AuditRecord) -> None:
        payload = self._payload(record)
        with self._lock, self._file_lock():
            connection = self._connection
            try:
                connection.execute("BEGIN IMMEDIATE")
                previous = connection.execute(
                    "SELECT sequence, record_hash FROM audit_records "
                    "ORDER BY sequence DESC LIMIT 1"
                ).fetchone()
                sequence = 1 if previous is None else int(previous[0]) + 1
                previous_hash = self._GENESIS if previous is None else str(previous[1])
                record_hash = self._record_hash(sequence, previous_hash, payload)
                signature = self._signature(sequence, previous_hash, record_hash)
                connection.execute(
                    """
                    INSERT INTO audit_records
                    (sequence, event_id, payload, previous_hash, record_hash, signature)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sequence,
                        record.event_id,
                        payload,
                        previous_hash,
                        record_hash,
                        signature,
                    ),
                )
                connection.execute("COMMIT")
            except Exception:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise
            if self._checkpoint_path is not None:
                self._save_checkpoint_locked(
                    self._checkpoint_path,
                    AuditHead(sequence, record_hash),
                )

    def head(self) -> AuditHead:
        with self._lock, self._file_lock():
            self._verify_chain_locked()
            row = self._connection.execute(
                "SELECT sequence, record_hash FROM audit_records "
                "ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            if row is None:
                return AuditHead(0, self._GENESIS)
            return AuditHead(int(row[0]), str(row[1]))

    def verify_chain(self, expected_head: AuditHead | None = None) -> bool:
        with self._lock, self._file_lock():
            return self._verify_chain_locked(expected_head=expected_head)

    def _verify_chain_locked(self, expected_head: AuditHead | None = None) -> bool:
        rows = self._connection.execute(
            "SELECT sequence, event_id, payload, previous_hash, record_hash, signature "
            "FROM audit_records ORDER BY sequence ASC"
        ).fetchall()
        previous_hash = self._GENESIS
        expected_sequence = 1
        for (
            sequence,
            stored_event_id,
            payload,
            stored_previous,
            stored_hash,
            stored_signature,
        ) in rows:
            if int(sequence) != expected_sequence or stored_previous != previous_hash:
                raise AuditIntegrityError("audit sequence or previous-hash link is invalid")
            try:
                document = json.loads(payload)
                canonical = json.dumps(
                    document,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=True,
                )
            except (TypeError, json.JSONDecodeError) as exc:
                raise AuditIntegrityError("audit payload is not valid canonical JSON") from exc
            if not isinstance(document, dict):
                raise AuditIntegrityError("audit payload must be a JSON object")
            if canonical != payload:
                raise AuditIntegrityError("audit payload is not canonical")
            if document.get("event_id") != stored_event_id:
                raise AuditIntegrityError("audit event identifier column mismatch")
            calculated_hash = self._record_hash(expected_sequence, previous_hash, payload)
            if not hmac.compare_digest(str(stored_hash), calculated_hash):
                raise AuditIntegrityError("audit record hash mismatch")
            calculated_signature = self._signature(
                expected_sequence,
                previous_hash,
                calculated_hash,
            )
            if not hmac.compare_digest(str(stored_signature), calculated_signature):
                raise AuditIntegrityError("audit record signature mismatch")
            previous_hash = calculated_hash
            expected_sequence += 1

        actual_head = AuditHead(expected_sequence - 1, previous_hash)
        if expected_head is not None and actual_head != expected_head:
            raise AuditIntegrityError("audit head does not match external checkpoint")
        return True

    def snapshot(self) -> tuple[AuditRecord, ...]:
        with self._lock:
            self._verify_chain_locked()
            rows = self._connection.execute(
                "SELECT payload FROM audit_records ORDER BY sequence ASC"
            ).fetchall()
        records: list[AuditRecord] = []
        for (payload,) in rows:
            document = json.loads(payload)
            records.append(
                AuditRecord(
                    event_id=document["event_id"],
                    task_id=document["task_id"],
                    actor_id=document["actor_id"],
                    event_type=document["event_type"],
                    policy_version=document["policy_version"],
                    decision_id=document["decision_id"],
                    outcome=document["outcome"],
                    details=document["details"],
                )
            )
        return tuple(records)

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def save_checkpoint(self, checkpoint_path: Path | str) -> AuditHead:
        """Persist an HMAC-signed audit-head checkpoint atomically outside SQLite."""
        head = self.head()
        with self._lock, self._file_lock():
            return self._save_checkpoint_locked(checkpoint_path, head)

    def _save_checkpoint_locked(self, checkpoint_path: Path | str, head: AuditHead) -> AuditHead:
        target = Path(checkpoint_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        material = f"{head.sequence}:{head.record_hash}".encode("ascii")
        signature = hmac.new(self._signing_key, material, hashlib.sha256).hexdigest()
        payload = json.dumps(
            {
                "sequence": head.sequence,
                "record_hash": head.record_hash,
                "signature": signature,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        ).encode("utf-8")
        fd, tmp_name = tempfile.mkstemp(prefix=".audit-ckpt-", dir=str(target.parent))
        tmp_path = Path(tmp_name)
        try:
            os.chmod(tmp_path, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, target)
        except BaseException:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise
        return head

    @staticmethod
    def load_checkpoint(checkpoint_path: Path | str, signing_key: bytes) -> AuditHead:
        """Load and verify an HMAC-signed external audit-head checkpoint."""
        if not isinstance(signing_key, bytes) or len(signing_key) < 32:
            raise ValueError("audit signing key must contain at least 32 bytes")
        target = Path(checkpoint_path)
        try:
            raw = target.read_text(encoding="utf-8")
            document = json.loads(raw)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AuditIntegrityError("cannot load external audit checkpoint") from exc
        if not isinstance(document, dict) or set(document) != {"sequence", "record_hash", "signature"}:
            raise AuditIntegrityError("external audit checkpoint schema is invalid")
        sequence = document["sequence"]
        record_hash = document["record_hash"]
        signature = document["signature"]
        if (
            type(sequence) is not int
            or sequence < 0
            or not isinstance(record_hash, str)
            or not record_hash
            or not isinstance(signature, str)
            or len(signature) != 64
        ):
            raise AuditIntegrityError("external audit checkpoint values are invalid")
        expected = hmac.new(
            signing_key,
            f"{sequence}:{record_hash}".encode("ascii"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise AuditIntegrityError("external audit checkpoint signature mismatch")
        return AuditHead(sequence=sequence, record_hash=record_hash)


def new_event_id() -> str:
    return str(uuid4())
