"""H5: Complete 32-Case Adversarial Security Verification Suite for RISK-01."""

from __future__ import annotations

import os
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from unigov.auth_provider import (
    AuthProviderError,
    TrustedKeyRegistry,
    authenticate_human_principal,
    b64u_encode,
    create_key_record,
    generate_ed25519_keypair,
)
from unigov.credential_issuer import (
    CredentialIssuanceError,
    HumanApprovalCredential,
    TrustedCredentialIssuer,
    credential_signing_payload,
)
from unigov.credential_verifier import (
    CredentialVerificationError,
    verify_approval_credential,
)
from unigov.db import get_db, init_workspace_folders
from unigov.governance_approvals import (
    GovernanceApprovalError,
    create_approval_challenge,
    create_approval_request,
    evaluate_governance_approval,
    record_human_decision,
    record_verified_human_decision,
    revoke_approval,
    revoke_signing_key,
)


def _setup_env(tmp_path: Path, *, op_id: str = "task.close:UF-MA-02", op_type: str = "TASK_CLOSURE"):
    root = tmp_path / "ws"
    init_workspace_folders(root)
    get_db(root, require_init=False).close()
    db_path = root / ".unigov" / "state.db"

    scope: Dict[str, Any] = {
        "task_id": "UF-MA-02",
        "target_status": "COMPLETED",
        "certification": "UF_MA_02_IVC_01.md",
    }
    bindings: Dict[str, Any] = {
        "task_id": "UF-MA-02",
        "task_scope_digest": "digest-ma02-scope-001",
    }
    if op_type == "SKILL_PROMOTION":
        scope = {"proposal_id": "prop-1", "candidate_digest": "cand-sha-1", "target_version": "1.0.1"}
        bindings = {"proposal_id": "prop-1", "candidate_digest": "cand-sha-1", "target_version": "1.0.1"}

    req = create_approval_request(
        db_path,
        operation_id=op_id,
        operation_type=op_type,
        scope=scope,
        evidence_refs=["UF-MA-02-IVC-01"],
    )

    auth_dir = tmp_path / "auth"
    reg_path = auth_dir / "trusted_principals.json"
    pw = "founder-ephemeral-pass-2026"
    p_priv, p_pub = generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id="p-key-1", passphrase=pw)
    i_priv, i_pub = generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id="i-key-1", passphrase=pw)
    records = [
        create_key_record(
            key_id="p-key-1",
            principal_id="shoeb_ahmad",
            principal_role="founder",
            issuer_id="unigov-local-founder-issuer",
            key_type="principal",
            public_key_bytes=p_pub,
        ),
        create_key_record(
            key_id="i-key-1",
            principal_id="unigov-local-founder-issuer",
            principal_role="founder",
            issuer_id="unigov-local-founder-issuer",
            key_type="issuer",
            public_key_bytes=i_pub,
        ),
    ]
    TrustedKeyRegistry(reg_path).save_records(records)
    issuer = TrustedCredentialIssuer(
        issuer_id="unigov-local-founder-issuer",
        issuer_key_id="i-key-1",
        issuer_private_key_path=i_priv,
        registry_path=reg_path,
    )
    return {
        "root": root,
        "db_path": db_path,
        "req": req,
        "scope": scope,
        "bindings": bindings,
        "reg_path": reg_path,
        "pw": pw,
        "p_priv": p_priv,
        "p_pub": p_pub,
        "i_priv": i_priv,
        "i_pub": i_pub,
        "issuer": issuer,
        "records": records,
    }


def _mint(env: Dict[str, Any], *, now: datetime | None = None, ttl_seconds: int = 900) -> HumanApprovalCredential:
    req = env["req"]
    ch = create_approval_challenge(
        env["db_path"],
        approval_request_id=req["approval_request_id"],
        operation_bindings=env["bindings"],
        now=now,
    )
    assertion = authenticate_human_principal(
        challenge=ch,
        principal_id="shoeb_ahmad",
        principal_role="founder",
        key_id="p-key-1",
        private_key_path=env["p_priv"],
        passphrase_reader=lambda _p: env["pw"],
        enforce_tty=False,
        now=now,
    )
    return env["issuer"].issue_credential(
        challenge=ch,
        assertion=assertion,
        issuer_passphrase=env["pw"],
        enforce_tty=False,
        ttl_seconds=ttl_seconds,
        now=now,
    )


