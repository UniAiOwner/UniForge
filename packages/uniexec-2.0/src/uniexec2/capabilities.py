"""Host-side, signed, task-scoped capability grants.

The signing key must remain in the trusted host process. Tokens are authorization
claims for host brokers; they are not secrets to expose to the workload.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from dataclasses import dataclass, replace
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

from uniexec2.models import ExecutionRequest
from uniexec2.policy import PolicyDecision


class CapabilityError(ValueError):
    """Raised when a capability grant cannot be safely issued or verified."""


class SQLiteRevocationStore:
    """Durable SQLite-backed grant revocation registry."""

    def __init__(self, database_path: Path | str) -> None:
        self._path = Path(database_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._connection = sqlite3.connect(str(self._path), check_same_thread=False)
        if os.name == "posix":
            os.chmod(self._path, 0o600)
        with self._connection:
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA synchronous=FULL")
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS revoked_grants (
                    grant_id TEXT PRIMARY KEY,
                    revoked_at INTEGER NOT NULL
                )
                """
            )

    def revoke(self, grant_id: str) -> None:
        with self._lock, self._connection:
            self._connection.execute(
                "INSERT OR IGNORE INTO revoked_grants (grant_id, revoked_at) VALUES (?, ?)",
                (grant_id, int(time.time())),
            )

    def is_revoked(self, grant_id: str) -> bool:
        with self._lock:
            row = self._connection.execute(
                "SELECT 1 FROM revoked_grants WHERE grant_id = ?",
                (grant_id,),
            ).fetchone()
            return row is not None

    def close(self) -> None:
        with self._lock:
            self._connection.close()


@dataclass(frozen=True, slots=True)
class CapabilityGrant:
    grant_id: str
    issuer_id: str
    actor_id: str
    task_id: str
    capability: str
    scope: str
    policy_version: str
    decision_id: str
    issued_at: int
    expires_at: int
    nonce: str
    signature: str

    def _payload(self) -> dict[str, Any]:
        return {
            "grant_id": self.grant_id,
            "issuer_id": self.issuer_id,
            "actor_id": self.actor_id,
            "task_id": self.task_id,
            "capability": self.capability,
            "scope": self.scope,
            "policy_version": self.policy_version,
            "decision_id": self.decision_id,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "nonce": self.nonce,
        }

    def to_json(self) -> str:
        document = self._payload()
        document["signature"] = self.signature
        return json.dumps(document, sort_keys=True, separators=(",", ":"))


