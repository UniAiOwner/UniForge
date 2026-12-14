"""H1: Trusted Human-Principal Authentication Source & Key Custody (RISK-01).

C1 Disclosure:
    A passphrase-unlocked Ed25519 private key demonstrates control of the private key
    and knowledge of the passphrase on an interactive TTY. On a single-user workstation
    where an agent shares the same OS UID, software-only key custody cannot defend against
    a malicious same-UID process with ptrace or TTY/SSH_AUTH_SOCK access at unlock time.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from pydantic import BaseModel, Field

HUMAN_ASSERTION_DOMAIN = b"UNIGOV-HUMAN-ASSERTION-V1\x00"

AUTHORIZED_HUMAN_APPROVER_ROLES: frozenset[str] = frozenset(
    {
        "founder",
        "human-operator",
        "security-reviewer",
        "release-approver",
        "maintainer",
    }
)

FORBIDDEN_MACHINE_ACTORS: frozenset[str] = frozenset(
    {
        "unigov-policy-engine",
        "policy-engine",
        "unigov-executor",
        "executor",
        "agent",
        "orchestrator",
        "reflexive_learner",
        "system",
        "auto",
        "bot",
        "pending-human-decision",
    }
)


class AuthProviderError(ValueError):
    """Raised when human-principal authentication or key/registry custody fails."""


class TrustedKeyRecord(BaseModel):
    key_id: str
    principal_id: str
    principal_role: str
    issuer_id: str
    key_type: str = "principal"  # "principal" | "issuer"
    algorithm: str = "Ed25519"
    public_key_b64: str
    fingerprint_sha256: str
    status: str = "ACTIVE"  # ACTIVE | ROTATED | REVOKED
    created_at: str
    not_before: str
    expires_at: str
    revoked_at: Optional[str] = None
    revocation_reason: Optional[str] = None


class ApprovalChallenge(BaseModel):
    challenge_id: str
    challenge_nonce: str
    approval_request_id: str
    operation_id: str
    operation_type: str
    scope_hash: str
    operation_bindings: Dict[str, Any] = Field(default_factory=dict)
    issued_at: str
    expires_at: str


class HumanAuthAssertion(BaseModel):
    assertion_version: str = "1.0"
    challenge_id: str
    challenge_nonce: str
    approval_request_id: str
    operation_id: str
    operation_type: str
    scope_hash: str
    principal_id: str
    principal_role: str
    key_id: str
    authentication_method: str
    user_verification: str
    asserted_at: str
    human_assertion_signature: str


def canonical_json_bytes(payload: Dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64u_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def public_key_fingerprint(pub_bytes: bytes) -> str:
    return hashlib.sha256(pub_bytes).hexdigest()


def ensure_secure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    os.chmod(path, 0o700)


def validate_secure_file_permissions(path: Path, *, allow_group_read: bool = False) -> None:
    if not path.exists():
        raise AuthProviderError(f"Required security file missing: {path}")
    mode = path.stat().st_mode & 0o777
    forbidden_mask = 0o022 if allow_group_read else 0o077
    if mode & forbidden_mask:
        raise AuthProviderError(
            f"Insecure POSIX permissions {oct(mode)} on {path}; expected restrictive mode."
        )


def generate_ed25519_keypair(
    *,
    key_dir: Path,
    key_id: str,
    passphrase: str,
) -> Tuple[Path, bytes]:
    """Generate an Ed25519 keypair and persist passphrase-encrypted PKCS#8 private key (0600)."""
    if not passphrase or len(passphrase) < 8:
        raise AuthProviderError("Passphrase must be at least 8 characters.")
    ensure_secure_dir(key_dir)
    priv_path = key_dir / f"{key_id}.pk8"
    if priv_path.exists():
        raise AuthProviderError(f"Key file already exists: {priv_path}")

    private_key = Ed25519PrivateKey.generate()
    pub_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(passphrase.encode("utf-8")),
    )
    fd = os.open(str(priv_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, pem)
    finally:
        os.close(fd)
    os.chmod(priv_path, 0o600)
    return priv_path, pub_bytes


def load_encrypted_private_key(priv_path: Path, passphrase: str) -> Ed25519PrivateKey:
    validate_secure_file_permissions(priv_path, allow_group_read=False)
    raw = priv_path.read_bytes()
    try:
        key = serialization.load_pem_private_key(raw, password=passphrase.encode("utf-8"))
    except Exception as exc:
        raise AuthProviderError(f"Failed to unlock private key {priv_path}: {exc}") from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise AuthProviderError("Private key must be Ed25519.")
    return key


class TrustedKeyRegistry:
    """File-backed trusted public-key registry (outside .unigov/state.db)."""

    def __init__(self, registry_path: Path):
        self.registry_path = Path(registry_path)

    def _read_data(self) -> Dict[str, Any]:
        validate_secure_file_permissions(self.registry_path, allow_group_read=True)
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise AuthProviderError(f"Corrupt trust registry {self.registry_path}: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("keys"), dict):
            raise AuthProviderError(f"Invalid trust registry schema in {self.registry_path}")
        return data

    def save_records(self, records: list[TrustedKeyRecord]) -> None:
        ensure_secure_dir(self.registry_path.parent)
        payload = {
            "schema_version": "1.0",
            "keys": {rec.key_id: rec.model_dump() for rec in records},
        }
        tmp = self.registry_path.with_suffix(".tmp")
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, json.dumps(payload, indent=2, sort_keys=True).encode("utf-8"))
        finally:
            os.close(fd)
        os.replace(tmp, self.registry_path)

    def get_key(self, key_id: str) -> TrustedKeyRecord:
        data = self._read_data()
        raw = data["keys"].get(key_id)
        if raw is None:
            raise AuthProviderError(f"Unknown key_id '{key_id}' in trust registry.")
        return TrustedKeyRecord.model_validate(raw)

    def get_active_key(
        self,
        *,
        key_id: str,
        expected_key_type: str,
        now: Optional[datetime] = None,
    ) -> TrustedKeyRecord:
        rec = self.get_key(key_id)
        if rec.key_type != expected_key_type:
            raise AuthProviderError(
                f"Key '{key_id}' has type '{rec.key_type}', expected '{expected_key_type}'."
            )
        if rec.algorithm != "Ed25519":
            raise AuthProviderError(f"Unsupported key algorithm '{rec.algorithm}'.")
        if rec.status != "ACTIVE" or rec.revoked_at is not None:
            raise AuthProviderError(f"Key '{key_id}' is not ACTIVE (status={rec.status}).")
        ref_now = now or datetime.now(timezone.utc)
        nb = datetime.fromisoformat(rec.not_before)
        exp = datetime.fromisoformat(rec.expires_at)
        if nb.tzinfo is None:
            nb = nb.replace(tzinfo=timezone.utc)
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if ref_now < nb or ref_now >= exp:
            raise AuthProviderError(f"Key '{key_id}' is outside validity window.")
        pub_bytes = b64u_decode(rec.public_key_b64)
        if public_key_fingerprint(pub_bytes) != rec.fingerprint_sha256:
            raise AuthProviderError(f"Key '{key_id}' fingerprint mismatch in trust registry.")
        return rec

    @staticmethod
    def to_public_key(rec: TrustedKeyRecord) -> Ed25519PublicKey:
        return Ed25519PublicKey.from_public_bytes(b64u_decode(rec.public_key_b64))


def assertion_signing_payload(assertion_fields: Dict[str, Any]) -> bytes:
    clean = {k: v for k, v in assertion_fields.items() if k != "human_assertion_signature"}
    return HUMAN_ASSERTION_DOMAIN + canonical_json_bytes(clean)


def require_interactive_tty() -> None:
    if not sys.stdin.isatty():
        raise AuthProviderError(
            "Interactive TTY required for human authentication; non-TTY/piped execution rejected."
        )


def create_key_record(
    *,
    key_id: str,
    principal_id: str,
    principal_role: str,
    issuer_id: str,
    key_type: str,
    public_key_bytes: bytes,
    ttl_days: int = 180,
    now: Optional[datetime] = None,
) -> TrustedKeyRecord:
    ref_now = now or datetime.now(timezone.utc)
    return TrustedKeyRecord(
        key_id=key_id,
        principal_id=principal_id,
        principal_role=principal_role,
        issuer_id=issuer_id,
        key_type=key_type,
        algorithm="Ed25519",
        public_key_b64=b64u_encode(public_key_bytes),
        fingerprint_sha256=public_key_fingerprint(public_key_bytes),
        status="ACTIVE",
        created_at=ref_now.isoformat(),
        not_before=(ref_now - timedelta(seconds=30)).isoformat(),
        expires_at=(ref_now + timedelta(days=ttl_days)).isoformat(),
    )


def authenticate_human_principal(
    *,
    challenge: ApprovalChallenge,
    principal_id: str,
    principal_role: str,
    key_id: str,
    private_key_path: Path,
    passphrase_reader: Optional[Callable[[str], str]] = None,
    enforce_tty: bool = True,
    now: Optional[datetime] = None,
) -> HumanAuthAssertion:
    """Authenticate human principal via passphrase-protected Ed25519 key and sign challenge."""
    clean_pid = (principal_id or "").strip()
    clean_role = (principal_role or "").strip().lower()
    if not clean_pid or clean_pid.lower() in FORBIDDEN_MACHINE_ACTORS:
        raise AuthProviderError(f"Principal '{principal_id}' is missing or forbidden machine actor.")
    if clean_role not in AUTHORIZED_HUMAN_APPROVER_ROLES:
        raise AuthProviderError(f"Principal role '{principal_role}' is not authorized.")

    if enforce_tty:
        require_interactive_tty()

    ref_now = now or datetime.now(timezone.utc)
    ch_exp = datetime.fromisoformat(challenge.expires_at)
    if ch_exp.tzinfo is None:
        ch_exp = ch_exp.replace(tzinfo=timezone.utc)
    if ref_now >= ch_exp:
        raise AuthProviderError("Approval challenge has expired.")

    if passphrase_reader is not None:
        passphrase = passphrase_reader(f"Enter passphrase for key {key_id}: ")
    else:
        import getpass

        passphrase = getpass.getpass(f"Enter passphrase for key {key_id}: ")

    priv_key = load_encrypted_private_key(Path(private_key_path), passphrase)
    fields: Dict[str, Any] = {
        "assertion_version": "1.0",
        "challenge_id": challenge.challenge_id,
        "challenge_nonce": challenge.challenge_nonce,
        "approval_request_id": challenge.approval_request_id,
        "operation_id": challenge.operation_id,
        "operation_type": challenge.operation_type,
        "scope_hash": challenge.scope_hash,
        "principal_id": clean_pid,
        "principal_role": clean_role,
        "key_id": key_id,
        "authentication_method": "ed25519_tty_pkcs8",
        "user_verification": "tty_passphrase_verified" if enforce_tty else "key_passphrase_verified",
        "asserted_at": ref_now.isoformat(),
    }
    sig = priv_key.sign(assertion_signing_payload(fields))
    fields["human_assertion_signature"] = b64u_encode(sig)
    return HumanAuthAssertion.model_validate(fields)


def new_csprng_nonce() -> str:
    return secrets.token_hex(32)
