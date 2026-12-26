"""
UPIS Event Signing, Canonical Hashing & Registered Event Type Registry.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from unimemory.models import UpisEventEnvelope
from unimemory.project_intelligence.event_key_providers import SigningKeyRecord

# Registry of authoritative module event types and required payload keys
REGISTERED_EVENT_TYPES: dict[str, dict[str, Any]] = {
    # UniWatch
    "watch.source_discovered": {"module": "uniwatch", "required": ("file_path",)},
    "watch.source_changed": {"module": "uniwatch", "required": ("file_path",)},
    "watch.source_deleted": {"module": "uniwatch", "required": ("file_path",)},
    "watch.hash_changed": {"module": "uniwatch", "required": ("file_path", "content_hash")},
    "watch.syntax_violation": {"module": "uniwatch", "required": ("file_path", "errors")},
    "watch.monitoring_error": {"module": "uniwatch", "required": ("error",)},
    # UniVerify
    "verify.started": {"module": "univerify", "required": ("verification_id",)},
    "verify.completed": {"module": "univerify", "required": ("verification_id", "decision_status")},
    "verify.passed": {"module": "univerify", "required": ("verification_id", "decision_status")},
    "verify.failed": {"module": "univerify", "required": ("verification_id", "decision_status")},
    "verify.evidence_invalidated": {"module": "univerify", "required": ("verification_id", "reason")},
    "verify.unavailable": {"module": "univerify", "required": ("reason",)},
    # UniExec
    "exec.started": {"module": "uniexec", "required": ("task_id", "actor_id")},
    "exec.completed": {"module": "uniexec", "required": ("task_id", "status")},
    "exec.failed": {"module": "uniexec", "required": ("task_id", "status")},
    "exec.blocked": {"module": "uniexec", "required": ("task_id", "status")},
    "exec.cancelled": {"module": "uniexec", "required": ("task_id", "status")},
    "exec.evidence_produced": {"module": "uniexec", "required": ("task_id", "status")},
    # UniBus
    "bus.event_published": {"module": "unibus", "required": ("topic", "bus_event_id")},
    "bus.event_delivered": {"module": "unibus", "required": ("topic", "bus_event_id")},
    "bus.event_rejected": {"module": "unibus", "required": ("bus_event_id", "reason")},
    "bus.retry_exhausted": {"module": "unibus", "required": ("bus_event_id", "retry_count")},
    "bus.processing_failed": {"module": "unibus", "required": ("bus_event_id", "error")},
    # UPIS Governance
    "upis.proposal_staged": {"module": "upis", "required": ("proposal_id",)},
    "upis.proposal_integrated": {"module": "upis", "required": ("proposal_id",)},
    "upis.global_pattern_aggregated": {"module": "upis", "required": ("pattern_key",)},
}


def compute_payload_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_signing_preimage(envelope: UpisEventEnvelope) -> bytes:
    canonical = "|".join([
        envelope.event_id,
        envelope.event_type,
        envelope.schema_version,
        envelope.source_module,
        envelope.source_instance,
        envelope.project_id,
        envelope.aggregate_id,
        envelope.occurred_at,
        envelope.idempotency_key,
        envelope.payload_hash,
        envelope.key_id,
    ])
    return canonical.encode("utf-8")


def sign_event_envelope(
    *,
    event_type: str,
    source_module: str,
    source_instance: str,
    project_id: str,
    payload: dict[str, Any],
    key_record: SigningKeyRecord,
    aggregate_id: str = "",
    correlation_id: str = "",
    causation_id: str = "",
    sequence_number: int | None = None,
    idempotency_key: str | None = None,
    event_id: str | None = None,
    occurred_at: str | None = None,
    provenance: dict[str, Any] | None = None,
    schema_version: str = "1.0",
) -> UpisEventEnvelope:
    """Create and sign a canonical UPIS event envelope."""
    if key_record.revoked or key_record.lifecycle_state != "ACTIVE":
        raise ValueError(
            f"Key '{key_record.key_id}' is not ACTIVE for signing (state={key_record.lifecycle_state}, revoked={key_record.revoked})."
        )
    if key_record.signing_material is None:
        raise ValueError(f"Key '{key_record.key_id}' has no private signing material.")
    now_iso = datetime.now(UTC).isoformat()
    eid = event_id or f"evt_{uuid.uuid4().hex[:14]}"
    ikey = idempotency_key or eid
    p_hash = compute_payload_hash(payload)

    env = UpisEventEnvelope(
        event_id=eid,
        event_type=event_type,
        schema_version=schema_version,
        source_module=source_module,
        source_instance=source_instance,
        project_id=project_id,
        aggregate_id=aggregate_id,
        occurred_at=occurred_at or now_iso,
        emitted_at=now_iso,
        sequence_number=sequence_number,
        correlation_id=correlation_id or eid,
        causation_id=causation_id,
        idempotency_key=ikey,
        payload=payload,
        payload_hash=p_hash,
        key_id=key_record.key_id,
        signature_algorithm=key_record.algorithm,
        signature="",
        provenance=provenance or {},
    )
    preimage = build_signing_preimage(env)

    if key_record.algorithm == "HMAC-SHA256":
        sig = hmac.new(key_record.signing_material, preimage, hashlib.sha256).hexdigest()
    elif key_record.algorithm == "Ed25519":
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        priv = serialization.load_pem_private_key(key_record.signing_material, password=None)
        if not isinstance(priv, Ed25519PrivateKey):
            raise ValueError("Invalid Ed25519 private key.")
        sig = base64.b64encode(priv.sign(preimage)).decode("ascii")
    else:
        raise ValueError(f"Unsupported signing algorithm: {key_record.algorithm}")

    return env.model_copy(update={"signature": sig})
