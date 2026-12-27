"""Fail-closed external KMS key provider contracts for UniGov (Stage H5 opt-in)."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Protocol, runtime_checkable

from unigov.tenancy import TenantContext

_SUPPORTED_ALGORITHMS = frozenset({"Ed25519", "ECDSA-P256-SHA256"})
_SECRET_LEAK_RE = re.compile(
    r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?([^\s'\"]{4,})"
)


class KmsStatus(StrEnum):
    UNPROVISIONED = "UNPROVISIONED"
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"


class KmsUnprovisionedError(RuntimeError):
    """Raised whenever KMS signing/verification is invoked without provisioned KMS/HSM."""


def _sanitize_kms_error(msg: str) -> str:
    return _SECRET_LEAK_RE.sub("[REDACTED]", msg)


def build_kms_aad(tenant: TenantContext, *, domain: str, key_id: str, key_version: int) -> bytes:
    """Build deterministic domain- and tenant-separated AAD to prevent cross-tenant replay."""
    if not domain or not domain.strip():
        raise ValueError("KMS domain separator must be non-empty")
    if not key_id or not key_id.strip():
        raise ValueError("KMS key_id must be non-empty")
    if key_version < 1:
        raise ValueError("KMS key_version must be >= 1")
    return f"uniforge-kms-v1|{domain.strip()}|{tenant.tenant_id}|{tenant.workspace_id}|{key_id.strip()}|{key_version}".encode(
        "utf-8"
    )


@runtime_checkable
class ExternalKmsKeyProvider(Protocol):
    """Opt-in external KMS/HSM signing contract (never falls back to local software keys)."""

    def key_status(self) -> KmsStatus: ...

    def sign_digest(
        self,
        digest_sha256: str,
        *,
        tenant: TenantContext,
        domain: str,
        algorithm: str = "Ed25519",
    ) -> str: ...

    def verify_signature(
        self,
        digest_sha256: str,
        signature: str,
        *,
        tenant: TenantContext,
        domain: str,
        key_id: str,
        key_version: int,
        algorithm: str = "Ed25519",
    ) -> bool: ...


class UnprovisionedKmsKeyProvider:
    """Default fail-closed KMS provider: returns UNPROVISIONED and raises on sign/verify."""

    def key_status(self) -> KmsStatus:
        return KmsStatus.UNPROVISIONED

    def sign_digest(
        self,
        digest_sha256: str,
        *,
        tenant: TenantContext,
        domain: str,
        algorithm: str = "Ed25519",
    ) -> str:
        if algorithm not in _SUPPORTED_ALGORITHMS:
            raise ValueError(f"Unsupported KMS algorithm: {algorithm}")
        raise KmsUnprovisionedError(
            _sanitize_kms_error(
                f"UNPROVISIONED: External KMS unavailable for tenant={tenant.tenant_id}/{tenant.workspace_id}"
            )
        )

    def verify_signature(
        self,
        digest_sha256: str,
        signature: str,
        *,
        tenant: TenantContext,
        domain: str,
        key_id: str,
        key_version: int,
        algorithm: str = "Ed25519",
    ) -> bool:
        if algorithm not in _SUPPORTED_ALGORITHMS:
            raise ValueError(f"Unsupported KMS algorithm: {algorithm}")
        raise KmsUnprovisionedError(
            _sanitize_kms_error(
                f"UNPROVISIONED: External KMS unavailable to verify key_id={key_id} v{key_version}"
            )
        )


__all__ = [
    "ExternalKmsKeyProvider",
    "KmsStatus",
    "KmsUnprovisionedError",
    "UnprovisionedKmsKeyProvider",
    "build_kms_aad",
]
