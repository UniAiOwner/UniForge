"""UM-GIF P2.4 integration tests against UniGov's real Ed25519 approval pipeline."""

from __future__ import annotations

from pathlib import Path

import pytest

from unigov.auth_provider import (
    TrustedKeyRegistry,
    authenticate_human_principal,
    create_key_record,
    generate_ed25519_keypair,
)
from unigov.credential_issuer import TrustedCredentialIssuer
from unigov.db import get_db, init_workspace_folders
from unigov.governance_approvals import (
    create_approval_challenge,
    record_verified_human_decision,
)
from unigov.aggregate_approvals import (
    finalize_global_aggregate_projection_approval,
    finalize_global_aggregate_projection_revocation,
    request_global_aggregate_projection_approval,
    request_global_aggregate_projection_revocation,
    finalize_project_sharing_authorization,
    finalize_global_contribution_approval,
    request_project_sharing_authorization,
    request_global_contribution_approval,
    finalize_project_sharing_withdrawal,
    request_project_sharing_withdrawal,
)
from unimemory.graph_intelligence.projection.builder import GraphProjectionBuilder
from unimemory.project_intelligence.global_intelligence import GlobalGovernanceError
from unimemory.project_intelligence.registry import ProjectRegistry


def _trusted_operator(tmp_path: Path):
    workspace = tmp_path / "workspace"
    init_workspace_folders(workspace)
    get_db(workspace, require_init=False).close()
    db_path = workspace / ".unigov" / "state.db"

    key_dir = tmp_path / "trusted-keys"
    registry_path = tmp_path / "trusted-principals.json"
    passphrase = "test-only-strong-passphrase"
    principal_private, principal_public = generate_ed25519_keypair(
        key_dir=key_dir, key_id="principal-test", passphrase=passphrase
    )
    issuer_private, issuer_public = generate_ed25519_keypair(
        key_dir=key_dir, key_id="issuer-test", passphrase=passphrase
    )
    records = [
        create_key_record(
            key_id="principal-test",
            principal_id="test-founder",
            principal_role="founder",
            issuer_id="test-issuer",
            key_type="principal",
            public_key_bytes=principal_public,
        ),
        create_key_record(
            key_id="issuer-test",
            principal_id="test-issuer",
            principal_role="founder",
            issuer_id="test-issuer",
            key_type="issuer",
            public_key_bytes=issuer_public,
        ),
    ]
    TrustedKeyRegistry(registry_path).save_records(records)
    issuer = TrustedCredentialIssuer(
        issuer_id="test-issuer",
        issuer_key_id="issuer-test",
        issuer_private_key_path=issuer_private,
        registry_path=registry_path,
    )
    return {
        "db_path": db_path,
        "registry_path": registry_path,
        "principal_private": principal_private,
        "issuer": issuer,
        "passphrase": passphrase,
    }


def _mint_and_record(env, request: dict, *, approved: bool = True) -> None:
    import json

    import sqlite3

    db_path = env["db_path"]
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT scope_json FROM governance_human_approvals WHERE approval_request_id = ?",
            (request["approval_request_id"],),
        ).fetchone()
    scope = json.loads(row[0])
    challenge = create_approval_challenge(
        db_path,
        approval_request_id=request["approval_request_id"],
        operation_bindings=scope,
    )
    assertion = authenticate_human_principal(
        challenge=challenge,
        principal_id="test-founder",
        principal_role="founder",
        key_id="principal-test",
        private_key_path=env["principal_private"],
        passphrase_reader=lambda _prompt: env["passphrase"],
        enforce_tty=False,
    )
    credential = env["issuer"].issue_credential(
        challenge=challenge,
        assertion=assertion,
        passphrase_reader=lambda _prompt: env["passphrase"],
        enforce_tty=False,
    )
    record_verified_human_decision(
        db_path,
        registry_path=env["registry_path"],
        credential=credential,
        approved=approved,
        reason="P2.4 integration test",
        expected_scope=scope,
        expected_bindings=scope,
    )


def _approved_global_registry(tmp_path: Path, env) -> ProjectRegistry:
    registry = ProjectRegistry(tmp_path / "storage")
    layer = registry.get_global_intelligence(min_contributors=3)
    for index in range(3):
        project_id = f"consenting-project-{index}"
        registry.register_project(project_id, tmp_path / f"project-root-{index}")
        consent_request = request_project_sharing_authorization(
            env["db_path"], layer, project_id=project_id
        )
        _mint_and_record(env, consent_request)
        finalize_project_sharing_authorization(
            env["db_path"], layer,
            project_id=project_id,
            approval_request_id=consent_request["approval_request_id"],
        )
        contribution = layer.submit_candidate(
            project_id=project_id,
            category="ARCHITECTURAL_PATTERN",
            title="Typed service boundary",
            description="A typed service boundary keeps component responsibilities explicit.",
            pattern_key="typed-boundary",
        )
        contribution_request = request_global_contribution_approval(
            env["db_path"], layer, contribution_id=contribution.contribution_id
        )
        _mint_and_record(env, contribution_request)
        finalize_global_contribution_approval(
            env["db_path"], layer,
            contribution_id=contribution.contribution_id,
            approval_request_id=contribution_request["approval_request_id"],
        )
    return registry


