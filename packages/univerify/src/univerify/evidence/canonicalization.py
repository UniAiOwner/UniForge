"""
Deterministic Canonical Serialization for UniVerify Evidence Manifests (`UVM-R4`).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def canonical_json_bytes(data: Any) -> bytes:
    """Serialize `data` deterministically as sorted-key compact UTF-8 JSON."""
    text = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )
    return text.encode("utf-8")


def canonical_sha256(data: Any) -> str:
    """Compute SHA-256 hex digest over canonical JSON representation."""
    return hashlib.sha256(canonical_json_bytes(data)).hexdigest()
