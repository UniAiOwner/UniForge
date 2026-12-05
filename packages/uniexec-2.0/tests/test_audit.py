from __future__ import annotations

import sqlite3
import stat
from pathlib import Path

import pytest

from uniexec2.audit import AuditHead, AuditIntegrityError, SQLiteAuditSink
from uniexec2.models import AuditRecord


def record(event_id: str = "event-1", outcome: str = "SUCCESS") -> AuditRecord:
    return AuditRecord(
        event_id=event_id,
        task_id="task-42",
        actor_id="agent-7",
        event_type="EXECUTION_FINISHED",
        policy_version="policy-2",
        decision_id="decision-9",
        outcome=outcome,
        details={"backend": "linux", "reason": "completed"},
    )


def sink(path: Path, key: bytes = b"a" * 32) -> SQLiteAuditSink:
    return SQLiteAuditSink(str(path), key)


def test_sqlite_audit_persists_and_verifies_hash_chain(tmp_path: Path) -> None:
    path = tmp_path / "audit.sqlite3"
    audit = sink(path)
    audit.append(record())
    audit.append(record("event-2", "BLOCKED"))
    checkpoint = audit.head()
    assert checkpoint.sequence == 2
    assert audit.verify_chain(expected_head=checkpoint)
    assert audit.snapshot() == (record(), record("event-2", "BLOCKED"))
    audit.close()

    reopened = sink(path)
    assert reopened.verify_chain(expected_head=checkpoint)
    assert reopened.snapshot() == (record(), record("event-2", "BLOCKED"))
    reopened.close()


def test_sqlite_audit_database_is_created_with_private_permissions(tmp_path: Path) -> None:
    path = tmp_path / "private-audit.sqlite3"
    audit = sink(path)
    audit.close()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_sqlite_audit_detects_payload_tampering(tmp_path: Path) -> None:
    path = tmp_path / "tampered.sqlite3"
    audit = sink(path)
    audit.append(record())
    audit.close()

    connection = sqlite3.connect(path)
    connection.execute(
        "UPDATE audit_records SET payload = ? WHERE sequence = 1",
        ('{"outcome":"ALTERED"}',),
    )
    connection.commit()
    connection.close()

    reopened = sink(path)
    with pytest.raises(AuditIntegrityError, match="event identifier|canonical|hash"):
        reopened.verify_chain()
    reopened.close()


def test_external_head_checkpoint_detects_tail_truncation(tmp_path: Path) -> None:
    path = tmp_path / "truncated.sqlite3"
    audit = sink(path)
    audit.append(record())
    audit.append(record("event-2"))
    checkpoint = audit.head()
    audit.close()

    connection = sqlite3.connect(path)
    connection.execute("DELETE FROM audit_records WHERE sequence = 2")
    connection.commit()
    connection.close()

    reopened = sink(path)
    assert reopened.verify_chain()
    with pytest.raises(AuditIntegrityError, match="checkpoint"):
        reopened.verify_chain(expected_head=checkpoint)
    reopened.close()


def test_wrong_signing_key_fails_chain_verification(tmp_path: Path) -> None:
    path = tmp_path / "wrong-key.sqlite3"
    audit = sink(path)
    audit.append(record())
    audit.close()

    reopened = sink(path, b"b" * 32)
    with pytest.raises(AuditIntegrityError, match="signature"):
        reopened.verify_chain()
    reopened.close()


def test_duplicate_event_id_is_rejected(tmp_path: Path) -> None:
    audit = sink(tmp_path / "duplicate.sqlite3")
    audit.append(record())
    with pytest.raises(sqlite3.IntegrityError):
        audit.append(record())
    assert audit.verify_chain()
    audit.close()


def test_empty_ledger_has_genesis_head(tmp_path: Path) -> None:
    audit = sink(tmp_path / "empty.sqlite3")
    assert audit.head() == AuditHead(0, "0" * 64)
    assert audit.verify_chain()
    audit.close()


def test_sqlite_audit_detects_event_id_column_tampering(tmp_path: Path) -> None:
    path = tmp_path / "event-id-tampered.sqlite3"
    audit = sink(path)
    audit.append(record())
    audit.close()

    connection = sqlite3.connect(path)
    connection.execute(
        "UPDATE audit_records SET event_id = ? WHERE sequence = 1",
        ("forged-event-id",),
    )
    connection.commit()
    connection.close()

    reopened = sink(path)
    with pytest.raises(AuditIntegrityError, match="event identifier"):
        reopened.verify_chain()
    reopened.close()
