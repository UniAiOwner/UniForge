"""
UV-C4 Trusted Public-Key Registry & Key Lifecycle Manager.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import BaseModel, Field

from univerify.evidence.canonicalization import canonical_sha256

KeyLifecycleStatus = Literal[
    "GENERATED",
    "REGISTERED",
    "ACTIVE",
    "EXPIRED",
    "ROTATED",
    "REVOKED",
]


def compute_public_key_fingerprint(public_key_pem: str) -> str:
    """Compute SHA-256 hex fingerprint over raw 32-byte Ed25519 public key."""
    pub = serialization.load_pem_public_key(public_key_pem.encode("utf-8"))
    if not isinstance(pub, Ed25519PublicKey):
        raise ValueError("Only Ed25519 public keys are supported.")
    raw = pub.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return hashlib.sha256(raw).hexdigest()


class TrustedKeyEntry(BaseModel):
    key_id: str
    signer_id: str
    algorithm: Literal["Ed25519"] = "Ed25519"
    public_key_pem: str
    public_key_fingerprint: str
    not_before: str
    expires_at: str
    status: KeyLifecycleStatus = "REGISTERED"
    allowed_scope: List[str] = Field(default_factory=lambda: ["attestation"])
    revoked_at: Optional[str] = None
    revocation_reason: Optional[str] = None
    rotated_to_key_id: Optional[str] = None
    provenance: Dict[str, Any] = Field(default_factory=dict)


class TrustKeyRegistry:
    """Trusted public-key registry with fingerprint binding, rotation, and revocation."""

    def __init__(self, *, registry_version: str = "1.0") -> None:
        self.registry_version = registry_version
        self._keys: Dict[str, TrustedKeyEntry] = {}

    def register_key(self, entry: TrustedKeyEntry) -> TrustedKeyEntry:
        actual_fp = compute_public_key_fingerprint(entry.public_key_pem)
        if actual_fp != entry.public_key_fingerprint:
            raise ValueError(
                f"KEY_FINGERPRINT_MISMATCH for '{entry.key_id}': "
                f"expected={entry.public_key_fingerprint}, actual={actual_fp}"
            )
        existing = self._keys.get(entry.key_id)
        if existing is not None:
            if existing.public_key_fingerprint != actual_fp:
                raise ValueError(
                    f"KEY_SUBSTITUTION_REJECTED: key_id '{entry.key_id}' already bound to a different public key."
                )
            raise ValueError(f"DUPLICATE_KEY_ID: key_id '{entry.key_id}' is already registered.")
        self._keys[entry.key_id] = entry
        return entry

    def activate_key(self, key_id: str) -> TrustedKeyEntry:
        entry = self._require_entry(key_id)
        if entry.status == "REVOKED":
            raise ValueError(f"Cannot activate revoked key '{key_id}'.")
        updated = entry.model_copy(update={"status": "ACTIVE"})
        self._keys[key_id] = updated
        return updated

    def rotate_key(self, old_key_id: str, new_entry: TrustedKeyEntry) -> Tuple[TrustedKeyEntry, TrustedKeyEntry]:
        old_entry = self._require_entry(old_key_id)
        if old_entry.status == "REVOKED":
            raise ValueError(f"Cannot rotate from revoked key '{old_key_id}'.")
        self.register_key(new_entry)
        activated_new = self.activate_key(new_entry.key_id)
        rotated_old = old_entry.model_copy(
            update={"status": "ROTATED", "rotated_to_key_id": new_entry.key_id}
        )
        self._keys[old_key_id] = rotated_old
        return rotated_old, activated_new

    def revoke_key(
        self,
        key_id: str,
        *,
        reason: str,
        revoked_at: Optional[str] = None,
    ) -> TrustedKeyEntry:
        entry = self._require_entry(key_id)
        ts = revoked_at or datetime.now(timezone.utc).isoformat()
        revoked = entry.model_copy(
            update={
                "status": "REVOKED",
                "revoked_at": ts,
                "revocation_reason": reason,
            }
        )
        self._keys[key_id] = revoked
        return revoked

    def resolve_key(
        self,
        key_id: str,
        *,
        expected_signer_id: Optional[str] = None,
        algorithm: str = "Ed25519",
        check_expiry: bool = True,
        allow_rotated_historical: bool = True,
        clock_tolerance_sec: int = 30,
        now: Optional[datetime] = None,
    ) -> Tuple[Optional[TrustedKeyEntry], List[str]]:
        entry = self._keys.get(key_id)
        if entry is None:
            return None, [f"UNKNOWN_SIGNER_KEY: '{key_id}' is not in trusted registry."]

        errors: List[str] = []
        if algorithm != entry.algorithm:
            errors.append(f"ALGORITHM_MISMATCH: expected={entry.algorithm}, got={algorithm}")
        if expected_signer_id is not None and entry.signer_id != expected_signer_id:
            errors.append(f"SIGNER_IDENTITY_MISMATCH: expected={entry.signer_id}, got={expected_signer_id}")

        try:
            actual_fp = compute_public_key_fingerprint(entry.public_key_pem)
            if actual_fp != entry.public_key_fingerprint:
                errors.append("KEY_FINGERPRINT_MISMATCH")
        except Exception as exc:
            errors.append(f"INVALID_PUBLIC_KEY: {exc}")

        if entry.status == "REVOKED":
            errors.append(f"KEY_REVOKED: '{key_id}' ({entry.revocation_reason or 'revoked'})")
        elif entry.status == "EXPIRED":
            errors.append(f"KEY_EXPIRED: '{key_id}'")
        elif entry.status == "ROTATED" and not allow_rotated_historical:
            errors.append(f"KEY_ROTATED: '{key_id}' is no longer active for new signatures")
        elif entry.status == "GENERATED":
            errors.append(f"KEY_NOT_ACTIVE: '{key_id}' is not registered/activated")

        if check_expiry:
            cur = now or datetime.now(timezone.utc)
            tol = timedelta(seconds=clock_tolerance_sec)
            try:
                nb = datetime.fromisoformat(entry.not_before)
                exp = datetime.fromisoformat(entry.expires_at)
                if cur + tol < nb:
                    errors.append("KEY_NOT_YET_VALID")
                if cur - tol > exp:
                    errors.append("KEY_EXPIRED")
            except ValueError:
                errors.append("INVALID_KEY_VALIDITY_WINDOW")

        return entry, errors

    def compute_registry_digest(self) -> str:
        payload = {
            "registry_version": self.registry_version,
            "keys": {k: self._keys[k].model_dump() for k in sorted(self._keys)},
        }
        return canonical_sha256(payload)

    def save(self, path: Path | str) -> str:
        target = Path(path)
        digest = self.compute_registry_digest()
        doc = {
            "registry_version": self.registry_version,
            "registry_sha256": digest,
            "keys": {k: self._keys[k].model_dump() for k in sorted(self._keys)},
        }
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return digest

    @classmethod
    def load(
        cls,
        path: Path | str,
        *,
        expected_registry_sha256: Optional[str] = None,
    ) -> "TrustKeyRegistry":
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or "keys" not in doc or "registry_sha256" not in doc:
            raise ValueError("MALFORMED_TRUST_REGISTRY")
        reg = cls(registry_version=str(doc.get("registry_version", "1.0")))
        for k, raw in doc["keys"].items():
            entry = TrustedKeyEntry.model_validate(raw)
            if entry.key_id != k:
                raise ValueError("TRUST_REGISTRY_KEY_ID_MISMATCH")
            reg.register_key(entry)
        actual_digest = reg.compute_registry_digest()
        if actual_digest != doc["registry_sha256"]:
            raise ValueError("TRUST_REGISTRY_INTEGRITY_FAILED")
        if expected_registry_sha256 is not None and actual_digest != expected_registry_sha256:
            raise ValueError("TRUST_REGISTRY_ANCHOR_MISMATCH")
        return reg

    def _require_entry(self, key_id: str) -> TrustedKeyEntry:
        entry = self._keys.get(key_id)
        if entry is None:
            raise KeyError(f"Unknown key_id: '{key_id}'")
        return entry
