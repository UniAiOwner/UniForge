"""H6-A: Focused Operator CLI Tests for `unigov keygen` and `unigov approve`."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from typer.testing import CliRunner

from unigov.auth_provider import AuthProviderError
from unigov.cli import app
from unigov.db import get_db, init_workspace_folders
from unigov.governance_approvals import create_approval_request, evaluate_governance_approval
from unigov.operator_cli import OperatorCliError, run_operator_approve, run_operator_keygen

runner = CliRunner()


def test_h6a_cli_help_and_no_bypass_flags() -> None:
    res_kg = runner.invoke(app, ["keygen", "--help"])
    assert res_kg.exit_code == 0
    assert "--passphrase" not in res_kg.stdout

    res_ap = runner.invoke(app, ["approve", "--help"])
    assert res_ap.exit_code == 0
    assert "--passphrase" not in res_ap.stdout
    assert "--non-interactive" not in res_ap.stdout
    assert "--yes" not in res_ap.stdout


def test_h6a_missing_tty_rejected_by_cli(tmp_path: Path) -> None:
    res_kg = runner.invoke(
        app,
        ["keygen", "--key-dir", str(tmp_path / "k"), "--registry", str(tmp_path / "reg.json")],
    )
    assert res_kg.exit_code != 0

    res_ap = runner.invoke(
        app,
        ["approve", "apr-missing", "--key-dir", str(tmp_path / "k"), "--registry", str(tmp_path / "reg.json")],
    )
    assert res_ap.exit_code != 0


def test_h6a_in_repo_and_symlink_and_collision_rejected(tmp_path: Path) -> None:
    # In-repo check
    fake_repo = tmp_path / "repo"
    (fake_repo / ".git").mkdir(parents=True)
    with pytest.raises(OperatorCliError, match="Git repository"):
        run_operator_keygen(
            principal_id="shoeb_ahmad",
            principal_role="founder",
            key_id="pk1",
            issuer_id="unigov-local-founder-issuer",
            issuer_key_id="ik1",
            key_dir=fake_repo / "keys",
            registry_path=tmp_path / "reg.json",
            passphrase_reader=lambda _p: "strong-pass-2026",
            enforce_tty=False,
        )

    # Symlink rejection
    real_dir = tmp_path / "real_keys"
    real_dir.mkdir()
    sym_dir = tmp_path / "sym_keys"
    sym_dir.symlink_to(real_dir)
    with pytest.raises(OperatorCliError, match="Symlink rejected"):
        run_operator_keygen(
            principal_id="shoeb_ahmad",
            principal_role="founder",
            key_id="pk1",
            issuer_id="unigov-local-founder-issuer",
            issuer_key_id="ik1",
            key_dir=sym_dir,
            registry_path=tmp_path / "reg.json",
            passphrase_reader=lambda _p: "strong-pass-2026",
            enforce_tty=False,
        )

    # Existing key collision rejection
    kdir = tmp_path / "keys"
    reg = tmp_path / "reg.json"
    run_operator_keygen(
        principal_id="shoeb_ahmad",
        principal_role="founder",
        key_id="pk1",
        issuer_id="unigov-local-founder-issuer",
        issuer_key_id="ik1",
        key_dir=kdir,
        registry_path=reg,
        passphrase_reader=lambda _p: "strong-pass-2026",
        enforce_tty=False,
    )
    with pytest.raises(OperatorCliError, match="collision"):
        run_operator_keygen(
            principal_id="shoeb_ahmad",
            principal_role="founder",
            key_id="pk1",
            issuer_id="unigov-local-founder-issuer",
            issuer_key_id="ik2",
            key_dir=kdir,
            registry_path=reg,
            passphrase_reader=lambda _p: "strong-pass-2026",
            enforce_tty=False,
        )


def test_h6a_machine_actor_and_unsafe_perms_rejected(tmp_path: Path) -> None:
    with pytest.raises(OperatorCliError, match="machine principal_id"):
        run_operator_keygen(
            principal_id="agent",
            principal_role="founder",
            key_id="pk1",
            issuer_id="unigov-local-founder-issuer",
            issuer_key_id="ik1",
            key_dir=tmp_path / "keys",
            registry_path=tmp_path / "reg.json",
            passphrase_reader=lambda _p: "strong-pass-2026",
            enforce_tty=False,
        )

    kdir = tmp_path / "keys2"
    reg = tmp_path / "reg2.json"
    run_operator_keygen(
        principal_id="shoeb_ahmad",
        principal_role="founder",
        key_id="pk1",
        issuer_id="unigov-local-founder-issuer",
        issuer_key_id="ik1",
        key_dir=kdir,
        registry_path=reg,
        passphrase_reader=lambda _p: "strong-pass-2026",
        enforce_tty=False,
    )
    os.chmod(kdir / "pk1.pk8", 0o644)
    ws = tmp_path / "ws"
    init_workspace_folders(ws)
    get_db(ws, require_init=False).close()
    with pytest.raises(AuthProviderError, match="Insecure POSIX permissions"):
        run_operator_approve(
            approval_request_id="apr-missing",
            db_path=ws / ".unigov" / "state.db",
            key_id="pk1",
            issuer_id="unigov-local-founder-issuer",
            issuer_key_id="ik1",
            key_dir=kdir,
            registry_path=reg,
            confirm_reader=lambda _p: "yes",
            passphrase_reader=lambda _p: "strong-pass-2026",
            enforce_tty=False,
        )


def test_h6a_end_to_end_operator_keygen_and_approve_and_no_secret_leak(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    init_workspace_folders(ws)
    get_db(ws, require_init=False).close()
    db_path = ws / ".unigov" / "state.db"
    scope = {"task_id": "UF-MA-02", "target_status": "COMPLETED", "certification": "IVC.md"}
    req = create_approval_request(
        db_path,
        operation_id="task.close:UF-MA-02",
        operation_type="TASK_CLOSURE",
        scope=scope,
        evidence_refs=["UF-MA-02-IVC-01"],
    )

    kdir = tmp_path / "founder_keys"
    reg = tmp_path / "trusted_principals.json"
    secret_pw = "ultra-secret-pass-2026"

    kg_res = run_operator_keygen(
        principal_id="shoeb_ahmad",
        principal_role="founder",
        key_id="founder-k1",
        issuer_id="unigov-local-founder-issuer",
        issuer_key_id="issuer-k1",
        key_dir=kdir,
        registry_path=reg,
        passphrase_reader=lambda _p: secret_pw,
        enforce_tty=False,
    )
    assert secret_pw not in str(kg_res)
    assert "BEGIN ENCRYPTED PRIVATE KEY" not in str(kg_res)

    # Cancelled confirmation leaves PENDING_APPROVAL
    with pytest.raises(OperatorCliError, match="cancelled"):
        run_operator_approve(
            approval_request_id=req["approval_request_id"],
            db_path=db_path,
            key_id="founder-k1",
            issuer_id="unigov-local-founder-issuer",
            issuer_key_id="issuer-k1",
            key_dir=kdir,
            registry_path=reg,
            confirm_reader=lambda _p: "no",
            passphrase_reader=lambda _p: secret_pw,
            enforce_tty=False,
        )

    ap_res = run_operator_approve(
        approval_request_id=req["approval_request_id"],
        db_path=db_path,
        key_id="founder-k1",
        issuer_id="unigov-local-founder-issuer",
        issuer_key_id="issuer-k1",
        key_dir=kdir,
        registry_path=reg,
        confirm_reader=lambda _p: "yes",
        passphrase_reader=lambda _p: secret_pw,
        enforce_tty=False,
    )
    assert ap_res["human_status"] == "HUMAN_APPROVED"
    assert secret_pw not in str(ap_res)

    ev = evaluate_governance_approval(
        db_path,
        operation_id="task.close:UF-MA-02",
        operation_type="TASK_CLOSURE",
        scope=scope,
        evidence_ids=["UF-MA-02-IVC-01"],
        require_human_approval=True,
    )
    assert ev["approved"] is True
    assert ev["human_approved"] is True

    # Second approve on already-consumed request fails closed
    with pytest.raises(OperatorCliError, match="not 'PENDING_APPROVAL'"):
        run_operator_approve(
            approval_request_id=req["approval_request_id"],
            db_path=db_path,
            key_id="founder-k1",
            issuer_id="unigov-local-founder-issuer",
            issuer_key_id="issuer-k1",
            key_dir=kdir,
            registry_path=reg,
            confirm_reader=lambda _p: "yes",
            passphrase_reader=lambda _p: secret_pw,
            enforce_tty=False,
        )
