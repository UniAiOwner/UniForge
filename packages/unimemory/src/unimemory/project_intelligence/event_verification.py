"""
UPIS Event Cryptographic Verification, Schema & Replay Guards.

Pure, composable verification stages consumed by EventSecurityProcessor.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from datetime import UTC, datetime
from typing import Any, Callable

from unimemory.models import EventProcessingResult, UpisEventEnvelope
from unimemory.project_intelligence.event_key_providers import (
    EventKeyProvider,
    KeyProviderError,
    KeyProviderUnavailableError,
)
from unimemory.project_intelligence.event_signing import (
    REGISTERED_EVENT_TYPES,
    build_signing_preimage,
    compute_payload_hash,
)
from unimemory.project_intelligence.registry import validate_project_id


def _reject_invalid_signature(
    envelope: UpisEventEnvelope,
    states: list[str],
    *,
    existing: Any,
    received_at: str,
    persist_log: Callable[..., None],
    signature_status: str | None,
    error_code: str,
    log_message: str,
    result_message: str,
) -> EventProcessingResult:
    if signature_status is not None and existing is None:
        persist_log(
            envelope,
            signature_status=signature_status,
            processing_status="INVALID_SIGNATURE",
            error_code=error_code,
            error_message=log_message,
            received_at=received_at,
        )
    return EventProcessingResult(
        event_id=envelope.event_id,
        event_type=envelope.event_type,
        project_id=envelope.project_id,
        status="INVALID_SIGNATURE",
        state_history=[*states, "INVALID_SIGNATURE"],
        error_code=error_code,
        error_message=result_message,
    )


def verify_envelope_signature(
    envelope: UpisEventEnvelope,
    *,
    now_dt: datetime,
    received_at: str,
    states: list[str],
    existing: Any,
    retry_count: int,
    key_provider: EventKeyProvider,
    max_retries: int,
    is_key_revoked_in_db: Callable[[str], bool],
    persist_log: Callable[..., None],
) -> EventProcessingResult | None:
    """Verify payload digest, key lifecycle state, and cryptographic signature."""
    expected_hash = compute_payload_hash(envelope.payload)
    if not hmac.compare_digest(expected_hash, envelope.payload_hash):
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status="TAMPERED_PAYLOAD",
            error_code="PAYLOAD_HASH_MISMATCH",
            log_message="payload_hash does not match canonical payload digest.",
            result_message="Payload digest mismatch.",
        )

    if not envelope.key_id or not envelope.signature or envelope.signature_algorithm == "none":
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status="MISSING_OR_UNKNOWN_KEY",
            error_code="UNKNOWN_OR_UNSIGNED",
            log_message=f"Missing or unsigned envelope (key_id='{envelope.key_id}').",
            result_message=f"Missing/unsigned signing key '{envelope.key_id}'.",
        )

    try:
        key_rec = key_provider.get_key(envelope.key_id)
    except (KeyProviderUnavailableError, KeyProviderError, OSError, RuntimeError) as exc:
        # Fail-closed on key provider outage: NEVER authenticate or accept unsigned events.
        next_retry = retry_count + 1
        retryable = next_retry < max_retries
        term_status = "RETRY_PENDING" if retryable else "PROCESSING_FAILED"
        persist_log(
            envelope,
            signature_status="PROVIDER_UNAVAILABLE",
            processing_status=term_status,
            retry_count=next_retry,
            error_code="KEY_PROVIDER_UNAVAILABLE",
            error_message=str(exc),
            received_at=received_at,
        )
        return EventProcessingResult(
            event_id=envelope.event_id,
            event_type=envelope.event_type,
            project_id=envelope.project_id,
            status=term_status,
            state_history=[*states, term_status],
            authenticated=False,
            validated=False,
            retry_count=next_retry,
            retryable=retryable,
            error_code="KEY_PROVIDER_UNAVAILABLE",
            error_message=str(exc)[:300],
        )

    if not key_rec:
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status="MISSING_OR_UNKNOWN_KEY",
            error_code="UNKNOWN_OR_UNSIGNED",
            log_message=f"Unknown key_id='{envelope.key_id}'.",
            result_message=f"Missing/unknown signing key '{envelope.key_id}'.",
        )

    if key_rec.revoked or key_rec.lifecycle_state == "REVOKED" or is_key_revoked_in_db(key_rec.key_id):
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status="REVOKED",
            error_code="KEY_REVOKED",
            log_message=f"Signing key '{key_rec.key_id}' is revoked.",
            result_message=f"Key '{key_rec.key_id}' is revoked.",
        )

    if key_rec.lifecycle_state == "CREATED":
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status="NOT_ACTIVE",
            error_code="KEY_NOT_ACTIVE",
            log_message=f"Signing key '{key_rec.key_id}' is in CREATED state.",
            result_message=f"Key '{key_rec.key_id}' is not active (CREATED).",
        )

    if key_rec.lifecycle_state == "ROTATED":
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status="ROTATED",
            error_code="KEY_ROTATED",
            log_message=f"Signing key '{key_rec.key_id}' has been retired (ROTATED).",
            result_message=f"Key '{key_rec.key_id}' is retired (ROTATED).",
        )

    if key_rec.lifecycle_state not in ("ACTIVE", "ROTATION_PENDING"):
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status=None,
            error_code="KEY_INVALID_STATE",
            log_message="",
            result_message=f"Unsupported key lifecycle state '{key_rec.lifecycle_state}'.",
        )

    if key_rec.not_before:
        try:
            nb_dt = datetime.fromisoformat(key_rec.not_before)
            if nb_dt.tzinfo is None:
                nb_dt = nb_dt.replace(tzinfo=UTC)
            if now_dt < nb_dt:
                return _reject_invalid_signature(
                    envelope,
                    states,
                    existing=existing,
                    received_at=received_at,
                    persist_log=persist_log,
                    signature_status=None,
                    error_code="KEY_NOT_YET_VALID",
                    log_message="",
                    result_message="Signing key not_before timestamp is in the future.",
                )
        except ValueError:
            return _reject_invalid_signature(
                envelope,
                states,
                existing=existing,
                received_at=received_at,
                persist_log=persist_log,
                signature_status=None,
                error_code="INVALID_KEY_NOT_BEFORE",
                log_message="",
                result_message="Malformed key not_before timestamp.",
            )

    if key_rec.source_module != envelope.source_module:
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status="MODULE_MISMATCH",
            error_code="SOURCE_MODULE_MISMATCH",
            log_message=f"Key belongs to '{key_rec.source_module}', event says '{envelope.source_module}'.",
            result_message="Key source_module mismatch.",
        )

    if key_rec.expires_at:
        try:
            exp_dt = datetime.fromisoformat(key_rec.expires_at)
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=UTC)
            if now_dt > exp_dt:
                return _reject_invalid_signature(
                    envelope,
                    states,
                    existing=existing,
                    received_at=received_at,
                    persist_log=persist_log,
                    signature_status="EXPIRED_KEY",
                    error_code="KEY_EXPIRED",
                    log_message="Signing key expired.",
                    result_message="Signing key expired.",
                )
        except ValueError:
            return _reject_invalid_signature(
                envelope,
                states,
                existing=existing,
                received_at=received_at,
                persist_log=persist_log,
                signature_status=None,
                error_code="INVALID_KEY_EXPIRY",
                log_message="",
                result_message="Malformed key expiry.",
            )

    if envelope.signature_algorithm != key_rec.algorithm:
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status=None,
            error_code="ALGORITHM_MISMATCH",
            log_message="",
            result_message="Algorithm mismatch with registered key.",
        )

    preimage = build_signing_preimage(envelope)
    sig_ok = False
    if key_rec.algorithm == "HMAC-SHA256":
        expected_sig = hmac.new(key_rec.verify_material, preimage, hashlib.sha256).hexdigest()
        sig_ok = hmac.compare_digest(expected_sig, envelope.signature)
    elif key_rec.algorithm == "Ed25519":
        try:
            from cryptography.exceptions import InvalidSignature
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

            pub = serialization.load_pem_public_key(key_rec.verify_material)
            if isinstance(pub, Ed25519PublicKey):
                pub.verify(base64.b64decode(envelope.signature.encode("ascii")), preimage)
                sig_ok = True
        except (InvalidSignature, ValueError, TypeError):
            sig_ok = False

    if not sig_ok:
        return _reject_invalid_signature(
            envelope,
            states,
            existing=existing,
            received_at=received_at,
            persist_log=persist_log,
            signature_status="INVALID",
            error_code="BAD_SIGNATURE",
            log_message="Cryptographic signature verification failed.",
            result_message="Invalid event signature.",
        )

    states.append("AUTHENTICATED")
    return None


def verify_replay_and_schema(
    envelope: UpisEventEnvelope,
    *,
    now_dt: datetime,
    received_at: str,
    states: list[str],
    max_event_age_seconds: int,
    authorized_projects: set[str] | None,
    get_last_sequence: Callable[[str], int],
    persist_log: Callable[..., None],
) -> EventProcessingResult | None:
    """Verify replay timestamp window, registered event schema, project bounds, and sequence."""
    try:
        occ_dt = datetime.fromisoformat(envelope.occurred_at)
        if occ_dt.tzinfo is None:
            occ_dt = occ_dt.replace(tzinfo=UTC)
    except ValueError:
        persist_log(
            envelope,
            signature_status="VALID",
            processing_status="REJECTED",
            error_code="INVALID_TIMESTAMP",
            error_message="Malformed occurred_at ISO timestamp.",
            received_at=received_at,
        )
        return EventProcessingResult(
            event_id=envelope.event_id,
            event_type=envelope.event_type,
            project_id=envelope.project_id,
            status="REJECTED",
            state_history=[*states, "REJECTED"],
            authenticated=True,
            error_code="INVALID_TIMESTAMP",
            error_message="Malformed occurred_at ISO timestamp.",
        )

    age_sec = (now_dt - occ_dt).total_seconds()
    if age_sec > max_event_age_seconds or age_sec < -60:
        persist_log(
            envelope,
            signature_status="VALID",
            processing_status="REJECTED",
            error_code="EXPIRED_OR_FUTURE_EVENT",
            error_message=f"Event timestamp outside allowed replay window ({round(age_sec, 1)}s).",
            received_at=received_at,
        )
        return EventProcessingResult(
            event_id=envelope.event_id,
            event_type=envelope.event_type,
            project_id=envelope.project_id,
            status="REJECTED",
            state_history=[*states, "REJECTED"],
            authenticated=True,
            error_code="EXPIRED_OR_FUTURE_EVENT",
            error_message="Event timestamp outside replay window.",
        )

    spec = REGISTERED_EVENT_TYPES.get(envelope.event_type)
    if spec is None or spec["module"] != envelope.source_module:
        persist_log(
            envelope,
            signature_status="VALID",
            processing_status="INVALID_SCHEMA",
            error_code="UNKNOWN_EVENT_TYPE",
            error_message=f"Unregistered event_type='{envelope.event_type}' for '{envelope.source_module}'.",
            received_at=received_at,
        )
        return EventProcessingResult(
            event_id=envelope.event_id,
            event_type=envelope.event_type,
            project_id=envelope.project_id,
            status="INVALID_SCHEMA",
            state_history=[*states, "INVALID_SCHEMA"],
            authenticated=True,
            error_code="UNKNOWN_EVENT_TYPE",
            error_message=f"Unsupported event_type '{envelope.event_type}'.",
        )
    missing_fields = [k for k in spec["required"] if k not in envelope.payload]
    if missing_fields:
        persist_log(
            envelope,
            signature_status="VALID",
            processing_status="INVALID_SCHEMA",
            error_code="MISSING_PAYLOAD_FIELDS",
            error_message=f"Missing required payload fields: {missing_fields}",
            received_at=received_at,
        )
        return EventProcessingResult(
            event_id=envelope.event_id,
            event_type=envelope.event_type,
            project_id=envelope.project_id,
            status="INVALID_SCHEMA",
            state_history=[*states, "INVALID_SCHEMA"],
            authenticated=True,
            error_code="MISSING_PAYLOAD_FIELDS",
            error_message=f"Missing required fields: {missing_fields}",
        )

    states.append("VALIDATED")

    try:
        validate_project_id(envelope.project_id)
    except ValueError as exc:
        persist_log(
            envelope,
            signature_status="VALID",
            processing_status="UNAUTHORIZED_PROJECT",
            error_code="INVALID_PROJECT_ID",
            error_message=str(exc),
            received_at=received_at,
        )
        return EventProcessingResult(
            event_id=envelope.event_id,
            event_type=envelope.event_type,
            project_id=envelope.project_id,
            status="UNAUTHORIZED_PROJECT",
            state_history=[*states, "UNAUTHORIZED_PROJECT"],
            authenticated=True,
            validated=True,
            error_code="INVALID_PROJECT_ID",
            error_message=str(exc),
        )

    if authorized_projects is not None and envelope.project_id not in authorized_projects:
        persist_log(
            envelope,
            signature_status="VALID",
            processing_status="UNAUTHORIZED_PROJECT",
            error_code="UNREGISTERED_PROJECT",
            error_message=f"Project '{envelope.project_id}' is not authorized.",
            received_at=received_at,
        )
        return EventProcessingResult(
            event_id=envelope.event_id,
            event_type=envelope.event_type,
            project_id=envelope.project_id,
            status="UNAUTHORIZED_PROJECT",
            state_history=[*states, "UNAUTHORIZED_PROJECT"],
            authenticated=True,
            validated=True,
            error_code="UNREGISTERED_PROJECT",
            error_message=f"Project '{envelope.project_id}' is not authorized.",
        )

    src_seq_key = f"{envelope.source_module}:{envelope.source_instance}:{envelope.project_id}"
    if envelope.sequence_number is not None:
        last_seq = get_last_sequence(src_seq_key)
        if envelope.sequence_number <= last_seq:
            persist_log(
                envelope,
                signature_status="VALID",
                processing_status="REJECTED",
                error_code="SEQUENCE_REPLAY",
                error_message=f"Non-monotonic sequence_number={envelope.sequence_number} <= last={last_seq}.",
                received_at=received_at,
            )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="REJECTED",
                state_history=[*states, "REJECTED"],
                authenticated=True,
                validated=True,
                error_code="SEQUENCE_REPLAY",
                error_message="Replayed/out-of-order sequence number.",
            )

    states.append("ACCEPTED")
    return None
