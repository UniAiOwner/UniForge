"""H6-A: Operator CLI implementation for `unigov keygen` and `unigov approve` (RISK-01).

Strictly enforces interactive TTY, rejects symlinks and in-repo key storage,
never accepts passphrases from CLI flags or environment variables, and preserves
UniGov as the sole governance authority.
"""

from __future__ import annotations

import getpass
import json
import sqlite3
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from unigov.auth_provider import (
    AUTHORIZED_HUMAN_APPROVER_ROLES,
    FORBIDDEN_MACHINE_ACTORS,
    AuthProviderError,
    TrustedKeyRegistry,
    authenticate_human_principal,
    create_key_record,
    generate_ed25519_keypair,
    public_key_fingerprint,
    require_interactive_tty,
    validate_secure_file_permissions,
)
from unigov.credential_issuer import TrustedCredentialIssuer
from unigov.governance_approvals import (
    create_approval_challenge,
    record_verified_human_decision,
)


class OperatorCliError(ValueError):
    """Raised when operator keygen or approval fails fail-closed security checks."""


def default_key_dir() -> Path:
    return Path.home() / ".config" / "unigov" / "founder_keys"


def default_registry_path() -> Path:
    return Path.home() / ".config" / "unigov" / "trusted_principals.json"


def _reject_symlink(path: Path, label: str) -> None:
    if path.is_symlink():
        raise OperatorCliError(f"Symlink rejected for {label}: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise OperatorCliError(f"Symlink parent rejected for {label}: {parent}")


def _reject_in_repo_path(path: Path) -> None:
    resolved = path.resolve()
    home = Path.home().resolve()
    for candidate in (resolved, *resolved.parents):
        git_marker = candidate / ".git"
        if git_marker.exists():
            # Ignore a non-repo stale ~/.git folder in $HOME if it has no HEAD file
            if candidate == home and git_marker.is_dir() and not (git_marker / "HEAD").is_file():
                continue
            raise OperatorCliError(
                f"Unsafe key storage inside Git repository rejected: {path}"
            )


def _extract_operation_bindings(operation_type: str, scope_json: str, scope_hash: str) -> Dict[str, Any]:
    scope = json.loads(scope_json) if scope_json else {}
    op_upper = operation_type.upper()
    if op_upper == "TASK_CLOSURE":
        task_id = str(scope.get("task_id", "")).strip()
        if not task_id:
            raise OperatorCliError("TASK_CLOSURE scope missing required 'task_id'.")
        return {
            "task_id": task_id,
            "task_scope_digest": str(scope.get("task_scope_digest") or scope_hash),
        }
    if op_upper == "SKILL_PROMOTION":
        return {
            "proposal_id": str(scope.get("proposal_id", "")).strip(),
            "candidate_digest": str(scope.get("candidate_digest", "")).strip(),
            "target_version": str(scope.get("target_version", "")).strip(),
        }
    return scope if isinstance(scope, dict) else {}


def run_operator_keygen(
    *,
    principal_id: str,
    principal_role: str,
    key_id: str,
    issuer_id: str,
    issuer_key_id: str,
    key_dir: Optional[Path] = None,
    registry_path: Optional[Path] = None,
    passphrase_reader: Optional[Callable[[str], str]] = None,
    enforce_tty: bool = True,
) -> Dict[str, Any]:
    """Generate encrypted Ed25519 principal + issuer keys outside repo and register public keys."""
    if enforce_tty:
        require_interactive_tty()

    clean_pid = (principal_id or "").strip()
    clean_role = (principal_role or "").strip().lower()
    clean_issuer = (issuer_id or "").strip()
    if not clean_pid or clean_pid.lower() in FORBIDDEN_MACHINE_ACTORS:
        raise OperatorCliError(f"Invalid or forbidden machine principal_id '{principal_id}'.")
    if clean_role not in AUTHORIZED_HUMAN_APPROVER_ROLES:
        raise OperatorCliError(f"Unauthorized principal_role '{principal_role}'.")
    if not clean_issuer or clean_issuer.lower() in FORBIDDEN_MACHINE_ACTORS:
        raise OperatorCliError(f"Invalid or forbidden machine issuer_id '{issuer_id}'.")

    target_key_dir = Path(key_dir) if key_dir else default_key_dir()
    target_registry = Path(registry_path) if registry_path else default_registry_path()
    _reject_symlink(target_key_dir, "key_dir")
    _reject_symlink(target_registry, "registry_path")
    _reject_in_repo_path(target_key_dir)

    p_key_path = target_key_dir / f"{key_id}.pk8"
    i_key_path = target_key_dir / f"{issuer_key_id}.pk8"
    _reject_symlink(p_key_path, "principal_key")
    _reject_symlink(i_key_path, "issuer_key")
    if p_key_path.exists() or i_key_path.exists():
        raise OperatorCliError(
            f"Existing key collision detected in {target_key_dir}; refusing to overwrite."
        )

    existing_records = []
    if target_registry.exists():
        reg = TrustedKeyRegistry(target_registry)
        data = reg._read_data()
        if key_id in data["keys"] or issuer_key_id in data["keys"]:
            raise OperatorCliError("Key ID already registered in trust registry; refusing overwrite.")
        from unigov.auth_provider import TrustedKeyRecord

        existing_records = [TrustedKeyRecord.model_validate(v) for v in data["keys"].values()]

    reader = passphrase_reader or getpass.getpass
    p_pass = reader(f"Enter new passphrase for principal key '{key_id}' (min 8 chars): ")
    if passphrase_reader is None:
        p_confirm = reader(f"Confirm passphrase for principal key '{key_id}': ")
        if p_pass != p_confirm:
            raise OperatorCliError("Principal passphrases did not match.")

    i_pass = reader(f"Enter new passphrase for issuer key '{issuer_key_id}' (min 8 chars): ")
    if passphrase_reader is None:
        i_confirm = reader(f"Confirm passphrase for issuer key '{issuer_key_id}': ")
        if i_pass != i_confirm:
            raise OperatorCliError("Issuer passphrases did not match.")

    _, p_pub = generate_ed25519_keypair(key_dir=target_key_dir, key_id=key_id, passphrase=p_pass)
    _, i_pub = generate_ed25519_keypair(key_dir=target_key_dir, key_id=issuer_key_id, passphrase=i_pass)

    p_rec = create_key_record(
        key_id=key_id,
        principal_id=clean_pid,
        principal_role=clean_role,
        issuer_id=clean_issuer,
        key_type="principal",
        public_key_bytes=p_pub,
    )
    i_rec = create_key_record(
        key_id=issuer_key_id,
        principal_id=clean_issuer,
        principal_role=clean_role,
        issuer_id=clean_issuer,
        key_type="issuer",
        public_key_bytes=i_pub,
    )
    TrustedKeyRegistry(target_registry).save_records([*existing_records, p_rec, i_rec])

    return {
        "principal_id": clean_pid,
        "principal_role": clean_role,
        "key_id": key_id,
        "principal_fingerprint_sha256": public_key_fingerprint(p_pub),
        "issuer_id": clean_issuer,
        "issuer_key_id": issuer_key_id,
        "issuer_fingerprint_sha256": public_key_fingerprint(i_pub),
        "key_dir": str(target_key_dir),
        "registry_path": str(target_registry),
    }


def run_operator_approve(
    *,
    approval_request_id: str,
    db_path: Path,
    key_id: str,
    issuer_id: str,
    issuer_key_id: str,
    key_dir: Optional[Path] = None,
    registry_path: Optional[Path] = None,
    reason: str = "",
    approved: bool = True,
    confirm_reader: Optional[Callable[[str], str]] = None,
    passphrase_reader: Optional[Callable[[str], str]] = None,
    enforce_tty: bool = True,
) -> Dict[str, Any]:
    """Interactively authenticate human operator and submit verified credential to UniGov."""
    if enforce_tty:
        require_interactive_tty()

    target_key_dir = Path(key_dir) if key_dir else default_key_dir()
    target_registry = Path(registry_path) if registry_path else default_registry_path()
    _reject_symlink(target_key_dir, "key_dir")
    _reject_symlink(target_registry, "registry_path")
    p_key_path = target_key_dir / f"{key_id}.pk8"
    i_key_path = target_key_dir / f"{issuer_key_id}.pk8"
    _reject_symlink(p_key_path, "principal_key")
    _reject_symlink(i_key_path, "issuer_key")
    validate_secure_file_permissions(p_key_path, allow_group_read=False)
    validate_secure_file_permissions(i_key_path, allow_group_read=False)
    validate_secure_file_permissions(target_registry, allow_group_read=True)

    if not db_path.exists():
        raise OperatorCliError(f"UniGov database not found: {db_path}")

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
            (approval_request_id,),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        raise OperatorCliError(f"Approval request '{approval_request_id}' not found.")
    if row["human_status"] != "PENDING_APPROVAL":
        raise OperatorCliError(
            f"Approval '{approval_request_id}' is '{row['human_status']}', not 'PENDING_APPROVAL'."
        )

    reg = TrustedKeyRegistry(target_registry)
    p_rec = reg.get_active_key(key_id=key_id, expected_key_type="principal")
    bindings = _extract_operation_bindings(
        row["operation_type"], row["scope_json"], row["scope_hash"]
    )
    scope_dict = json.loads(row["scope_json"])

    prompt_fn = confirm_reader or input
    action_word = "APPROVE" if approved else "REJECT"
    answer = prompt_fn(
        f"Confirm {action_word} for {row['approval_request_id']} ({row['operation_id']}, scope={row['scope_hash'][:16]}...) [yes/NO]: "
    )
    if answer.strip().lower() != "yes":
        raise OperatorCliError("Operator cancelled interactive approval.")

    challenge = create_approval_challenge(
        db_path,
        approval_request_id=row["approval_request_id"],
        operation_bindings=bindings,
    )
    assertion = authenticate_human_principal(
        challenge=challenge,
        principal_id=p_rec.principal_id,
        principal_role=p_rec.principal_role,
        key_id=key_id,
        private_key_path=p_key_path,
        passphrase_reader=passphrase_reader,
        enforce_tty=enforce_tty,
    )
    issuer = TrustedCredentialIssuer(
        issuer_id=issuer_id,
        issuer_key_id=issuer_key_id,
        issuer_private_key_path=i_key_path,
        registry_path=target_registry,
    )
    cred = issuer.issue_credential(
        challenge=challenge,
        assertion=assertion,
        passphrase_reader=passphrase_reader,
        enforce_tty=enforce_tty,
    )
    updated = record_verified_human_decision(
        db_path,
        registry_path=target_registry,
        credential=cred,
        approved=approved,
        reason=reason or f"Interactive operator {action_word.lower()}",
        expected_scope=scope_dict,
        expected_bindings=bindings,
    )
    return {
        "approval_request_id": updated["approval_request_id"],
        "operation_id": updated["operation_id"],
        "human_status": updated["human_status"],
        "credential_id": updated["credential_id"],
        "key_id": updated["key_id"],
        "decided_at": updated["decided_at"],
    }
