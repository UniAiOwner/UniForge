"""ODE-017: UniBus Coordination & UniWatch Lifecycle Monitoring Integration.

Authority Boundaries:
    - UniBus coordinates tasks/events/leases; it NEVER authorizes or verifies.
    - UniWatch observes lifecycle transitions & anomalies; it NEVER authorizes or verifies.
    - UniGov remains the sole authorization authority.
    - UniVerify remains the sole verification authority.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from pydantic import BaseModel, Field


class LifecycleObservation(BaseModel):
    correlation_id: str
    task_id: str
    execution_id: str
    stage: str
    severity: str  # INFO | WARNING | FAILURE | TIMEOUT | COMPLETED
    message: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: Dict[str, Any] = Field(default_factory=dict)
    authoritative: bool = False


class UniBusCoordinator:
    """Connects UniBus (WAL events + work leases) to the governed invocation lifecycle."""

    def __init__(self, project_root: Path, *, db_path: Optional[Path] = None) -> None:
        self.project_root = Path(project_root).resolve()
        self.db_path = db_path or (self.project_root / ".unigov" / "unibus.db")
        self.socket_path = self.project_root / ".unigov" / "unibus.sock"
        self._processed_event_keys: Set[str] = set()

    def _bus(self):
        from unibus.bus import UniBus

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        return UniBus(db_path=self.db_path, socket_path=self.socket_path)

    def acquire_task_lease(self, *, task_id: str, owner_agent: str, ttl_seconds: int = 120) -> Tuple[bool, str]:
        try:
            bus = self._bus()
            acquired, _rec, msg = bus.acquire_lease(
                resource_id=f"task:{task_id}",
                owner_agent=owner_agent,
                ttl_seconds=ttl_seconds,
            )
            return bool(acquired), str(msg)
        except Exception as exc:
            return False, f"UNIBUS_LEASE_ERROR: {exc}"

    def release_task_lease(self, *, task_id: str, owner_agent: str) -> bool:
        try:
            bus = self._bus()
            return bool(bus.release_lease(resource_id=f"task:{task_id}", owner_agent=owner_agent))
        except Exception:
            return False

    def publish_lifecycle_event(
        self,
        *,
        topic: str,
        correlation_id: str,
        task_id: str,
        invocation_id: str,
        payload: Optional[Dict[str, Any]] = None,
        dedup_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Publish a correlated lifecycle event idempotently (never grants auth/verification)."""
        key = dedup_key or f"{correlation_id}:{topic}:{invocation_id}"
        if key in self._processed_event_keys:
            return {"published": False, "duplicate": True, "topic": topic, "dedup_key": key}
        self._processed_event_keys.add(key)

        event_id = f"evt_{hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]}"
        full_payload = {
            "correlation_id": correlation_id,
            "task_id": task_id,
            "invocation_id": invocation_id,
            "authoritative": False,
            **(payload or {}),
        }
        try:
            bus = self._bus()
            rec = bus.publish_event(topic=topic, payload=full_payload, event_id=event_id)
            return {"published": True, "duplicate": False, "event_id": rec.event_id, "topic": topic}
        except Exception as exc:
            return {"published": False, "duplicate": False, "topic": topic, "error": str(exc)}

    def consume_and_ack(self, *, topic: str, agent_name: str, simulate_failure: bool = False) -> Dict[str, Any]:
        """Claim and resolve (or nack on consumer failure) the next pending UniBus event."""
        try:
            bus = self._bus()
            rec = bus.claim_next_event(agent_name=agent_name, topic=topic)
            if rec is None:
                return {"claimed": False, "resolved": False}
            if simulate_failure:
                bus.nack_event(rec.event_id, agent_name=agent_name)
                return {"claimed": True, "resolved": False, "nacked": True, "event_id": rec.event_id}
            ok = bus.resolve_event(rec.event_id)
            return {"claimed": True, "resolved": ok, "event_id": rec.event_id}
        except Exception as exc:
            return {"claimed": False, "resolved": False, "error": str(exc)}


class UniWatchLifecycleMonitor:
    """Observes execution lifecycle transitions, deduplicates alerts, and detects stalls."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root).resolve()
        self._observations: List[LifecycleObservation] = []
        self._seen_alert_keys: Set[Tuple[str, str, str]] = set()

    def observe(
        self,
        *,
        correlation_id: str,
        task_id: str,
        execution_id: str,
        stage: str,
        severity: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[LifecycleObservation]:
        alert_key = (correlation_id, stage, severity)
        if alert_key in self._seen_alert_keys:
            return None
        self._seen_alert_keys.add(alert_key)
        obs = LifecycleObservation(
            correlation_id=correlation_id,
            task_id=task_id,
            execution_id=execution_id,
            stage=stage,
            severity=severity,
            message=message,
            metadata=dict(metadata or {}),
            authoritative=False,
        )
        self._observations.append(obs)
        return obs

    def inspect_workspace_file(self, relative_path: str) -> Dict[str, Any]:
        """Run read-only UniWatch AST/Law-000 check on a confined workspace file."""
        try:
            from unigov._pillar_ports import resolve_pillar_symbol
            UniWatchEngine = resolve_pillar_symbol("uniwatch.engine", "UniWatchEngine")

            target = (self.project_root / relative_path).resolve()
            target.relative_to(self.project_root)
            if not target.is_file():
                return {"checked": False, "reason": "FILE_NOT_FOUND"}
            res = UniWatchEngine.check_file(target)
            return {
                "checked": True,
                "passed": bool(res.is_passed),
                "errors": list(res.errors),
                "warnings": list(res.warnings),
            }
        except Exception as exc:
            return {"checked": False, "reason": str(exc)}

    def detect_anomalies(self, *, correlation_id: str) -> List[str]:
        """Detect stalled or missing lifecycle transitions for a correlated run."""
        stages = [o.stage for o in self._observations if o.correlation_id == correlation_id]
        anomalies: List[str] = []
        if not stages:
            anomalies.append("MISSING_LIFECYCLE_OBSERVATIONS")
            return anomalies
        if "EXECUTION_STARTED" in stages and not any(
            s in stages for s in ("COMPLETED", "FAILED", "TIMED_OUT", "CANCELLED")
        ):
            anomalies.append("STALLED_EXECUTION_WITHOUT_TERMINAL_STATE")
        if "COMPLETED" in stages and "VERIFIED" not in stages:
            anomalies.append("COMPLETED_WITHOUT_VERIFICATION_OBSERVATION")
        return anomalies

    def export_observations(self, *, correlation_id: str) -> List[Dict[str, Any]]:
        return [o.model_dump() for o in self._observations if o.correlation_id == correlation_id]
