"""Reactive Mesh Dispatcher & 2-Way Negotiation Engine for UniForge (UMP-01)."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Tuple

from unibus import EventPriority, MeshEnvelope, UniBus, is_uds_server_alive, publish_uds_sync

logger = logging.getLogger(__name__)


def make_idempotency_key(*parts: str) -> str:
    """Create a deterministic SHA-256 idempotency key for mesh events."""
    joined = "|".join(parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:24]


def file_sha256(path: Path) -> Optional[str]:
    """Compute SHA-256 hex digest of a file, or None if missing/unreadable."""
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class RevisionEntry:
    content_sha256: str
    signature_sha256: str
    changed_at_rev: int
    verified_at_rev: int


class MeshRevisionTracker:
    """Red-Green + Early Cutoff tracker (Rattle/Salsa pattern) for UMP-01 Mesh."""

    def __init__(self) -> None:
        self.revision: int = 0
        self._entries: Dict[str, RevisionEntry] = {}

    def record_check(
        self,
        rel_path: str,
        *,
        content_hash: str,
        signature_hash: str,
    ) -> str:
        """Return 'GREEN' (unchanged content), 'EARLY_CUTOFF' (same signature), or 'CHANGED'."""
        self.revision += 1
        prev = self._entries.get(rel_path)
        if prev is not None and prev.content_sha256 == content_hash:
            prev.verified_at_rev = self.revision
            return "GREEN"
        if prev is not None and prev.signature_sha256 == signature_hash:
            prev.content_sha256 = content_hash
            prev.verified_at_rev = self.revision
            return "EARLY_CUTOFF"
        self._entries[rel_path] = RevisionEntry(
            content_sha256=content_hash,
            signature_sha256=signature_hash,
            changed_at_rev=self.revision,
            verified_at_rev=self.revision,
        )
        return "CHANGED"

    def get(self, rel_path: str) -> Optional[RevisionEntry]:
        return self._entries.get(rel_path)


@dataclass
class MeshContext:
    """Shared execution context passed to reactive pillar adapters."""

    project_root: Path
    mission_id: str = "default-mission"
    proposed_tasks: List[Dict[str, Any]] = field(default_factory=list)
    negotiation_log: List[Dict[str, Any]] = field(default_factory=list)
    revision_tracker: MeshRevisionTracker = field(default_factory=MeshRevisionTracker)


class MeshPillarPort(Protocol):
    """Port implemented by each reactive pillar adapter in the composition root."""

    pillar_name: str
    subscribed_topics: Tuple[str, ...]

    def on_mesh_event(
        self,
        envelope: MeshEnvelope,
        bus: UniBus,
        ctx: MeshContext,
    ) -> List[MeshEnvelope]:
        ...


def _topic_matches(pattern: str, topic: str) -> bool:
    if pattern == "*" or pattern == topic:
        return True
    if pattern.endswith(".*"):
        return topic.startswith(pattern[:-1])
    if pattern.endswith("*"):
        return topic.startswith(pattern[:-1])
    return False


class MeshDispatcher:
    """Dual-path (UDS + SQLite WAL) reactive router connecting all UniForge pillars."""

    def __init__(self, bus: UniBus, ctx: MeshContext) -> None:
        self.bus = bus
        self.ctx = ctx
        self._adapters: List[MeshPillarPort] = []

    def register(self, adapter: MeshPillarPort) -> None:
        self._adapters = [a for a in self._adapters if a.pillar_name != adapter.pillar_name]
        self._adapters.append(adapter)

    def emit(
        self,
        envelope: MeshEnvelope,
        priority: EventPriority = EventPriority.NORMAL,
    ) -> Dict[str, Any]:
        """Persist envelope to UniBus (with loop-guard & dedup) and best-effort UDS notify."""
        res = self.bus.publish_mesh_envelope(envelope, priority=priority)
        if res.get("accepted") and is_uds_server_alive(self.bus.socket_path):
            try:
                publish_uds_sync(
                    {"topic": envelope.topic, "envelope": envelope.model_dump()},
                    self.bus.socket_path,
                )
            except Exception as exc:
                logger.warning("UDS best-effort notify failed (SQLite WAL intact): %s", exc)
        return res

    def _matching_adapters(self, envelope: MeshEnvelope) -> List[MeshPillarPort]:
        matched: List[MeshPillarPort] = []
        for adapter in self._adapters:
            if adapter.pillar_name == envelope.source_pillar:
                continue
            if envelope.target_pillar not in ("*", adapter.pillar_name):
                continue
            if any(_topic_matches(pat, envelope.topic) for pat in adapter.subscribed_topics):
                matched.append(adapter)
        return matched

    def pump_once(self, *, agent_name: str = "uniforge-mesh", max_events: int = 25) -> Dict[str, int]:
        """Claim and dispatch pending mesh.* events to matching pillar adapters."""
        processed = 0
        emitted = 0
        dropped_loops = 0
        failed = 0

        for _ in range(max_events):
            evt = self.bus.claim_next_event(agent_name=agent_name, topic="mesh.*")
            if evt is None:
                break
            processed += 1
            try:
                envelope = MeshEnvelope(**evt.get_payload())
                for adapter in self._matching_adapters(envelope):
                    followups = adapter.on_mesh_event(envelope, self.bus, self.ctx)
                    for child in followups:
                        out = self.emit(child)
                        if out.get("accepted"):
                            emitted += 1
                        elif out.get("reason") == "LOOP_GUARD_DROPPED":
                            dropped_loops += 1
                self.bus.resolve_event(evt.event_id)
            except Exception as exc:
                failed += 1
                logger.warning("Mesh event %s (%s) processing failed: %s", evt.event_id, evt.topic, exc)
                self.bus.nack_event(evt.event_id)

        return {
            "processed": processed,
            "emitted": emitted,
            "dropped_loops": dropped_loops,
            "failed": failed,
        }

    def run_until_quiescent(self, *, max_rounds: int = 8) -> Dict[str, int]:
        """Drain reactive chains until no pending mesh.* events remain or max_rounds hit."""
        totals = {"processed": 0, "emitted": 0, "dropped_loops": 0, "failed": 0, "rounds": 0}
        for _ in range(max_rounds):
            step = self.pump_once()
            totals["rounds"] += 1
            for k in ("processed", "emitted", "dropped_loops", "failed"):
                totals[k] += step[k]
            if step["processed"] == 0:
                break
        return totals
