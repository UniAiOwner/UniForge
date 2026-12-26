"""
UPIS Event Key Providers & Key Lifecycle Management.

Zero hardcoded secrets; supports InMemoryKeyProvider, LocalFileKeyProvider,
and ExternalKmsKeyProvider fail-closed abstraction.
"""

from __future__ import annotations

import os
import stat
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Callable, Protocol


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


