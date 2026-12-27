"""Fail-closed distributed BusTransport contracts for UniBus (Stage H5 opt-in)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional, Protocol, runtime_checkable
from urllib.parse import urlsplit, urlunsplit

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_CHANNEL_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TLS_SCHEMES = frozenset({"tls", "nats+tls", "rediss"})
_CLEARTEXT_SCHEMES = frozenset({"nats", "redis"})
_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class TransportUnavailableError(RuntimeError):
    """Raised whenever distributed transport is unprovisioned, unreachable, or insecure."""


def redact_transport_url(raw_url: str) -> str:
    """Strip embedded userinfo/passwords/tokens before emitting URLs in logs or errors."""
    if not raw_url:
        return ""
    parsed = urlsplit(raw_url)
    host = parsed.hostname or ""
    port = f":{parsed.port}" if parsed.port else ""
    netloc = f"[REDACTED]@{host}{port}" if (parsed.username or parsed.password) else f"{host}{port}"
    return urlunsplit((parsed.scheme, netloc, parsed.path, "", ""))


def validate_transport_url(
    raw_url: Optional[str],
    *,
    allow_insecure_loopback_for_testing: bool = False,
) -> str:
    """Require TLS schemes unless explicit loopback test opt-in is enabled."""
    if not raw_url or not raw_url.strip():
        raise TransportUnavailableError("UNPROVISIONED: UNIBUS_TRANSPORT_URL is not configured.")
    parsed = urlsplit(raw_url.strip())
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    safe_url = redact_transport_url(raw_url.strip())

    if scheme in _TLS_SCHEMES:
        return safe_url
    if (
        allow_insecure_loopback_for_testing
        and scheme in _CLEARTEXT_SCHEMES
        and host in _LOOPBACK_HOSTS
    ):
        return safe_url
    raise TransportUnavailableError(
        f"INSECURE_OR_UNSUPPORTED_TRANSPORT_URL: TLS required for {safe_url}"
    )


def build_tenant_subject(tenant_id: str, workspace_id: str, channel: str) -> str:
    """Validate slugs & channel and return a prefix-locked subject free of wildcards."""
    if not _SLUG_RE.fullmatch(tenant_id) or not _SLUG_RE.fullmatch(workspace_id):
        raise ValueError(f"Invalid tenant/workspace slug: {tenant_id!r}/{workspace_id!r}")
    if (
        not _CHANNEL_RE.fullmatch(channel)
        or ".." in channel
        or "*" in channel
        or ">" in channel
    ):
        raise ValueError(f"Invalid or wildcard channel rejected: {channel!r}")
    return f"uniforge.{tenant_id}.{workspace_id}.{channel}"


@dataclass(frozen=True, slots=True)
class DistributedLease:
    lease_id: str
    fencing_token: int
    ttl_ms: int
    owner_id: str
    subject: str

    def __post_init__(self) -> None:
        if self.fencing_token < 1:
            raise ValueError("fencing_token must be >= 1")
        if self.ttl_ms < 1:
            raise ValueError("ttl_ms must be >= 1")


@dataclass(frozen=True, slots=True)
class DistributedEnvelope:
    tenant_id: str
    workspace_id: str
    channel: str
    payload_sha256: str
    idempotency_key: str
    nonce: str
    issued_at: str
    expires_at: str
    kms_signature: str
    key_id: str
    key_version: int
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        build_tenant_subject(self.tenant_id, self.workspace_id, self.channel)
        if not _SHA256_RE.fullmatch(self.payload_sha256):
            raise ValueError("payload_sha256 must be lowercase 64-char hex")
        if not self.idempotency_key.strip() or not self.nonce.strip():
            raise ValueError("idempotency_key and nonce are required")
        if not self.kms_signature.strip() or not self.key_id.strip() or self.key_version < 1:
            raise ValueError("Valid KMS signature, key_id, and key_version are required")
        iss = datetime.fromisoformat(self.issued_at)
        exp = datetime.fromisoformat(self.expires_at)
        if exp <= iss:
            raise ValueError("expires_at must be strictly after issued_at")


@runtime_checkable
class BusTransport(Protocol):
    """Opt-in distributed bus transport contract (zero SQLite/in-memory fallback)."""

    def publish(self, envelope: DistributedEnvelope) -> str: ...

    def subscribe(
        self,
        *,
        tenant_id: str,
        workspace_id: str,
        channel: str,
        handler: Callable[[DistributedEnvelope], None],
    ) -> str: ...

    def ack(self, message_id: str) -> None: ...

    def nack(self, message_id: str, *, dead_letter: bool = False) -> None: ...

    def acquire_distributed_lease(
        self,
        *,
        tenant_id: str,
        workspace_id: str,
        channel: str,
        owner_id: str,
        ttl_ms: int,
    ) -> DistributedLease: ...


class UnprovisionedBusTransport:
    """Default fail-closed distributed transport; never falls back to SQLite or memory."""

    def __init__(
        self,
        transport_url: Optional[str] = None,
        *,
        allow_insecure_loopback_for_testing: bool = False,
    ) -> None:
        self._raw_url = transport_url if transport_url is not None else os.environ.get("UNIBUS_TRANSPORT_URL")
        self._allow_loopback = allow_insecure_loopback_for_testing

    def _require_provisioned(self) -> None:
        safe_url = validate_transport_url(
            self._raw_url,
            allow_insecure_loopback_for_testing=self._allow_loopback,
        )
        raise TransportUnavailableError(
            f"UNPROVISIONED: Distributed BusTransport client not provisioned for {safe_url}"
        )

    def publish(self, envelope: DistributedEnvelope) -> str:
        self._require_provisioned()
        return ""

    def subscribe(
        self,
        *,
        tenant_id: str,
        workspace_id: str,
        channel: str,
        handler: Callable[[DistributedEnvelope], None],
    ) -> str:
        build_tenant_subject(tenant_id, workspace_id, channel)
        self._require_provisioned()
        return ""

    def ack(self, message_id: str) -> None:
        self._require_provisioned()

    def nack(self, message_id: str, *, dead_letter: bool = False) -> None:
        self._require_provisioned()

    def acquire_distributed_lease(
        self,
        *,
        tenant_id: str,
        workspace_id: str,
        channel: str,
        owner_id: str,
        ttl_ms: int,
    ) -> DistributedLease:
        build_tenant_subject(tenant_id, workspace_id, channel)
        self._require_provisioned()
        raise AssertionError("unreachable")


__all__ = [
    "BusTransport",
    "DistributedEnvelope",
    "DistributedLease",
    "TransportUnavailableError",
    "UnprovisionedBusTransport",
    "build_tenant_subject",
    "redact_transport_url",
    "validate_transport_url",
]
