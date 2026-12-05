"""Small audit sink abstraction; durable tamper-evident storage comes later."""
from __future__ import annotations

from threading import Lock
from uuid import uuid4

from uniexec2.models import AuditRecord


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


def new_event_id() -> str:
    return str(uuid4())