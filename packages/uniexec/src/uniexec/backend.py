"""Execution backend contract. No insecure subprocess fallback is provided."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Protocol

from uniexec.models import ExecutionRequest

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{12,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{16,}\b"),
    re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?([^\s'\"]{6,})"),
)


def _redact_output(text: str) -> str:
    if not text:
        return text
    out = text
    for pat in _SECRET_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out


@dataclass(frozen=True, slots=True)
class BackendResult:
    stdout: str = ""
    stderr: str = ""
    value: object | None = None
    duration_ms: float = 0.0

    def redacted(self) -> "BackendResult":
        """Return a copy with stdout/stderr scrubbed of credentials/tokens."""
        return BackendResult(
            stdout=_redact_output(self.stdout),
            stderr=_redact_output(self.stderr),
            value=self.value,
            duration_ms=self.duration_ms,
        )


@dataclass(frozen=True, slots=True)
class RemoteTaskEnvelope:
    """Verify-before-execute remote execution envelope (zero external deps)."""

    tenant_id: str
    workspace_id: str
    fencing_token: int
    nonce: str
    issued_at: str
    expires_at: str
    artifact_sha256: str
    kms_signature: str
    key_id: str
    key_version: int
    request: ExecutionRequest
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        if not _SLUG_RE.fullmatch(self.tenant_id) or not _SLUG_RE.fullmatch(self.workspace_id):
            raise ValueError("Invalid tenant_id or workspace_id slug")
        if self.fencing_token < 1:
            raise ValueError("fencing_token must be >= 1")
        if not self.nonce.strip():
            raise ValueError("nonce is required")
        if not _SHA256_RE.fullmatch(self.artifact_sha256):
            raise ValueError("artifact_sha256 must be lowercase 64-char hex")
        if not self.kms_signature.strip() or not self.key_id.strip() or self.key_version < 1:
            raise ValueError("kms_signature, key_id, and key_version >= 1 are required")
        iss = datetime.fromisoformat(self.issued_at)
        exp = datetime.fromisoformat(self.expires_at)
        if exp <= iss:
            raise ValueError("expires_at must be strictly after issued_at")

    def verify_before_execute(
        self,
        *,
        verifier: Callable[["RemoteTaskEnvelope"], bool],
        now: datetime | None = None,
    ) -> None:
        """Fail closed if TTL expired or cryptographic KMS verification returns False."""
        current = now or datetime.now(timezone.utc)
        exp = datetime.fromisoformat(self.expires_at)
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if current >= exp:
            raise PermissionError("REMOTE_ENVELOPE_EXPIRED")
        if not verifier(self):
            raise PermissionError("REMOTE_ENVELOPE_SIGNATURE_INVALID")


class ExecutionBackend(Protocol):
    """A backend must enforce OS isolation and resource limits before use."""

    @property
    def security_profile(self) -> str: ...

    def execute(self, request: ExecutionRequest) -> BackendResult: ...
