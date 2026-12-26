"""Offline unit tests for UniGov security, governance approvals, turn ledger, credentials, and MCP guards."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

import pytest

from unigov.auth_provider import (
    ApprovalChallenge,
    TrustedKeyRegistry,
    authenticate_human_principal,
    create_key_record,
    generate_ed25519_keypair,
    new_csprng_nonce,
)
from unigov.credential_issuer import (
    HumanApprovalCredential,
    TrustedCredentialIssuer,
)
from unigov.credential_verifier import (
    CredentialVerificationError,
    verify_approval_credential,
)
from unigov.governance_approvals import (
    create_approval_challenge,
    create_approval_request,
    record_verified_human_decision,
    revoke_approval,
    verify_governance_decision_in_db,
)
from unigov.mcp import (
    dispatch_mcp_request,
    handle_unigov_check_drift,
    handle_unigov_get_ready_tasks,
)
from unigov.turn_ledger import (
    AgentTurnLedger,
    EventType,
    TurnLedgerError,
    TurnStatus,
)


def _setup_trusted_keys_and_issuer(
    tmp_path: Path,
    now: datetime,
) -> Tuple[Path, Path, TrustedCredentialIssuer, str, str]:
    """Create offline Ed25519 principal + issuer keypairs and a TrustedKeyRegistry."""
    key_dir = tmp_path / "keys"
    registry_path = tmp_path / "trusted_keys.json"

    principal_pass = "principal-pass-1234"
    issuer_pass = "issuer-pass-5678"

    principal_priv_path, principal_pub = generate_ed25519_keypair(
        key_dir=key_dir,
        key_id="key-human-1",
        passphrase=principal_pass,
    )
    issuer_priv_path, issuer_pub = generate_ed25519_keypair(
        key_dir=key_dir,
        key_id="key-issuer-1",
        passphrase=issuer_pass,
    )

    registry = TrustedKeyRegistry(registry_path)
    registry.save_records(
        [
            create_key_record(
                key_id="key-human-1",
                principal_id="shoeb.ahmad",
                principal_role="founder",
                issuer_id="unigov-trusted-issuer",
                key_type="principal",
                public_key_bytes=principal_pub,
                now=now,
            ),
            create_key_record(
                key_id="key-issuer-1",
                principal_id="unigov-trusted-issuer",
                principal_role="founder",
                issuer_id="unigov-trusted-issuer",
                key_type="issuer",
                public_key_bytes=issuer_pub,
                now=now,
            ),
        ]
    )

    issuer = TrustedCredentialIssuer(
        issuer_id="unigov-trusted-issuer",
        issuer_key_id="key-issuer-1",
        issuer_private_key_path=issuer_priv_path,
        registry_path=registry_path,
    )
    return registry_path, principal_priv_path, issuer, principal_pass, issuer_pass


# ---------------------------------------------------------------------------
# 1. credential_issuer & credential_verifier roundtrip
# ---------------------------------------------------------------------------


def test_credential_issue_and_verify_roundtrip(tmp_path: Path) -> None:
    now = datetime.now(timezone.utc)
    registry_path, principal_priv_path, issuer, principal_pass, issuer_pass = (
        _setup_trusted_keys_and_issuer(tmp_path, now)
    )

    bindings: Dict[str, Any] = {
        "task_id": "T-101",
        "task_scope_digest": "sha256:abc123",
    }
    challenge = ApprovalChallenge(
        challenge_id="chg-roundtrip-1",
        challenge_nonce=new_csprng_nonce(),
        approval_request_id="apr-roundtrip-1",
        operation_id="op-close-101",
        operation_type="TASK_CLOSURE",
        scope_hash="scope-hash-101",
        operation_bindings=bindings,
        issued_at=now.isoformat(),
        expires_at=(now + timedelta(minutes=10)).isoformat(),
    )

    assertion = authenticate_human_principal(
        challenge=challenge,
        principal_id="shoeb.ahmad",
        principal_role="founder",
        key_id="key-human-1",
        private_key_path=principal_priv_path,
        passphrase_reader=lambda _prompt: principal_pass,
        enforce_tty=False,
        now=now,
    )

    cred = issuer.issue_credential(
        challenge=challenge,
        assertion=assertion,
        issuer_passphrase=issuer_pass,
        enforce_tty=False,
        now=now,
    )
    assert isinstance(cred, HumanApprovalCredential)
    assert cred.principal_id == "shoeb.ahmad"
    assert cred.approval_request_id == "apr-roundtrip-1"

    verified = verify_approval_credential(
        credential=cred,
        registry_path=registry_path,
        expected_approval_request_id="apr-roundtrip-1",
        expected_operation_id="op-close-101",
        expected_operation_type="TASK_CLOSURE",
        expected_scope_hash="scope-hash-101",
        expected_bindings=bindings,
        now=now + timedelta(seconds=5),
    )
    assert verified["principal_id"] == "shoeb.ahmad"
    assert verified["credential_id"] == cred.credential_id


def test_credential_verifier_rejects_tampered_scope_hash(tmp_path: Path) -> None:
    now = datetime.now(timezone.utc)
    registry_path, principal_priv_path, issuer, principal_pass, issuer_pass = (
        _setup_trusted_keys_and_issuer(tmp_path, now)
    )

    challenge = ApprovalChallenge(
        challenge_id="chg-tamper-1",
        challenge_nonce=new_csprng_nonce(),
        approval_request_id="apr-tamper-1",
        operation_id="op-tamper-1",
        operation_type="TASK_CLOSURE",
        scope_hash="scope-hash-expected",
        operation_bindings={"task_id": "T-1", "task_scope_digest": "digest-1"},
        issued_at=now.isoformat(),
        expires_at=(now + timedelta(minutes=10)).isoformat(),
    )
    assertion = authenticate_human_principal(
        challenge=challenge,
        principal_id="shoeb.ahmad",
        principal_role="founder",
        key_id="key-human-1",
        private_key_path=principal_priv_path,
        passphrase_reader=lambda _prompt: principal_pass,
        enforce_tty=False,
        now=now,
    )
    cred = issuer.issue_credential(
        challenge=challenge,
        assertion=assertion,
        issuer_passphrase=issuer_pass,
        enforce_tty=False,
        now=now,
    )

    with pytest.raises(CredentialVerificationError) as exc_info:
        verify_approval_credential(
            credential=cred,
            registry_path=registry_path,
            expected_approval_request_id="apr-tamper-1",
            expected_operation_id="op-tamper-1",
            expected_operation_type="TASK_CLOSURE",
            expected_scope_hash="scope-hash-DIFFERENT",
            now=now + timedelta(seconds=1),
        )
    assert exc_info.value.code == "SCOPE_HASH_MISMATCH"


# ---------------------------------------------------------------------------
# 2. governance_approvals (create_approval_request + verify_governance_decision_in_db)
# ---------------------------------------------------------------------------


def test_governance_approval_request_and_verify_in_db(tmp_path: Path) -> None:
    now = datetime.now(timezone.utc)
    db_path = tmp_path / "state.db"
    registry_path, principal_priv_path, issuer, principal_pass, issuer_pass = (
        _setup_trusted_keys_and_issuer(tmp_path, now)
    )

    scope = {"task_id": "T-200", "action": "close_task"}
    req1 = create_approval_request(
        db_path,
        operation_id="op-200",
        operation_type="TASK_CLOSURE",
        scope=scope,
        evidence_refs=["ev-1"],
    )
    req2 = create_approval_request(
        db_path,
        operation_id="op-200",
        operation_type="TASK_CLOSURE",
        scope=scope,
        evidence_refs=["ev-1"],
    )
    assert req1["approval_request_id"] == req2["approval_request_id"]
    assert req1["human_status"] == "PENDING_APPROVAL"

    # Before approval: verify_governance_decision_in_db must fail closed
    ok_pending, reason_pending, _ = verify_governance_decision_in_db(
        db_path,
        decision_id=req1["approval_request_id"],
        operation_id="op-200",
        expected_scope=scope,
        require_human_approval=True,
        now=now,
    )
    assert ok_pending is False
    assert "AUTHORIZATION_PENDING" in reason_pending

    # Issue verified credential and record human decision
    bindings = {"task_id": "T-200", "task_scope_digest": "sha256:t200"}
    challenge = create_approval_challenge(
        db_path,
        approval_request_id=req1["approval_request_id"],
        operation_bindings=bindings,
        now=now,
    )
    assertion = authenticate_human_principal(
        challenge=challenge,
        principal_id="shoeb.ahmad",
        principal_role="founder",
        key_id="key-human-1",
        private_key_path=principal_priv_path,
        passphrase_reader=lambda _prompt: principal_pass,
        enforce_tty=False,
        now=now,
    )
    cred = issuer.issue_credential(
        challenge=challenge,
        assertion=assertion,
        issuer_passphrase=issuer_pass,
        enforce_tty=False,
        now=now,
    )
    record_verified_human_decision(
        db_path,
        registry_path=registry_path,
        credential=cred,
        approved=True,
        reason="Verified in unit test",
        expected_scope=scope,
        expected_bindings=bindings,
        now=now,
    )

    ok_valid, reason_valid, meta = verify_governance_decision_in_db(
        db_path,
        decision_id=req1["approval_request_id"],
        operation_id="op-200",
        expected_scope=scope,
        require_human_approval=True,
        now=now + timedelta(seconds=2),
    )
    assert ok_valid is True
    assert reason_valid == "HUMAN_RECORD_VALID"
    assert meta["approver_id"] == "shoeb.ahmad"

    # Scope mismatch must fail closed
    ok_mismatch, reason_mismatch, _ = verify_governance_decision_in_db(
        db_path,
        decision_id=req1["approval_request_id"],
        operation_id="op-200",
        expected_scope={"task_id": "T-999", "action": "close_task"},
        require_human_approval=True,
        now=now + timedelta(seconds=2),
    )
    assert ok_mismatch is False
    assert "GOVERNANCE_BINDING_MISMATCH" in reason_mismatch

    # Revoking approval must invalidate subsequent verification
    revoke_approval(
        db_path,
        approval_request_id=req1["approval_request_id"],
        revoked_by="shoeb.ahmad",
        reason="Test revocation",
    )
    ok_revoked, reason_revoked, _ = verify_governance_decision_in_db(
        db_path,
        decision_id=req1["approval_request_id"],
        operation_id="op-200",
        expected_scope=scope,
        require_human_approval=True,
        now=now + timedelta(seconds=3),
    )
    assert ok_revoked is False
    assert "APPROVAL_REVOKED" in reason_revoked


# ---------------------------------------------------------------------------
# 3. turn_ledger (start_turn, transition_turn, recover_interrupted_turns)
# ---------------------------------------------------------------------------


def test_turn_ledger_lifecycle_and_recovery(tmp_path: Path) -> None:
    db_path = tmp_path / "turn_ledger.db"
    ledger = AgentTurnLedger(db_path, workspace_root=tmp_path)

    turn_done = ledger.start_turn(
        task_id="T-1",
        execution_id="exec-1",
        agent_id="agent-alpha",
        summary={"api_key": "sk-" + "1234567890abcdef123456", "note": "ok"},
    )
    assert turn_done["status"] == TurnStatus.RUNNING.value
    summary_data = json.loads(turn_done["summary_json"])
    assert summary_data["api_key"] == "[REDACTED]"
    assert summary_data["note"] == "ok"

    completed = ledger.transition_turn(
        turn_id=turn_done["turn_id"],
        target_status=TurnStatus.COMPLETED,
        reason="Finished cleanly",
    )
    assert completed["status"] == TurnStatus.COMPLETED.value
    assert completed["ended_at"] is not None

    with pytest.raises(TurnLedgerError, match="INVALID_TURN_TRANSITION"):
        ledger.transition_turn(
            turn_id=turn_done["turn_id"],
            target_status=TurnStatus.RUNNING,
            reason="Illegal rewind",
        )

    # Start a second turn and leave it RUNNING to test crash recovery
    turn_stale = ledger.start_turn(
        task_id="T-2",
        execution_id="exec-2",
        agent_id="agent-beta",
    )
    recovered = ledger.recover_interrupted_turns()
    assert recovered == [turn_stale["turn_id"]]

    refreshed_stale = ledger.get_turn(turn_stale["turn_id"])
    assert refreshed_stale is not None
    assert refreshed_stale["status"] == TurnStatus.INTERRUPTED.value

    events = ledger.list_events(turn_stale["turn_id"])
    event_types = [ev["event_type"] for ev in events]
    assert EventType.STATUS_CHANGE.value in event_types
    assert EventType.RECOVERY.value in event_types


# ---------------------------------------------------------------------------
# 4. mcp.py guards (negative limit, non-dict dispatch_mcp_request, check_drift)
# ---------------------------------------------------------------------------


def _init_minimal_tasks_db(project_dir: Path) -> None:
    unigov_dir = project_dir / ".unigov"
    unigov_dir.mkdir(parents=True, exist_ok=True)
    db_path = unigov_dir / "state.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                level TEXT,
                layer TEXT,
                title TEXT,
                description TEXT,
                target_files_json TEXT,
                verify_cmd TEXT,
                status TEXT,
                is_baseline INTEGER DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            INSERT INTO tasks (task_id, level, layer, title, description, target_files_json, verify_cmd, status, is_baseline)
            VALUES ('T-1', 'TASK', 'CORE', 'Sample', 'Desc', '[]', 'pytest', 'READY', 0)
            """
        )
        conn.commit()
    finally:
        conn.close()