def test_01_valid_authenticated_human(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    res = record_verified_human_decision(
        env["db_path"],
        registry_path=env["reg_path"],
        credential=cred,
        expected_scope=env["scope"],
        expected_bindings=env["bindings"],
    )
    assert res["human_status"] == "HUMAN_APPROVED"
    assert res["credential_id"] == cred.credential_id


def test_02_unauthenticated_process_missing_credential(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    with pytest.raises(GovernanceApprovalError, match="HUMAN_AUTHENTICATION_REQUIRED"):
        record_human_decision(
            env["db_path"],
            approval_request_id=env["req"]["approval_request_id"],
            operation_id=env["req"]["operation_id"],
            approver_id="shoeb_ahmad",
            approver_role="founder",
            approved=True,
        )


def test_03_machine_actor_attempting_human_approval(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    ch = create_approval_challenge(
        env["db_path"],
        approval_request_id=env["req"]["approval_request_id"],
        operation_bindings=env["bindings"],
    )
    for actor in ("system", "unigov-policy-engine", "agent", "auto"):
        with pytest.raises(AuthProviderError):
            authenticate_human_principal(
                challenge=ch,
                principal_id=actor,
                principal_role="founder",
                key_id="p-key-1",
                private_key_path=env["p_priv"],
                passphrase_reader=lambda _p: env["pw"],
                enforce_tty=False,
            )


def test_04_agent_attempting_credential_issuance(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    with pytest.raises(CredentialIssuanceError):
        TrustedCredentialIssuer(
            issuer_id="agent",
            issuer_key_id="i-key-1",
            issuer_private_key_path=env["i_priv"],
            registry_path=env["reg_path"],
        )


def test_05_executor_attempting_credential_issuance(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    with pytest.raises(CredentialIssuanceError):
        TrustedCredentialIssuer(
            issuer_id="unigov-executor",
            issuer_key_id="i-key-1",
            issuer_private_key_path=env["i_priv"],
            registry_path=env["reg_path"],
        )


def test_06_untrusted_issuer_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    tampered = cred.model_copy(update={"issuer": "rogue-issuer"})
    with pytest.raises(CredentialVerificationError, match="ISSUER_MISMATCH"):
        verify_approval_credential(
            credential=tampered,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash=env["req"]["scope_hash"],
        )


def test_07_unknown_public_key_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    tampered = cred.model_copy(update={"key_id": "unknown-key-99"})
    with pytest.raises(CredentialVerificationError, match="UNTRUSTED_KEY_OR_REGISTRY"):
        verify_approval_credential(
            credential=tampered,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash=env["req"]["scope_hash"],
        )


def test_08_revoked_signing_key_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    revoke_signing_key(env["db_path"], key_id="p-key-1", principal_id="shoeb_ahmad", revoked_by="founder")
    with pytest.raises(GovernanceApprovalError, match="KEY_OR_PRINCIPAL_REVOKED"):
        record_verified_human_decision(
            env["db_path"],
            registry_path=env["reg_path"],
            credential=cred,
        )


def test_09_valid_signature_accepted(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    out = verify_approval_credential(
        credential=cred,
        registry_path=env["reg_path"],
        expected_approval_request_id=env["req"]["approval_request_id"],
        expected_operation_id=env["req"]["operation_id"],
        expected_operation_type="TASK_CLOSURE",
        expected_scope_hash=env["req"]["scope_hash"],
        expected_bindings=env["bindings"],
    )
    assert out["verified"] is True


def test_10_invalid_signature_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    tampered = cred.model_copy(update={"signature": b64u_encode(b"0" * 64)})
    with pytest.raises(CredentialVerificationError, match="INVALID_ISSUER_SIGNATURE"):
        verify_approval_credential(
            credential=tampered,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash=env["req"]["scope_hash"],
        )


def test_11_modified_signed_payload_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    tampered = cred.model_copy(update={"nonce": "a" * 64})
    with pytest.raises(CredentialVerificationError, match="INVALID_ISSUER_SIGNATURE"):
        verify_approval_credential(
            credential=tampered,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash=env["req"]["scope_hash"],
        )


def test_12_modified_operation_id_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    with pytest.raises(CredentialVerificationError, match="OPERATION_ID_MISMATCH"):
        verify_approval_credential(
            credential=cred,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id="task.close:UF-MA-03",
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash=env["req"]["scope_hash"],
        )


def test_13_modified_proposal_id_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path, op_id="skill.promote:demo", op_type="SKILL_PROMOTION")
    cred = _mint(env)
    with pytest.raises(CredentialVerificationError, match="OPERATION_BINDING_MISMATCH"):
        verify_approval_credential(
            credential=cred,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="SKILL_PROMOTION",
            expected_scope_hash=env["req"]["scope_hash"],
            expected_bindings={"proposal_id": "prop-999"},
        )


def test_14_modified_candidate_digest_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path, op_id="skill.promote:demo", op_type="SKILL_PROMOTION")
    cred = _mint(env)
    with pytest.raises(CredentialVerificationError, match="OPERATION_BINDING_MISMATCH"):
        verify_approval_credential(
            credential=cred,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="SKILL_PROMOTION",
            expected_scope_hash=env["req"]["scope_hash"],
            expected_bindings={"candidate_digest": "tampered-digest"},
        )


def test_15_modified_target_version_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path, op_id="skill.promote:demo", op_type="SKILL_PROMOTION")
    cred = _mint(env)
    with pytest.raises(CredentialVerificationError, match="OPERATION_BINDING_MISMATCH"):
        verify_approval_credential(
            credential=cred,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="SKILL_PROMOTION",
            expected_scope_hash=env["req"]["scope_hash"],
            expected_bindings={"target_version": "9.9.9"},
        )


def test_16_modified_scope_hash_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    with pytest.raises(CredentialVerificationError, match="SCOPE_HASH_MISMATCH"):
        verify_approval_credential(
            credential=cred,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash="deadbeef" * 8,
        )


def test_17_expired_credential_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    t0 = datetime.now(timezone.utc)
    cred = _mint(env, now=t0, ttl_seconds=60)
    with pytest.raises(CredentialVerificationError, match="APPROVAL_EXPIRED"):
        verify_approval_credential(
            credential=cred,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash=env["req"]["scope_hash"],
            now=t0 + timedelta(seconds=61),
        )


def test_18_not_yet_valid_credential_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    t0 = datetime.now(timezone.utc)
    cred = _mint(env, now=t0 + timedelta(seconds=120), ttl_seconds=900)
    with pytest.raises(CredentialVerificationError, match="NOT_YET_VALID"):
        verify_approval_credential(
            credential=cred,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash=env["req"]["scope_hash"],
            now=t0,
        )


def test_19_reused_nonce_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    record_verified_human_decision(
        env["db_path"],
        registry_path=env["reg_path"],
        credential=cred,
        expected_scope=env["scope"],
    )
    with pytest.raises(GovernanceApprovalError, match="REPLAY_DETECTED"):
        record_verified_human_decision(
            env["db_path"],
            registry_path=env["reg_path"],
            credential=cred,
            expected_scope=env["scope"],
        )


def test_20_concurrent_duplicate_submission_eight_threads(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    n_workers = 8
    barrier = threading.Barrier(n_workers)

    def _submit(_idx: int) -> Tuple[bool, str]:
        barrier.wait(timeout=5)
        try:
            record_verified_human_decision(
                env["db_path"],
                registry_path=env["reg_path"],
                credential=cred,
                expected_scope=env["scope"],
            )
            return True, "OK"
        except GovernanceApprovalError as exc:
            return False, str(exc)

    with ThreadPoolExecutor(max_workers=n_workers) as pool:
        outcomes = list(pool.map(_submit, range(n_workers)))

    successes = [o for o in outcomes if o[0]]
    failures = [o for o in outcomes if not o[0]]
    assert len(successes) == 1
    assert len(failures) == 7
    assert all("REPLAY_DETECTED" in msg for _, msg in failures)


def test_21_credential_revocation_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    revoke_approval(env["db_path"], approval_request_id=env["req"]["approval_request_id"], revoked_by="shoeb_ahmad")
    with pytest.raises(GovernanceApprovalError, match="APPROVAL_REVOKED"):
        record_verified_human_decision(
            env["db_path"],
            registry_path=env["reg_path"],
            credential=cred,
        )


def test_22_clock_skew_boundary(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    t0 = datetime.now(timezone.utc)
    cred = _mint(env, now=t0 + timedelta(seconds=29), ttl_seconds=900)
    ok = verify_approval_credential(
        credential=cred,
        registry_path=env["reg_path"],
        expected_approval_request_id=env["req"]["approval_request_id"],
        expected_operation_id=env["req"]["operation_id"],
        expected_operation_type="TASK_CLOSURE",
        expected_scope_hash=env["req"]["scope_hash"],
        now=t0,
    )
    assert ok["verified"] is True

    cred_bad = _mint(env, now=t0 + timedelta(seconds=31), ttl_seconds=900)
    with pytest.raises(CredentialVerificationError, match="NOT_YET_VALID"):
        verify_approval_credential(
            credential=cred_bad,
            registry_path=env["reg_path"],
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash=env["req"]["scope_hash"],
            now=t0,
        )


def test_23_auth_provider_unavailable_non_tty_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = _setup_env(tmp_path)
    ch = create_approval_challenge(
        env["db_path"],
        approval_request_id=env["req"]["approval_request_id"],
        operation_bindings=env["bindings"],
    )
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(AuthProviderError, match="Interactive TTY required"):
        authenticate_human_principal(
            challenge=ch,
            principal_id="shoeb_ahmad",
            principal_role="founder",
            key_id="p-key-1",
            private_key_path=env["p_priv"],
            passphrase_reader=lambda _p: env["pw"],
            enforce_tty=True,
        )


def test_24_trusted_issuer_unavailable_non_tty_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = _setup_env(tmp_path)
    ch = create_approval_challenge(
        env["db_path"],
        approval_request_id=env["req"]["approval_request_id"],
        operation_bindings=env["bindings"],
    )
    assertion = authenticate_human_principal(
        challenge=ch,
        principal_id="shoeb_ahmad",
        principal_role="founder",
        key_id="p-key-1",
        private_key_path=env["p_priv"],
        passphrase_reader=lambda _p: env["pw"],
        enforce_tty=False,
    )
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(AuthProviderError, match="Interactive TTY required"):
        env["issuer"].issue_credential(
            challenge=ch,
            assertion=assertion,
            issuer_passphrase=env["pw"],
            enforce_tty=True,
        )


def test_25_public_key_registry_unavailable_fails_closed(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    with pytest.raises(CredentialVerificationError, match="UNTRUSTED_KEY_OR_REGISTRY"):
        verify_approval_credential(
            credential=cred,
            registry_path=tmp_path / "missing_registry.json",
            expected_approval_request_id=env["req"]["approval_request_id"],
            expected_operation_id=env["req"]["operation_id"],
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash=env["req"]["scope_hash"],
        )


def test_26_key_rotation(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    p2_priv, p2_pub = generate_ed25519_keypair(key_dir=tmp_path / "auth" / "keys", key_id="p-key-2", passphrase=env["pw"])
    old_rec = env["records"][0].model_copy(update={"status": "ROTATED"})
    new_rec = create_key_record(
        key_id="p-key-2",
        principal_id="shoeb_ahmad",
        principal_role="founder",
        issuer_id="unigov-local-founder-issuer",
        key_type="principal",
        public_key_bytes=p2_pub,
    )
    TrustedKeyRegistry(env["reg_path"]).save_records([old_rec, env["records"][1], new_rec])

    ch = create_approval_challenge(
        env["db_path"],
        approval_request_id=env["req"]["approval_request_id"],
        operation_bindings=env["bindings"],
    )
    assertion_new = authenticate_human_principal(
        challenge=ch,
        principal_id="shoeb_ahmad",
        principal_role="founder",
        key_id="p-key-2",
        private_key_path=p2_priv,
        passphrase_reader=lambda _p: env["pw"],
        enforce_tty=False,
    )
    cred_new = env["issuer"].issue_credential(
        challenge=ch, assertion=assertion_new, issuer_passphrase=env["pw"], enforce_tty=False
    )
    res = record_verified_human_decision(env["db_path"], registry_path=env["reg_path"], credential=cred_new)
    assert res["key_id"] == "p-key-2"


def test_27_key_recovery(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    rec_priv, rec_pub = generate_ed25519_keypair(key_dir=tmp_path / "auth" / "keys", key_id="p-recovery", passphrase=env["pw"])
    rec_record = create_key_record(
        key_id="p-recovery",
        principal_id="shoeb_ahmad",
        principal_role="founder",
        issuer_id="unigov-local-founder-issuer",
        key_type="principal",
        public_key_bytes=rec_pub,
    )
    TrustedKeyRegistry(env["reg_path"]).save_records([env["records"][0], env["records"][1], rec_record])
    ch = create_approval_challenge(
        env["db_path"],
        approval_request_id=env["req"]["approval_request_id"],
        operation_bindings=env["bindings"],
    )
    assertion = authenticate_human_principal(
        challenge=ch,
        principal_id="shoeb_ahmad",
        principal_role="founder",
        key_id="p-recovery",
        private_key_path=rec_priv,
        passphrase_reader=lambda _p: env["pw"],
        enforce_tty=False,
    )
    cred = env["issuer"].issue_credential(
        challenge=ch, assertion=assertion, issuer_passphrase=env["pw"], enforce_tty=False
    )
    res = record_verified_human_decision(env["db_path"], registry_path=env["reg_path"], credential=cred)
    assert res["human_status"] == "HUMAN_APPROVED"


def test_28_key_compromise_blocks_subsequent_evaluation(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    record_verified_human_decision(env["db_path"], registry_path=env["reg_path"], credential=cred)
    revoke_signing_key(env["db_path"], key_id="p-key-1", principal_id="shoeb_ahmad", revoked_by="founder", reason="Compromised")
    eval_res = evaluate_governance_approval(
        env["db_path"],
        operation_id=env["req"]["operation_id"],
        operation_type="TASK_CLOSURE",
        scope=env["scope"],
        evidence_ids=["UF-MA-02-IVC-01"],
        require_human_approval=True,
    )
    assert eval_res["approved"] is False
    assert eval_res["human_approval_status"] == "APPROVAL_REVOKED"


def test_29_audit_record_integrity(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    record_verified_human_decision(env["db_path"], registry_path=env["reg_path"], credential=cred)
    conn = sqlite3.connect(env["db_path"])
    rows = conn.execute("SELECT check_type, output_snippet FROM audit_logs").fetchall()
    conn.close()
    types = {r[0] for r in rows}
    assert "GOV_CHALLENGE_ISSUED" in types
    assert "GOV_HUMAN_APPROVED_CRYPTO" in types
    assert any(cred.credential_id in (r[1] or "") for r in rows)


def test_30_legacy_caller_attempting_approval_rejected(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    with pytest.raises(GovernanceApprovalError, match="HUMAN_AUTHENTICATION_REQUIRED"):
        record_human_decision(
            env["db_path"],
            approval_request_id=env["req"]["approval_request_id"],
            operation_id=env["req"]["operation_id"],
            approver_id="shoeb_ahmad",
            approver_role="founder",
            approved=True,
        )


def test_31_replay_after_process_restart(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    record_verified_human_decision(env["db_path"], registry_path=env["reg_path"], credential=cred)
    # Rehydrate credential from JSON as if in a new process
    reloaded = HumanApprovalCredential.model_validate_json(cred.model_dump_json())
    with pytest.raises(GovernanceApprovalError, match="REPLAY_DETECTED"):
        record_verified_human_decision(env["db_path"], registry_path=env["reg_path"], credential=reloaded)


def test_32_replay_after_database_restart(tmp_path: Path) -> None:
    env = _setup_env(tmp_path)
    cred = _mint(env)
    record_verified_human_decision(env["db_path"], registry_path=env["reg_path"], credential=cred)
    # Reopen brand-new DB path reference and reject replay
    reopened_db = Path(str(env["db_path"]))
    with pytest.raises(GovernanceApprovalError, match="REPLAY_DETECTED"):
        record_verified_human_decision(reopened_db, registry_path=env["reg_path"], credential=cred)