class CapabilityAuthority:
    """Issues and verifies HMAC-signed grants using a host-held secret key."""

    _FIELDS = frozenset({
        "grant_id",
        "issuer_id",
        "actor_id",
        "task_id",
        "capability",
        "scope",
        "policy_version",
        "decision_id",
        "issued_at",
        "expires_at",
        "nonce",
        "signature",
    })

    def __init__(
        self,
        secret_key: bytes,
        issuer_id: str,
        max_ttl_seconds: int = 300,
        revocation_store: SQLiteRevocationStore | None = None,
    ) -> None:
        if not isinstance(secret_key, bytes) or len(secret_key) < 32:
            raise ValueError("capability signing key must contain at least 32 bytes")
        if not isinstance(issuer_id, str) or not issuer_id.strip():
            raise ValueError("issuer_id must be a non-empty string")
        if (
            not isinstance(max_ttl_seconds, int)
            or isinstance(max_ttl_seconds, bool)
            or max_ttl_seconds <= 0
        ):
            raise ValueError("max_ttl_seconds must be a positive integer")
        self._secret_key = secret_key
        self.issuer_id = issuer_id
        self.max_ttl_seconds = max_ttl_seconds
        self._revoked_grants: set[str] = set()
        self._revocation_lock = Lock()
        self._revocation_store = revocation_store

    @staticmethod
    def _canonical(payload: dict[str, Any]) -> bytes:
        return json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        ).encode("utf-8")

    def _sign(self, payload: dict[str, Any]) -> str:
        return hmac.new(
            self._secret_key,
            self._canonical(payload),
            hashlib.sha256,
        ).hexdigest()

    def issue(
        self,
        request: ExecutionRequest,
        decision: PolicyDecision,
        scope_by_capability: dict[str, str],
        ttl_seconds: int = 30,
        now: int | None = None,
    ) -> tuple[CapabilityGrant, ...]:
        if not decision.allowed:
            raise CapabilityError("capabilities require an ALLOW policy decision")
        if decision.actor_id != request.actor_id or decision.task_id != request.task_id:
            raise CapabilityError("policy decision actor/task binding does not match request")
        if (
            not isinstance(request.actor_id, str)
            or not request.actor_id.strip()
            or not isinstance(request.task_id, str)
            or not request.task_id.strip()
        ):
            raise CapabilityError("request actor and task identities must be non-empty")
        granted = decision.granted_capabilities
        if not isinstance(granted, frozenset) or not granted:
            if granted == frozenset():
                return ()
            raise CapabilityError("policy decision contains invalid capability claims")
        if not granted.issubset(request.requested_capabilities):
            raise CapabilityError("policy decision grants a capability not requested")
        if not isinstance(scope_by_capability, dict) or set(scope_by_capability) != set(granted):
            raise CapabilityError("an explicit scope is required for every granted capability")
        for capability, scope in scope_by_capability.items():
            if (
                not isinstance(capability, str)
                or not capability
                or not isinstance(scope, str)
                or not scope.strip()
                or len(scope) > 1024
            ):
                raise CapabilityError(
                    "capability scopes must be non-empty strings of at most 1024 chars"
                )
        if (
            not isinstance(ttl_seconds, int)
            or isinstance(ttl_seconds, bool)
            or ttl_seconds <= 0
            or ttl_seconds > self.max_ttl_seconds
        ):
            raise CapabilityError("grant TTL is outside the configured maximum")
        issued_at = int(time.time()) if now is None else now
        if not isinstance(issued_at, int) or isinstance(issued_at, bool) or issued_at < 0:
            raise CapabilityError("grant issue time must be a non-negative integer")
        if not decision.policy_version or not decision.decision_id:
            raise CapabilityError("policy decision identity is incomplete")

        grants: list[CapabilityGrant] = []
        for capability in sorted(granted):
            grant = CapabilityGrant(
                grant_id=str(uuid4()),
                issuer_id=self.issuer_id,
                actor_id=request.actor_id,
                task_id=request.task_id,
                capability=capability,
                scope=scope_by_capability[capability],
                policy_version=decision.policy_version,
                decision_id=decision.decision_id,
                issued_at=issued_at,
                expires_at=issued_at + ttl_seconds,
                nonce=secrets.token_hex(16),
                signature="",
            )
            signed = replace(grant, signature=self._sign(grant._payload()))
            grants.append(signed)
        return tuple(grants)

    def revoke(self, grant_id: str) -> None:
        if not isinstance(grant_id, str) or not grant_id:
            raise CapabilityError("grant_id must be a non-empty string")
        with self._revocation_lock:
            self._revoked_grants.add(grant_id)
            if self._revocation_store is not None:
                self._revocation_store.revoke(grant_id)

    @staticmethod
    def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise CapabilityError("duplicate token field")
            result[key] = value
        return result

    def verify(
        self,
        token: str,
        *,
        actor_id: str,
        task_id: str,
        capability: str,
        scope: str,
        now: int | None = None,
    ) -> CapabilityGrant:
        if not isinstance(token, str) or len(token) > 16_384:
            raise CapabilityError("invalid capability token")
        try:
            document = json.loads(token, object_pairs_hook=self._reject_duplicate_keys)
        except (json.JSONDecodeError, TypeError) as exc:
            raise CapabilityError("invalid capability token encoding") from exc
        if not isinstance(document, dict) or set(document) != self._FIELDS:
            raise CapabilityError("capability token fields are invalid")
        string_fields = (
            "grant_id",
            "issuer_id",
            "actor_id",
            "task_id",
            "capability",
            "scope",
            "policy_version",
            "decision_id",
            "nonce",
            "signature",
        )
        if any(not isinstance(document[name], str) or not document[name] for name in string_fields):
            raise CapabilityError("capability token contains invalid text claims")
        for name in ("issued_at", "expires_at"):
            if not isinstance(document[name], int) or isinstance(document[name], bool):
                raise CapabilityError("capability token contains invalid time claims")
        signature = document["signature"]
        if len(signature) != 64:
            raise CapabilityError("capability token signature has invalid length")
        payload = {key: value for key, value in document.items() if key != "signature"}
        expected_signature = self._sign(payload)
        if not hmac.compare_digest(signature, expected_signature):
            raise CapabilityError("capability token signature verification failed")
        if document["issuer_id"] != self.issuer_id:
            raise CapabilityError("capability token issuer mismatch")
        issued_at = document["issued_at"]
        expires_at = document["expires_at"]
        current_time = int(time.time()) if now is None else now
        if not isinstance(current_time, int) or isinstance(current_time, bool):
            raise CapabilityError("verification time must be an integer")
        if issued_at < 0 or expires_at <= issued_at:
            raise CapabilityError("capability token validity interval is invalid")
        if expires_at - issued_at > self.max_ttl_seconds:
            raise CapabilityError("capability token exceeds maximum lifetime")
        if current_time < 0 or issued_at > current_time + 5 or current_time >= expires_at:
            raise CapabilityError("capability token is not currently valid")
        with self._revocation_lock:
            is_revoked = document["grant_id"] in self._revoked_grants or (
                self._revocation_store is not None
                and self._revocation_store.is_revoked(document["grant_id"])
            )
            if is_revoked:
                raise CapabilityError("capability token has been revoked")
        expected = {
            "actor_id": actor_id,
            "task_id": task_id,
            "capability": capability,
            "scope": scope,
        }
        if any(document[key] != value for key, value in expected.items()):
            raise CapabilityError("capability token subject or scope mismatch")

        return CapabilityGrant(
            grant_id=document["grant_id"],
            issuer_id=document["issuer_id"],
            actor_id=document["actor_id"],
            task_id=document["task_id"],
            capability=document["capability"],
            scope=document["scope"],
            policy_version=document["policy_version"],
            decision_id=document["decision_id"],
            issued_at=issued_at,
            expires_at=expires_at,
            nonce=document["nonce"],
            signature=signature,
        )