def test_mcp_get_ready_tasks_rejects_negative_and_zero_limit(tmp_path: Path) -> None:
    _init_minimal_tasks_db(tmp_path)

    res_neg = handle_unigov_get_ready_tasks({"project_path": str(tmp_path), "limit": -1})
    assert res_neg.get("status") != "INITIALIZED" or "error" in res_neg

    res_zero = handle_unigov_get_ready_tasks({"project_path": str(tmp_path), "limit": 0})
    assert res_zero.get("status") != "INITIALIZED" or "error" in res_zero


def test_mcp_dispatch_rejects_non_dict_request() -> None:
    resp = dispatch_mcp_request("not-a-dict")
    assert isinstance(resp, dict)
    assert "error" in resp
    assert resp["error"]["code"] == -32602


def test_mcp_check_drift_fails_closed_on_non_git_tmp_path(tmp_path: Path) -> None:
    res = handle_unigov_check_drift({"project_path": str(tmp_path)})
    assert res["is_clean"] is False


def test_mcp_submodules_direct_contract(tmp_path: Path) -> None:
    from unigov.mcp_core_handlers import handle_unigov_status as core_status
    from unigov.mcp_lifecycle_handlers import handle_unigov_invoke as lifecycle_invoke
    from unigov.mcp_manifest import TOOLS_MANIFEST

    assert any(t["name"] == "unigov_status" for t in TOOLS_MANIFEST)
    assert core_status({"project_path": str(tmp_path)})["status"] == "UNINITIALIZED"
    assert lifecycle_invoke({"project_path": str(tmp_path), "capability_id": ""})["status"] == "FAILED"
