"""
UPIS Phase 6.1: Cryptographic Event Authenticity, Key Provider Abstraction,
Replay Protection, Bounded Retries & Explicit Lifecycle State Machine.

Security guarantees:
- Zero hardcoded private keys or shared secrets in source code.
- Supports asymmetric Ed25519 (`cryptography`) and symmetric `HMAC-SHA256` with
  constant-time digest comparison (`hmac.compare_digest`).
- Enforces key active window `[not_before, expires_at]`, key rotation by `key_id`,
  source-module ownership checks, and durable key revocation.
- Enforces replay protection via `payload_hash`, timestamp window, `idempotency_key` /
  `event_id` deduplication, and optional monotonic `sequence_number` tracking.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sqlite3
import stat
import sys
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Protocol

from unimemory.db import db_transaction
from unimemory.models import EventProcessingResult, UpisEventEnvelope
from unimemory.project_intelligence.registry import validate_project_id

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


KEY_LIFECYCLE_STATES = frozenset({"CREATED", "ACTIVE", "ROTATION_PENDING", "ROTATED", "REVOKED"})
ALLOWED_KEY_TRANSITIONS: dict[str, frozenset[str]] = {
    "CREATED": frozenset({"ACTIVE", "REVOKED"}),
    "ACTIVE": frozenset({"ROTATION_PENDING", "REVOKED"}),
    "ROTATION_PENDING": frozenset({"ROTATED", "REVOKED"}),
    "ROTATED": frozenset({"REVOKED"}),
    "REVOKED": frozenset(),
}


class KeyProviderError(RuntimeError):
    """Base error raised when an EventKeyProvider fails or is misconfigured."""


class KeyProviderUnavailableError(KeyProviderError):
    """Raised when an external KMS / OS keyring provider is unprovisioned or unreachable."""


@dataclass(frozen=True, slots=True)
class KeyMetadata:
    """Non-secret key metadata exposed for operational health and auditing."""

    key_id: str
    source_module: str
    algorithm: str
    lifecycle_state: str
    not_before: str = ""
    expires_at: str = ""
    revoked: bool = False
    created_at: str = ""
    rotated_to_key_id: str = ""


@dataclass(frozen=True, slots=True)
class KeyProviderHealth:
    """Non-secret key provider readiness & key state summary."""

    provider_type: str
    status: str  # HEALTHY | DEGRADED | UNPROVISIONED | UNAVAILABLE
    available: bool
    key_count: int = 0
    active_keys: int = 0
    rotation_pending_keys: int = 0
    rotated_keys: int = 0
    revoked_keys: int = 0
    expired_keys: int = 0
    details: str = ""


@dataclass(frozen=True, slots=True)
class SigningKeyRecord:
    key_id: str
    source_module: str
    algorithm: str  # "HMAC-SHA256" | "Ed25519"
    verify_material: bytes  # HMAC secret bytes OR Ed25519 public PEM bytes
    signing_material: bytes | None = None  # Private material (optional for verifier-only nodes)
    not_before: str = ""
    expires_at: str = ""
    revoked: bool = False
    lifecycle_state: str = "ACTIVE"  # CREATED | ACTIVE | ROTATION_PENDING | ROTATED | REVOKED
    created_at: str = ""
    rotated_to_key_id: str = ""

    def to_metadata(self) -> KeyMetadata:
        return KeyMetadata(
            key_id=self.key_id,
            source_module=self.source_module,
            algorithm=self.algorithm,
            lifecycle_state="REVOKED" if self.revoked else self.lifecycle_state,
            not_before=self.not_before,
            expires_at=self.expires_at,
            revoked=self.revoked,
            created_at=self.created_at,
            rotated_to_key_id=self.rotated_to_key_id,
        )


def _summarize_key_records(records: list[SigningKeyRecord], *, provider_type: str, details: str = "") -> KeyProviderHealth:
    now_dt = datetime.now(UTC)
    active = rot_pend = rotated = revoked = expired = 0
    for rec in records:
        eff_state = "REVOKED" if rec.revoked else rec.lifecycle_state
        if eff_state == "REVOKED":
            revoked += 1
        elif eff_state == "ACTIVE":
            active += 1
        elif eff_state == "ROTATION_PENDING":
            rot_pend += 1
        elif eff_state == "ROTATED":
            rotated += 1
        if rec.expires_at:
            try:
                exp = datetime.fromisoformat(rec.expires_at)
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=UTC)
                if now_dt > exp:
                    expired += 1
            except ValueError:
                expired += 1
    status = "HEALTHY" if active > 0 or not records else "DEGRADED"
    return KeyProviderHealth(
        provider_type=provider_type,
        status=status,
        available=True,
        key_count=len(records),
        active_keys=active,
        rotation_pending_keys=rot_pend,
        rotated_keys=rotated,
        revoked_keys=revoked,
        expired_keys=expired,
        details=details or f"{active} active, {rot_pend} rotation_pending, {revoked} revoked",
    )


class EventKeyProvider(Protocol):
    def get_key(self, key_id: str) -> SigningKeyRecord | None: ...


def inspect_provider_health(provider: EventKeyProvider) -> KeyProviderHealth:
    """Inspect non-secret provider readiness without requiring optional extensions."""
    fn = getattr(provider, "provider_health", None)
    if callable(fn):
        res = fn()
        if isinstance(res, KeyProviderHealth):
            return res
    return KeyProviderHealth(
        provider_type=type(provider).__name__,
        status="HEALTHY",
        available=True,
        details="Basic EventKeyProvider (no extended health hook)",
    )


def inspect_provider_keys(provider: EventKeyProvider) -> list[KeyMetadata]:
    """Return non-secret key metadata if supported by the provider."""
    fn = getattr(provider, "list_key_metadata", None)
    if callable(fn):
        return list(fn())
    return []


@dataclass
class InMemoryKeyProvider:
    """Dev/test isolated key provider (zero hardcoded keys in module code)."""

    keys: dict[str, SigningKeyRecord] = field(default_factory=dict)

    def register_hmac_key(
        self,
        *,
        key_id: str,
        source_module: str,
        secret: bytes,
        ttl_seconds: int = 86400,
        not_before: str | None = None,
        lifecycle_state: str = "ACTIVE",
    ) -> SigningKeyRecord:
        if len(secret) < 16:
            raise ValueError("HMAC key material must be at least 16 bytes.")
        if lifecycle_state not in KEY_LIFECYCLE_STATES:
            raise ValueError(f"Unsupported key lifecycle_state: {lifecycle_state}")
        now = datetime.now(UTC)
        rec = SigningKeyRecord(
            key_id=key_id,
            source_module=source_module,
            algorithm="HMAC-SHA256",
            verify_material=secret,
            signing_material=None if lifecycle_state in ("ROTATED", "REVOKED") else secret,
            not_before=not_before or (now - timedelta(seconds=5)).isoformat(),
            expires_at=(now + timedelta(seconds=ttl_seconds)).isoformat(),
            revoked=(lifecycle_state == "REVOKED"),
            lifecycle_state=lifecycle_state,
            created_at=now.isoformat(),
        )
        self.keys[key_id] = rec
        return rec

    def register_ed25519_keypair(
        self,
        *,
        key_id: str,
        source_module: str,
        private_pem: bytes | None = None,
        public_pem: bytes | None = None,
        ttl_seconds: int = 86400,
        lifecycle_state: str = "ACTIVE",
    ) -> SigningKeyRecord:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        if lifecycle_state not in KEY_LIFECYCLE_STATES:
            raise ValueError(f"Unsupported key lifecycle_state: {lifecycle_state}")
        priv_bytes = private_pem
        pub_bytes = public_pem
        if priv_bytes is None and pub_bytes is None:
            priv = Ed25519PrivateKey.generate()
            priv_bytes = priv.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
            pub_bytes = priv.public_key().public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        elif pub_bytes is None and priv_bytes is not None:
            priv = serialization.load_pem_private_key(priv_bytes, password=None)
            pub_bytes = priv.public_key().public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        assert pub_bytes is not None
        now = datetime.now(UTC)
        rec = SigningKeyRecord(
            key_id=key_id,
            source_module=source_module,
            algorithm="Ed25519",
            verify_material=pub_bytes,
            signing_material=None if lifecycle_state in ("ROTATED", "REVOKED") else priv_bytes,
            not_before=(now - timedelta(seconds=5)).isoformat(),
            expires_at=(now + timedelta(seconds=ttl_seconds)).isoformat(),
            revoked=(lifecycle_state == "REVOKED"),
            lifecycle_state=lifecycle_state,
            created_at=now.isoformat(),
        )
        self.keys[key_id] = rec
        return rec

    def transition_key_state(self, key_id: str, to_state: str, *, rotated_to_key_id: str = "") -> KeyMetadata:
        if key_id not in self.keys:
            raise KeyError(f"Unknown key_id: {key_id}")
        if to_state not in KEY_LIFECYCLE_STATES:
            raise ValueError(f"Unsupported key lifecycle_state: {to_state}")
        k = self.keys[key_id]
        cur_state = "REVOKED" if k.revoked else k.lifecycle_state
        if to_state != cur_state and to_state not in ALLOWED_KEY_TRANSITIONS[cur_state]:
            raise ValueError(f"Illegal key state transition: {cur_state} -> {to_state}")
        strip_priv = to_state in ("ROTATION_PENDING", "ROTATED", "REVOKED")
        updated = SigningKeyRecord(
            key_id=k.key_id,
            source_module=k.source_module,
            algorithm=k.algorithm,
            verify_material=k.verify_material,
            signing_material=None if strip_priv else k.signing_material,
            not_before=k.not_before,
            expires_at=k.expires_at,
            revoked=(to_state == "REVOKED" or k.revoked),
            lifecycle_state=to_state,
            created_at=k.created_at,
            rotated_to_key_id=rotated_to_key_id or k.rotated_to_key_id,
        )
        self.keys[key_id] = updated
        return updated.to_metadata()

    def begin_rotation(self, old_key_id: str, new_key_id: str) -> tuple[KeyMetadata, KeyMetadata]:
        if new_key_id not in self.keys:
            raise KeyError(f"Replacement key_id '{new_key_id}' not registered.")
        new_meta = self.keys[new_key_id].to_metadata()
        if new_meta.lifecycle_state == "CREATED":
            new_meta = self.transition_key_state(new_key_id, "ACTIVE")
        elif new_meta.lifecycle_state != "ACTIVE":
            raise ValueError(f"Replacement key '{new_key_id}' must be CREATED or ACTIVE (got {new_meta.lifecycle_state}).")
        old_meta = self.transition_key_state(old_key_id, "ROTATION_PENDING", rotated_to_key_id=new_key_id)
        return old_meta, new_meta

    def complete_rotation(self, old_key_id: str) -> KeyMetadata:
        return self.transition_key_state(old_key_id, "ROTATED")

    def revoke_in_memory(self, key_id: str) -> None:
        if key_id in self.keys:
            self.transition_key_state(key_id, "REVOKED")

    def list_key_metadata(self) -> list[KeyMetadata]:
        return [self.keys[kid].to_metadata() for kid in sorted(self.keys)]

    def provider_health(self) -> KeyProviderHealth:
        return _summarize_key_records(list(self.keys.values()), provider_type="InMemoryKeyProvider")

    def get_key(self, key_id: str) -> SigningKeyRecord | None:
        return self.keys.get(key_id)


class LocalFileKeyProvider:
    """Loads provisioned signing/verification keys from strict `0o600` non-symlink files."""

    def __init__(self, keys_dir: Path) -> None:
        self.keys_dir = Path(keys_dir)
        self._cache: dict[str, SigningKeyRecord] = {}

    @staticmethod
    def _read_strict_file(path: Path, *, allow_world_read: bool = False) -> bytes:
        if path.is_symlink():
            raise ValueError(f"Key file must not be a symlink: {path}")
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode):
                raise ValueError(f"Key path must be a regular file: {path}")
            if not allow_world_read and sys.platform != "win32" and (st.st_mode & 0o077) != 0:
                raise ValueError(f"Key permissions must be <= 0600 (no group/other access): {path}")
            with os.fdopen(fd, "rb", closefd=False) as h:
                return h.read()
        finally:
            os.close(fd)

    def load_hmac_key_file(
        self,
        *,
        key_id: str,
        source_module: str,
        filename: str,
        lifecycle_state: str = "ACTIVE",
        ttl_seconds: int = 30 * 86400,
    ) -> SigningKeyRecord:
        if lifecycle_state not in KEY_LIFECYCLE_STATES:
            raise ValueError(f"Unsupported key lifecycle_state: {lifecycle_state}")
        raw = self._read_strict_file(self.keys_dir / filename)
        if len(raw) < 16:
            raise ValueError("HMAC key file must contain at least 16 bytes.")
        now = datetime.now(UTC)
        rec = SigningKeyRecord(
            key_id=key_id,
            source_module=source_module,
            algorithm="HMAC-SHA256",
            verify_material=raw,
            signing_material=None if lifecycle_state in ("ROTATED", "REVOKED") else raw,
            not_before=(now - timedelta(seconds=5)).isoformat(),
            expires_at=(now + timedelta(seconds=ttl_seconds)).isoformat(),
            revoked=(lifecycle_state == "REVOKED"),
            lifecycle_state=lifecycle_state,
            created_at=now.isoformat(),
        )
        self._cache[key_id] = rec
        return rec

    def load_ed25519_key_files(
        self,
        *,
        key_id: str,
        source_module: str,
        public_filename: str,
        private_filename: str | None = None,
        lifecycle_state: str = "ACTIVE",
        ttl_seconds: int = 30 * 86400,
    ) -> SigningKeyRecord:
        if lifecycle_state not in KEY_LIFECYCLE_STATES:
            raise ValueError(f"Unsupported key lifecycle_state: {lifecycle_state}")
        pub_raw = self._read_strict_file(self.keys_dir / public_filename, allow_world_read=True)
        priv_raw = (
            self._read_strict_file(self.keys_dir / private_filename, allow_world_read=False)
            if private_filename is not None
            else None
        )
        now = datetime.now(UTC)
        rec = SigningKeyRecord(
            key_id=key_id,
            source_module=source_module,
            algorithm="Ed25519",
            verify_material=pub_raw,
            signing_material=None if lifecycle_state in ("ROTATED", "REVOKED") else priv_raw,
            not_before=(now - timedelta(seconds=5)).isoformat(),
            expires_at=(now + timedelta(seconds=ttl_seconds)).isoformat(),
            revoked=(lifecycle_state == "REVOKED"),
            lifecycle_state=lifecycle_state,
            created_at=now.isoformat(),
        )
        self._cache[key_id] = rec
        return rec

    def transition_key_state(self, key_id: str, to_state: str, *, rotated_to_key_id: str = "") -> KeyMetadata:
        if key_id not in self._cache:
            raise KeyError(f"Unknown key_id: {key_id}")
        if to_state not in KEY_LIFECYCLE_STATES:
            raise ValueError(f"Unsupported key lifecycle_state: {to_state}")
        k = self._cache[key_id]
        cur_state = "REVOKED" if k.revoked else k.lifecycle_state
        if to_state != cur_state and to_state not in ALLOWED_KEY_TRANSITIONS[cur_state]:
            raise ValueError(f"Illegal key state transition: {cur_state} -> {to_state}")
        strip_priv = to_state in ("ROTATION_PENDING", "ROTATED", "REVOKED")
        updated = SigningKeyRecord(
            key_id=k.key_id,
            source_module=k.source_module,
            algorithm=k.algorithm,
            verify_material=k.verify_material,
            signing_material=None if strip_priv else k.signing_material,
            not_before=k.not_before,
            expires_at=k.expires_at,
            revoked=(to_state == "REVOKED" or k.revoked),
            lifecycle_state=to_state,
            created_at=k.created_at,
            rotated_to_key_id=rotated_to_key_id or k.rotated_to_key_id,
        )
        self._cache[key_id] = updated
        return updated.to_metadata()

    def list_key_metadata(self) -> list[KeyMetadata]:
        return [self._cache[kid].to_metadata() for kid in sorted(self._cache)]

    def provider_health(self) -> KeyProviderHealth:
        return _summarize_key_records(list(self._cache.values()), provider_type="LocalFileKeyProvider")

    def get_key(self, key_id: str) -> SigningKeyRecord | None:
        return self._cache.get(key_id)


class ExternalKmsKeyProvider:
    """
    Vendor-neutral KMS / OS keyring boundary.
    Fail-closed by default when unprovisioned (never mints or hardcodes production secrets).
    """

    def __init__(
        self,
        *,
        backend_name: str = "unprovisioned-kms",
        key_namespace: str = "upis",
        resolver: Callable[[str], SigningKeyRecord | None] | None = None,
        metadata_lister: Callable[[], list[KeyMetadata]] | None = None,
        health_probe: Callable[[], tuple[bool, str]] | None = None,
    ) -> None:
        self.backend_name = backend_name
        self.key_namespace = key_namespace
        self._resolver = resolver
        self._metadata_lister = metadata_lister
        self._health_probe = health_probe

    def get_key(self, key_id: str) -> SigningKeyRecord | None:
        if self._resolver is None:
            raise KeyProviderUnavailableError(
                f"External KMS backend '{self.backend_name}' is not provisioned (founder approval required)."
            )
        try:
            return self._resolver(key_id)
        except KeyProviderError:
            raise
        except Exception as exc:
            raise KeyProviderUnavailableError(
                f"External KMS '{self.backend_name}' failed resolving '{key_id}': {exc}"
            ) from exc

    def list_key_metadata(self) -> list[KeyMetadata]:
        if self._metadata_lister is None:
            return []
        try:
            return list(self._metadata_lister())
        except Exception as exc:
            raise KeyProviderUnavailableError(f"Failed listing metadata from '{self.backend_name}': {exc}") from exc

    def provider_health(self) -> KeyProviderHealth:
        if self._resolver is None:
            return KeyProviderHealth(
                provider_type=f"ExternalKmsKeyProvider({self.backend_name})",
                status="UNPROVISIONED",
                available=False,
                details="No external KMS backend bound; gated on founder provisioning.",
            )
        if self._health_probe is not None:
            try:
                ok, msg = self._health_probe()
            except Exception as exc:
                return KeyProviderHealth(
                    provider_type=f"ExternalKmsKeyProvider({self.backend_name})",
                    status="UNAVAILABLE",
                    available=False,
                    details=str(exc)[:200],
                )
            if not ok:
                return KeyProviderHealth(
                    provider_type=f"ExternalKmsKeyProvider({self.backend_name})",
                    status="UNAVAILABLE",
                    available=False,
                    details=msg[:200],
                )
        keys = self.list_key_metadata() if self._metadata_lister is not None else []
        return KeyProviderHealth(
            provider_type=f"ExternalKmsKeyProvider({self.backend_name})",
            status="HEALTHY",
            available=True,
            key_count=len(keys),
            active_keys=sum(1 for k in keys if k.lifecycle_state == "ACTIVE" and not k.revoked),
            rotation_pending_keys=sum(1 for k in keys if k.lifecycle_state == "ROTATION_PENDING" and not k.revoked),
            rotated_keys=sum(1 for k in keys if k.lifecycle_state == "ROTATED"),
            revoked_keys=sum(1 for k in keys if k.revoked or k.lifecycle_state == "REVOKED"),
            details=f"Backend '{self.backend_name}' namespace '{self.key_namespace}' reachable",
        )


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


class EventSecurityProcessor:
    """
    Validates authenticity, schema, replay/idempotency, and project bounds
    for incoming ecosystem events before passing them to domain handlers.
    """

    def __init__(
        self,
        conn: sqlite3.Connection,
        key_provider: EventKeyProvider,
        *,
        max_event_age_seconds: int = 3600,
        max_retries: int = 3,
        authorized_projects: set[str] | None = None,
    ) -> None:
        self.conn = conn
        self.key_provider = key_provider
        self.max_event_age_seconds = max_event_age_seconds
        self.max_retries = max_retries
        self.authorized_projects = authorized_projects

    def revoke_key(self, key_id: str, *, reason: str = "manual_revocation", revoked_by: str = "founder") -> None:
        now_iso = datetime.now(UTC).isoformat()
        with db_transaction(self.conn, immediate=True):
            self.conn.execute(
                """
                INSERT OR REPLACE INTO upis_event_key_revocations (key_id, reason, revoked_by, revoked_at)
                VALUES (?, ?, ?, ?)
                """,
                (key_id, reason, revoked_by, now_iso),
            )

    def _is_key_revoked_in_db(self, key_id: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM upis_event_key_revocations WHERE key_id = ?",
            (key_id,),
        ).fetchone()
        return row is not None

    def _persist_log(
        self,
        env: UpisEventEnvelope,
        *,
        signature_status: str,
        processing_status: str,
        retry_count: int = 0,
        proposal_id: str = "",
        error_code: str = "",
        error_message: str = "",
        received_at: str,
        processed_at: str | None = None,
    ) -> None:
        with db_transaction(self.conn, immediate=True):
            self.conn.execute(
                """
                INSERT INTO upis_event_log (
                    event_id, idempotency_key, event_type, schema_version, source_module,
                    source_instance, project_id, aggregate_id, sequence_number, correlation_id,
                    causation_id, payload_json, payload_hash, key_id, signature_algorithm,
                    signature_status, processing_status, retry_count, max_retries, proposal_id,
                    error_code, error_message, provenance_json, occurred_at, received_at, processed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    signature_status = excluded.signature_status,
                    processing_status = excluded.processing_status,
                    retry_count = excluded.retry_count,
                    proposal_id = CASE WHEN excluded.proposal_id != '' THEN excluded.proposal_id ELSE upis_event_log.proposal_id END,
                    error_code = excluded.error_code,
                    error_message = excluded.error_message,
                    processed_at = excluded.processed_at
                """,
                (
                    env.event_id,
                    env.idempotency_key,
                    env.event_type,
                    env.schema_version,
                    env.source_module,
                    env.source_instance,
                    env.project_id,
                    env.aggregate_id,
                    env.sequence_number,
                    env.correlation_id,
                    env.causation_id,
                    json.dumps(env.payload, sort_keys=True, default=str),
                    env.payload_hash,
                    env.key_id,
                    env.signature_algorithm,
                    signature_status,
                    processing_status,
                    retry_count,
                    self.max_retries,
                    proposal_id,
                    error_code,
                    error_message[:300],
                    json.dumps(
                        ({**env.provenance, "_envelope_signature": env.signature} if env.signature else env.provenance),
                        sort_keys=True,
                        default=str,
                    ),
                    env.occurred_at,
                    received_at,
                    processed_at,
                ),
            )

    def process_event(
        self,
        envelope: UpisEventEnvelope,
        handler: Callable[[UpisEventEnvelope], str] | None = None,
    ) -> EventProcessingResult:
        """
        Execute deterministic verification and idempotent consumption pipeline:
        RECEIVED -> AUTHENTICATED -> VALIDATED -> ACCEPTED -> PROCESSED
        """
        now_dt = datetime.now(UTC)
        received_at = now_dt.isoformat()
        states = ["RECEIVED"]

        # 0. Check existing log by event_id or idempotency_key (for DUPLICATE vs RETRY_PENDING)
        existing = self.conn.execute(
            """
            SELECT * FROM upis_event_log
            WHERE event_id = ? OR idempotency_key = ?
            LIMIT 1
            """,
            (envelope.event_id, envelope.idempotency_key),
        ).fetchone()
        retry_count = int(existing["retry_count"]) if existing else 0
        if existing and str(existing["processing_status"]) == "PROCESSED":
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="DUPLICATE",
                state_history=["RECEIVED", "DUPLICATE"],
                authenticated=True,
                validated=True,
                duplicate=True,
                retry_count=retry_count,
                proposal_id=str(existing["proposal_id"] or ""),
                processed_at=str(existing["processed_at"] or received_at),
            )

        # 1. Payload integrity hash check
        expected_hash = compute_payload_hash(envelope.payload)
        if not hmac.compare_digest(expected_hash, envelope.payload_hash):
            if existing is None:
                self._persist_log(
                    envelope,
                    signature_status="TAMPERED_PAYLOAD",
                    processing_status="INVALID_SIGNATURE",
                    error_code="PAYLOAD_HASH_MISMATCH",
                    error_message="payload_hash does not match canonical payload digest.",
                    received_at=received_at,
                )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="PAYLOAD_HASH_MISMATCH",
                error_message="Payload digest mismatch.",
            )

        # 2. Cryptographic signature & key lifecycle authentication
        if not envelope.key_id or not envelope.signature or envelope.signature_algorithm == "none":
            if existing is None:
                self._persist_log(
                    envelope,
                    signature_status="MISSING_OR_UNKNOWN_KEY",
                    processing_status="INVALID_SIGNATURE",
                    error_code="UNKNOWN_OR_UNSIGNED",
                    error_message=f"Missing or unsigned envelope (key_id='{envelope.key_id}').",
                    received_at=received_at,
                )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="UNKNOWN_OR_UNSIGNED",
                error_message=f"Missing/unsigned signing key '{envelope.key_id}'.",
            )

        try:
            key_rec = self.key_provider.get_key(envelope.key_id)
        except (KeyProviderUnavailableError, KeyProviderError, OSError, RuntimeError) as exc:
            # Fail-closed on key provider outage: NEVER authenticate or accept unsigned events.
            next_retry = retry_count + 1
            retryable = next_retry < self.max_retries
            term_status = "RETRY_PENDING" if retryable else "PROCESSING_FAILED"
            self._persist_log(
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
            if existing is None:
                self._persist_log(
                    envelope,
                    signature_status="MISSING_OR_UNKNOWN_KEY",
                    processing_status="INVALID_SIGNATURE",
                    error_code="UNKNOWN_OR_UNSIGNED",
                    error_message=f"Unknown key_id='{envelope.key_id}'.",
                    received_at=received_at,
                )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="UNKNOWN_OR_UNSIGNED",
                error_message=f"Missing/unknown signing key '{envelope.key_id}'.",
            )

        if key_rec.revoked or key_rec.lifecycle_state == "REVOKED" or self._is_key_revoked_in_db(key_rec.key_id):
            if existing is None:
                self._persist_log(
                    envelope,
                    signature_status="REVOKED",
                    processing_status="INVALID_SIGNATURE",
                    error_code="KEY_REVOKED",
                    error_message=f"Signing key '{key_rec.key_id}' is revoked.",
                    received_at=received_at,
                )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="KEY_REVOKED",
                error_message=f"Key '{key_rec.key_id}' is revoked.",
            )

        if key_rec.lifecycle_state == "CREATED":
            if existing is None:
                self._persist_log(
                    envelope,
                    signature_status="NOT_ACTIVE",
                    processing_status="INVALID_SIGNATURE",
                    error_code="KEY_NOT_ACTIVE",
                    error_message=f"Signing key '{key_rec.key_id}' is in CREATED state.",
                    received_at=received_at,
                )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="KEY_NOT_ACTIVE",
                error_message=f"Key '{key_rec.key_id}' is not active (CREATED).",
            )

        if key_rec.lifecycle_state == "ROTATED":
            if existing is None:
                self._persist_log(
                    envelope,
                    signature_status="ROTATED",
                    processing_status="INVALID_SIGNATURE",
                    error_code="KEY_ROTATED",
                    error_message=f"Signing key '{key_rec.key_id}' has been retired (ROTATED).",
                    received_at=received_at,
                )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="KEY_ROTATED",
                error_message=f"Key '{key_rec.key_id}' is retired (ROTATED).",
            )

        if key_rec.lifecycle_state not in ("ACTIVE", "ROTATION_PENDING"):
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="KEY_INVALID_STATE",
                error_message=f"Unsupported key lifecycle state '{key_rec.lifecycle_state}'.",
            )

        if key_rec.not_before:
            try:
                nb_dt = datetime.fromisoformat(key_rec.not_before)
                if nb_dt.tzinfo is None:
                    nb_dt = nb_dt.replace(tzinfo=UTC)
                if now_dt < nb_dt:
                    return EventProcessingResult(
                        event_id=envelope.event_id,
                        event_type=envelope.event_type,
                        project_id=envelope.project_id,
                        status="INVALID_SIGNATURE",
                        state_history=[*states, "INVALID_SIGNATURE"],
                        error_code="KEY_NOT_YET_VALID",
                        error_message="Signing key not_before timestamp is in the future.",
                    )
            except ValueError:
                return EventProcessingResult(
                    event_id=envelope.event_id,
                    event_type=envelope.event_type,
                    project_id=envelope.project_id,
                    status="INVALID_SIGNATURE",
                    state_history=[*states, "INVALID_SIGNATURE"],
                    error_code="INVALID_KEY_NOT_BEFORE",
                    error_message="Malformed key not_before timestamp.",
                )

        if key_rec.source_module != envelope.source_module:
            if existing is None:
                self._persist_log(
                    envelope,
                    signature_status="MODULE_MISMATCH",
                    processing_status="INVALID_SIGNATURE",
                    error_code="SOURCE_MODULE_MISMATCH",
                    error_message=f"Key belongs to '{key_rec.source_module}', event says '{envelope.source_module}'.",
                    received_at=received_at,
                )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="SOURCE_MODULE_MISMATCH",
                error_message="Key source_module mismatch.",
            )

        if key_rec.expires_at:
            try:
                exp_dt = datetime.fromisoformat(key_rec.expires_at)
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=UTC)
                if now_dt > exp_dt:
                    if existing is None:
                        self._persist_log(
                            envelope,
                            signature_status="EXPIRED_KEY",
                            processing_status="INVALID_SIGNATURE",
                            error_code="KEY_EXPIRED",
                            error_message="Signing key expired.",
                            received_at=received_at,
                        )
                    return EventProcessingResult(
                        event_id=envelope.event_id,
                        event_type=envelope.event_type,
                        project_id=envelope.project_id,
                        status="INVALID_SIGNATURE",
                        state_history=[*states, "INVALID_SIGNATURE"],
                        error_code="KEY_EXPIRED",
                        error_message="Signing key expired.",
                    )
            except ValueError:
                return EventProcessingResult(
                    event_id=envelope.event_id,
                    event_type=envelope.event_type,
                    project_id=envelope.project_id,
                    status="INVALID_SIGNATURE",
                    state_history=[*states, "INVALID_SIGNATURE"],
                    error_code="INVALID_KEY_EXPIRY",
                    error_message="Malformed key expiry.",
                )

        if envelope.signature_algorithm != key_rec.algorithm:
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="ALGORITHM_MISMATCH",
                error_message="Algorithm mismatch with registered key.",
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
            if existing is None:
                self._persist_log(
                    envelope,
                    signature_status="INVALID",
                    processing_status="INVALID_SIGNATURE",
                    error_code="BAD_SIGNATURE",
                    error_message="Cryptographic signature verification failed.",
                    received_at=received_at,
                )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="INVALID_SIGNATURE",
                state_history=[*states, "INVALID_SIGNATURE"],
                error_code="BAD_SIGNATURE",
                error_message="Invalid event signature.",
            )

        states.append("AUTHENTICATED")

        # 3. Timestamp & replay window check
        try:
            occ_dt = datetime.fromisoformat(envelope.occurred_at)
            if occ_dt.tzinfo is None:
                occ_dt = occ_dt.replace(tzinfo=UTC)
        except ValueError:
            self._persist_log(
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
        if age_sec > self.max_event_age_seconds or age_sec < -60:
            self._persist_log(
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

        # 4. Schema registry & required payload validation
        spec = REGISTERED_EVENT_TYPES.get(envelope.event_type)
        if spec is None or spec["module"] != envelope.source_module:
            self._persist_log(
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
            self._persist_log(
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

        # 5. Project validation
        try:
            validate_project_id(envelope.project_id)
        except ValueError as exc:
            self._persist_log(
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

        if self.authorized_projects is not None and envelope.project_id not in self.authorized_projects:
            self._persist_log(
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

        # 6. Monotonic sequence check when sequence_number supplied
        src_seq_key = f"{envelope.source_module}:{envelope.source_instance}:{envelope.project_id}"
        if envelope.sequence_number is not None:
            seq_row = self.conn.execute(
                "SELECT last_sequence_number FROM upis_replay_nonces WHERE source_key = ?",
                (src_seq_key,),
            ).fetchone()
            last_seq = int(seq_row["last_sequence_number"]) if seq_row else 0
            if envelope.sequence_number <= last_seq:
                self._persist_log(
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
        self._persist_log(
            envelope,
            signature_status="VALID",
            processing_status="ACCEPTED",
            retry_count=retry_count,
            received_at=received_at,
        )

        # 7. Dispatch to handler with bounded retry semantics
        try:
            proposal_id = handler(envelope) if handler is not None else ""
            done_at = datetime.now(UTC).isoformat()
            if envelope.sequence_number is not None:
                with db_transaction(self.conn, immediate=True):
                    self.conn.execute(
                        """
                        INSERT INTO upis_replay_nonces (source_key, last_sequence_number, updated_at)
                        VALUES (?, ?, ?)
                        ON CONFLICT(source_key) DO UPDATE SET
                            last_sequence_number = excluded.last_sequence_number,
                            updated_at = excluded.updated_at
                        """,
                        (src_seq_key, envelope.sequence_number, done_at),
                    )
            self._persist_log(
                envelope,
                signature_status="VALID",
                processing_status="PROCESSED",
                retry_count=retry_count,
                proposal_id=proposal_id,
                received_at=received_at,
                processed_at=done_at,
            )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status="PROCESSED",
                state_history=[*states, "PROCESSED"],
                authenticated=True,
                validated=True,
                retry_count=retry_count,
                proposal_id=proposal_id,
                processed_at=done_at,
            )
        except Exception as exc:
            next_retry = retry_count + 1
            retryable = next_retry < self.max_retries
            term_status = "RETRY_PENDING" if retryable else "PROCESSING_FAILED"
            self._persist_log(
                envelope,
                signature_status="VALID",
                processing_status=term_status,
                retry_count=next_retry,
                error_code="HANDLER_ERROR",
                error_message=str(exc),
                received_at=received_at,
            )
            return EventProcessingResult(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                project_id=envelope.project_id,
                status=term_status,
                state_history=[*states, term_status],
                authenticated=True,
                validated=True,
                retry_count=next_retry,
                retryable=retryable,
                error_code="HANDLER_ERROR",
                error_message=str(exc)[:300],
            )

    def inspect_event_log(
        self,
        *,
        statuses: tuple[str, ...] | None = None,
        project_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Inspect UPIS event log entries cleanly without exposing any secret key material."""
        where: list[str] = []
        params: list[Any] = []
        if project_id is not None:
            where.append("project_id = ?")
            params.append(project_id)
        if statuses:
            placeholders = ", ".join("?" for _ in statuses)
            where.append(f"processing_status IN ({placeholders})")
            params.extend(statuses)
        clause = ("WHERE " + " AND ".join(where)) if where else ""
        sql = f"""
            SELECT event_id, idempotency_key, event_type, schema_version, source_module,
                   source_instance, project_id, aggregate_id, sequence_number, key_id,
                   signature_algorithm, signature_status, processing_status,
                   retry_count, max_retries, proposal_id, error_code, error_message,
                   occurred_at, received_at, processed_at
            FROM upis_event_log
            {clause}
            ORDER BY received_at ASC, event_id ASC
            LIMIT ?
        """
        params.append(max(1, min(limit, 500)))
        rows = self.conn.execute(sql, tuple(params)).fetchall()
        now_dt = datetime.now(UTC)
        out: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            try:
                rec_dt = datetime.fromisoformat(str(item["received_at"]))
                if rec_dt.tzinfo is None:
                    rec_dt = rec_dt.replace(tzinfo=UTC)
                item["age_seconds"] = max(0.0, round((now_dt - rec_dt).total_seconds(), 2))
            except ValueError:
                item["age_seconds"] = 0.0
            out.append(item)
        return out

    def inspect_failed_events(
        self,
        *,
        project_id: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """List failed, rejected, or retry-pending events for operational dead-letter inspection."""
        return self.inspect_event_log(
            statuses=(
                "RETRY_PENDING",
                "PROCESSING_FAILED",
                "INVALID_SIGNATURE",
                "INVALID_SCHEMA",
                "UNAUTHORIZED_PROJECT",
                "REJECTED",
            ),
            project_id=project_id,
            limit=limit,
        )

    def dead_letter_stats(self, *, project_id: str | None = None) -> dict[str, Any]:
        """Summarize failed/pending event counts and oldest pending event age."""
        where = "WHERE project_id = ?" if project_id is not None else ""
        params: tuple[Any, ...] = (project_id,) if project_id is not None else ()
        rows = self.conn.execute(
            f"SELECT processing_status, count(*) AS cnt FROM upis_event_log {where} GROUP BY processing_status",
            params,
        ).fetchall()
        counts = {str(r["processing_status"]): int(r["cnt"]) for r in rows}
        pending_where = "processing_status IN ('RECEIVED','ACCEPTED','RETRY_PENDING')"
        if project_id is not None:
            pending_where += " AND project_id = ?"
        oldest_row = self.conn.execute(
            f"SELECT min(received_at) AS oldest_ts FROM upis_event_log WHERE {pending_where}",
            params,
        ).fetchone()
        oldest_age = 0.0
        oldest_ts = str(oldest_row["oldest_ts"]) if oldest_row and oldest_row["oldest_ts"] else ""
        if oldest_ts:
            try:
                dt = datetime.fromisoformat(oldest_ts)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=UTC)
                oldest_age = max(0.0, round((datetime.now(UTC) - dt).total_seconds(), 2))
            except ValueError:
                oldest_age = 0.0
        dead_letter_total = sum(
            counts.get(k, 0)
            for k in ("PROCESSING_FAILED", "INVALID_SIGNATURE", "INVALID_SCHEMA", "UNAUTHORIZED_PROJECT", "REJECTED")
        )
        return {
            "counts_by_status": counts,
            "retry_pending": counts.get("RETRY_PENDING", 0),
            "processing_failed": counts.get("PROCESSING_FAILED", 0),
            "dead_letter_total": dead_letter_total,
            "processed_total": counts.get("PROCESSED", 0),
            "oldest_pending_received_at": oldest_ts,
            "oldest_pending_age_seconds": oldest_age,
        }

    def safe_replay_event(
        self,
        event_id: str,
        *,
        envelope: UpisEventEnvelope | None = None,
        handler: Callable[[UpisEventEnvelope], str] | None = None,
    ) -> EventProcessingResult:
        """
        Safely replay an event currently in RETRY_PENDING or PROCESSING_FAILED.
        Always re-executes full cryptographic authentication, key lifecycle,
        schema validation, and idempotency checks (never bypasses security gates).
        """
        row = self.conn.execute(
            "SELECT * FROM upis_event_log WHERE event_id = ?",
            (event_id,),
        ).fetchone()
        if not row:
            raise KeyError(f"Event '{event_id}' not found in upis_event_log.")
        cur_status = str(row["processing_status"])
        if cur_status not in ("RETRY_PENDING", "PROCESSING_FAILED"):
            raise PermissionError(
                f"Safe replay refused for event '{event_id}' with processing_status='{cur_status}'."
            )
        if envelope is not None:
            if envelope.event_id != event_id:
                raise ValueError(f"Supplied envelope event_id='{envelope.event_id}' does not match '{event_id}'.")
            replay_env = envelope
        else:
            prov = json.loads(row["provenance_json"] or "{}")
            stored_sig = str(prov.pop("_envelope_signature", ""))
            replay_env = UpisEventEnvelope(
                event_id=str(row["event_id"]),
                event_type=str(row["event_type"]),
                schema_version=str(row["schema_version"]),
                source_module=str(row["source_module"]),
                source_instance=str(row["source_instance"]),
                project_id=str(row["project_id"]),
                aggregate_id=str(row["aggregate_id"]),
                occurred_at=str(row["occurred_at"]),
                emitted_at=str(row["received_at"]),
                sequence_number=row["sequence_number"],
                correlation_id=str(row["correlation_id"]),
                causation_id=str(row["causation_id"]),
                idempotency_key=str(row["idempotency_key"]),
                payload=json.loads(row["payload_json"] or "{}"),
                payload_hash=str(row["payload_hash"]),
                key_id=str(row["key_id"]),
                signature_algorithm=str(row["signature_algorithm"]),
                signature=stored_sig,
                provenance=prov,
            )
        return self.process_event(replay_env, handler=handler)
