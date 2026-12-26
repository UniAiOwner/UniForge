"""
UniBus Authenticated Lifecycle Event Publisher (`UVM-R6`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from univerify.decision.policy import DecisionStatus
from univerify.evidence.attestation import AttestationEnvelope
from univerify.evidence.manifest import EvidenceManifest


class UniBusLifecyclePublisher:
    """Publishes UniVerify lifecycle events to UniBus with integrity metadata."""

    def __init__(self, bus: Optional[Any] = None, *, ipc_secret: Optional[str] = None):
        self._bus = bus
        self._ipc_secret = ipc_secret

    def _get_bus(self) -> Any:
        if self._bus is not None:
            return self._bus
        from unibus.bus import UniBus

        self._bus = UniBus()
        return self._bus

    def publish_gate_started(self, *, verification_id: str, correlation_id: str, artifact_digest: str) -> Any:
        bus = self._get_bus()
        payload: Dict[str, Any] = {
            "verification_id": verification_id,
            "correlation_id": correlation_id,
            "artifact_digest": artifact_digest,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if self._ipc_secret:
            from unibus.uds import sign_ipc_payload

            payload = sign_ipc_payload(payload, self._ipc_secret)
        return bus.publish_event(topic="univerify.gate.started", payload=payload)

    def publish_gate_result(
        self,
        *,
        manifest: EvidenceManifest,
        attestation: AttestationEnvelope,
        decision: DecisionStatus,
    ) -> Any:
        bus = self._get_bus()
        topic_map = {
            "PASS": "univerify.gate.passed",
            "FAIL": "univerify.gate.failed",
            "INCOMPLETE": "univerify.gate.incomplete",
            "INVALID": "univerify.gate.failed",
        }
        payload: Dict[str, Any] = {
            "verification_id": manifest.verification_id,
            "correlation_id": manifest.correlation_id,
            "artifact_digest": manifest.artifact_identity.artifact_sha256,
            "policy_version": manifest.policy_version,
            "decision": decision,
            "manifest_digest": manifest.manifest_digest,
            "attestation_signed": attestation.signed,
            "attestation_key_id": attestation.key_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if self._ipc_secret:
            from unibus.uds import sign_ipc_payload

            payload = sign_ipc_payload(payload, self._ipc_secret)

        bus.publish_event(topic="univerify.gate.completed", payload=payload)
        return bus.publish_event(topic=topic_map[decision], payload=payload)
