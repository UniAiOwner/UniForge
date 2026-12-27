"""Canonical secret redaction owned by UniVerify.

Zero cross-package imports so every pillar can redact secrets consistently
without coupling to UniBus.
"""

from __future__ import annotations

import re

_CANONICAL_SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{12,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{16,}\b"),
    re.compile(r"\b" r"gh" r"p_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?([^\s'\"]{6,})"),
)


def redact_secrets(text: str) -> str:
    """Canonical secret redactor shared across UniForge packages."""
    if not text:
        return text
    out = text
    for pat in _CANONICAL_SECRET_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out


__all__ = ["_CANONICAL_SECRET_PATTERNS", "redact_secrets"]
