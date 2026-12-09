"""
UV-C4 Restricted Key Provider & Sanitized Attestation Audit Logger.
"""

from __future__ import annotations

import os
import re
import stat
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

_PRIVATE_PEM_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.DOTALL,
)


class KeyStorageError(RuntimeError):
    """Raised fail-closed when private key storage violates POSIX/access invariants."""


def sanitize_audit_text(text: str) -> str:
    """Redact any PEM private-key blocks from logs or diagnostic strings."""
    return _PRIVATE_PEM_RE.sub("[REDACTED_PRIVATE_KEY]", text)


class AttestationAuditLogger:
    """In-memory + optional file-backed sanitized audit & telemetry sink."""

    def __init__(self) -> None:
        self.events: List[Dict[str, Any]] = []
        self.metrics: Counter[str] = Counter()

    def record(
        self,
        event_type: str,
        *,
        key_id: str = "",
        signer_id: str = "",
        attestation_id: str = "",
        outcome: str = "INFO",
        details: str = "",
    ) -> Dict[str, Any]:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "key_id": key_id,
            "signer_id": signer_id,
            "attestation_id": attestation_id,
            "outcome": outcome,
            "details": sanitize_audit_text(details)[:400],
        }
        self.events.append(entry)
        self.metrics[f"{event_type}:{outcome}"] += 1
        return entry


class RestrictedFileKeyProvider:
    """
    Fail-closed file-based Ed25519 private key provider enforcing POSIX
    permissions (`0o700` dir / `0o600` file) and rejecting non-POSIX mounts.
    """

    def __init__(self, key_path: Path | str) -> None:
        # Preserve raw path without resolving symlinks so symlinked key files are rejected.
        self.key_path = Path(os.path.abspath(str(key_path)))

    @staticmethod
    def _assert_stat_safe(st: os.stat_result, raw_str: str, *, is_dir: bool = False) -> None:
        if stat.S_ISLNK(st.st_mode):
            raise KeyStorageError(f"Symlink rejected for private key storage: {raw_str}")
        if not is_dir and not stat.S_ISREG(st.st_mode):
            raise KeyStorageError(f"Private key path is not a regular file: {raw_str}")
        if not is_dir and st.st_nlink > 1:
            raise KeyStorageError(
                f"Hardlinked private key rejected (st_nlink={st.st_nlink}): {raw_str}"
            )
        mode = stat.S_IMODE(st.st_mode)
        if mode & 0o077:
            kind = "directory" if is_dir else "file"
            raise KeyStorageError(
                f"Insecure permissions ({oct(mode)}) on private key {kind} '{raw_str}'; group/other access forbidden."
            )
        if hasattr(os, "geteuid") and st.st_uid != os.geteuid():
            raise KeyStorageError(f"Private key path '{raw_str}' is not owned by current user.")

    @classmethod
    def _assert_posix_safe(cls, path: Path, *, is_dir: bool = False) -> None:
        raw_str = str(path)
        resolved_str = str(path.resolve())
        if raw_str.startswith("/media/") or resolved_str.startswith("/media/"):
            raise KeyStorageError(
                f"Non-POSIX /media/ mount rejected for private key storage: {raw_str}"
            )
        if path.is_symlink():
            raise KeyStorageError(f"Symlink rejected for private key storage: {raw_str}")
        if not path.exists():
            raise KeyStorageError(f"Key storage path does not exist: {raw_str}")
        st = os.lstat(path)
        cls._assert_stat_safe(st, raw_str, is_dir=is_dir)

    @classmethod
    def generate_keypair(cls) -> Tuple[Ed25519PrivateKey, str]:
        """Generate an Ed25519 keypair using OS CSPRNG; returns `(private_key, public_key_pem)`."""
        priv = Ed25519PrivateKey.generate()
        pub_pem = (
            priv.public_key()
            .public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            .decode("ascii")
        )
        return priv, pub_pem

    def store_private_key(self, private_key: Ed25519PrivateKey) -> None:
        parent = self.key_path.parent
        if str(parent).startswith("/media/"):
            raise KeyStorageError(f"Non-POSIX /media/ mount rejected: {parent}")
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(parent, 0o700)
        self._assert_posix_safe(parent, is_dir=True)

        pem_bytes = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        tmp_path = parent / f".{self.key_path.name}.tmp.{os.getpid()}"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(tmp_path), flags, 0o600)
        try:
            os.write(fd, pem_bytes)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.chmod(tmp_path, 0o600)
        os.replace(str(tmp_path), str(self.key_path))
        os.chmod(self.key_path, 0o600)

    def load_private_key(self) -> Ed25519PrivateKey:
        self._assert_posix_safe(self.key_path.parent, is_dir=True)
        self._assert_posix_safe(self.key_path, is_dir=False)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(str(self.key_path), flags)
        except OSError as exc:
            raise KeyStorageError(
                f"Failed opening Ed25519 private key '{self.key_path}': {type(exc).__name__}"
            ) from exc
        try:
            st = os.fstat(fd)
            self._assert_stat_safe(st, str(self.key_path), is_dir=False)
            chunks: list[bytes] = []
            while True:
                chunk = os.read(fd, 8192)
                if not chunk:
                    break
                chunks.append(chunk)
            raw = b"".join(chunks)
        finally:
            os.close(fd)
        try:
            key = serialization.load_pem_private_key(raw, password=None)
        except Exception as exc:
            raise KeyStorageError(
                f"Failed loading Ed25519 private key from '{self.key_path}': {type(exc).__name__}"
            ) from exc
        if not isinstance(key, Ed25519PrivateKey):
            raise KeyStorageError("Loaded key is not an Ed25519PrivateKey.")
        return key