def test_aggregate_projection_requires_real_unigov_credential(tmp_path: Path) -> None:
    env = _trusted_operator(tmp_path)
    writer = _approved_global_registry(tmp_path, env)
    layer = writer.get_global_intelligence(min_contributors=3)

    request = request_global_aggregate_projection_approval(
        env["db_path"], layer, aggregate_id="typed-boundary-aggregate"
    )
    _mint_and_record(env, request)

    approval_reference = finalize_global_aggregate_projection_approval(
        env["db_path"], layer, approval_request_id=request["approval_request_id"]
    )
    reader = ProjectRegistry(writer.storage_root, read_only=True)
    projection = GraphProjectionBuilder.build_approved_aggregate(
        reader.get_global_intelligence(min_contributors=3),
        reader,
        aggregate_id="typed-boundary-aggregate",
        approval_reference=approval_reference,
        governance_db_path=env["db_path"],
    )
    assert projection.manifest.scope.approval_reference == approval_reference
    assert len(projection.nodes) == 1


def test_aggregate_projection_rejects_tampered_unigov_decision_provenance(tmp_path: Path) -> None:
    import sqlite3

    env = _trusted_operator(tmp_path)
    writer = _approved_global_registry(tmp_path, env)
    layer = writer.get_global_intelligence(min_contributors=3)
    request = request_global_aggregate_projection_approval(
        env["db_path"], layer, aggregate_id="typed-boundary-aggregate"
    )
    _mint_and_record(env, request)
    approval_reference = finalize_global_aggregate_projection_approval(
        env["db_path"], layer, approval_request_id=request["approval_request_id"]
    )

    with sqlite3.connect(env["db_path"]) as conn:
        conn.execute(
            "UPDATE governance_human_approvals SET approver_id = 'agent:forged' WHERE approval_request_id = ?",
            (request["approval_request_id"],),
        )
        conn.commit()

    reader = ProjectRegistry(writer.storage_root, read_only=True)
    with pytest.raises(GlobalGovernanceError, match="UPIS aggregate approval is missing, revoked, stale"):
        GraphProjectionBuilder.build_approved_aggregate(
            reader.get_global_intelligence(min_contributors=3),
            reader,
            aggregate_id="typed-boundary-aggregate",
            approval_reference=approval_reference,
            governance_db_path=env["db_path"],
        )


def test_aggregate_revocation_requires_separate_unigov_approval(tmp_path: Path) -> None:
    env = _trusted_operator(tmp_path)
    writer = _approved_global_registry(tmp_path, env)
    layer = writer.get_global_intelligence(min_contributors=3)
    request = request_global_aggregate_projection_approval(
        env["db_path"], layer, aggregate_id="typed-boundary-aggregate"
    )
    _mint_and_record(env, request)
    approval_reference = finalize_global_aggregate_projection_approval(
        env["db_path"], layer, approval_request_id=request["approval_request_id"]
    )

    revoke_request = request_global_aggregate_projection_revocation(
        env["db_path"], layer, approval_reference=approval_reference
    )
    _mint_and_record(env, revoke_request)
    finalize_global_aggregate_projection_revocation(
        env["db_path"],
        layer,
        approval_reference=approval_reference,
        revocation_request_id=revoke_request["approval_request_id"],
    )

    reader = ProjectRegistry(writer.storage_root, read_only=True)
    with pytest.raises(GlobalGovernanceError, match="approval is missing, revoked, stale"):
        GraphProjectionBuilder.build_approved_aggregate(
            reader.get_global_intelligence(min_contributors=3),
            reader,
            aggregate_id="typed-boundary-aggregate",
            approval_reference=approval_reference,
            governance_db_path=env["db_path"],
        )



def test_project_sharing_withdrawal_requires_a_separate_unigov_decision(tmp_path: Path) -> None:
    env = _trusted_operator(tmp_path)
    registry = ProjectRegistry(tmp_path / "storage")
    registry.register_project("consenting-project", tmp_path / "project-root")
    layer = registry.get_global_intelligence(min_contributors=3)

    consent = request_project_sharing_authorization(
        env["db_path"], layer, project_id="consenting-project"
    )
    _mint_and_record(env, consent)
    finalize_project_sharing_authorization(
        env["db_path"], layer,
        project_id="consenting-project",
        approval_request_id=consent["approval_request_id"],
    )
    assert layer.get_sharing_policy("consenting-project").authorized is True

    withdrawal = request_project_sharing_withdrawal(
        env["db_path"], layer, project_id="consenting-project"
    )
    _mint_and_record(env, withdrawal)
    finalize_project_sharing_withdrawal(
        env["db_path"], layer,
        project_id="consenting-project",
        approval_request_id=withdrawal["approval_request_id"],
    )
    assert layer.get_sharing_policy("consenting-project").authorized is False
