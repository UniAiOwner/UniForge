"""P2.4 UPIS Lifecycle Linkage & Trusted Ed25519 Approval Binding tests."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pytest

from unimemory.db import run_migrations
from unimemory.graph_intelligence.projection.builder import GraphProjectionBuilder
from unimemory.project_intelligence.proposal_governance import (
    upis_proposal_operation_id,
)
from unimemory.project_intelligence.proposal_integration import _ProposalIntegrationMixin
from unimemory.project_intelligence.proposal_staging import _ProposalStagingMixin
from unimemory.project_intelligence.proposals import (
    ApprovalGovernanceError,
    KnowledgeProposalManager,
    upis_proposal_approval_scope,
)


def _stage_sample_proposal(tmp_path: Path) -> tuple[sqlite3.Connection, KnowledgeProposalManager, dict]:
    db_path = tmp_path / "project.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    run_migrations(conn)

    proj_root = tmp_path / "repo"
    proj_root.mkdir()
    doc = proj_root / "PLAN.md"
    doc.write_text("# Plan\n\nUse deterministic integer paise.\n", encoding="utf-8")

    mgr = KnowledgeProposalManager(conn, project_scope="proj-alpha", expected_database_path=db_path)
    staged = mgr.stage_document_proposal(
        project_scope="proj-alpha",
        project_root=proj_root,
        relative_path="PLAN.md",
        actor_id="um-pie-agent",
    )
    return conn, mgr, staged


def _mint_ed25519_unigov_approval(
    tmp_path: Path,
    *,
    gov_db: Path,
    proposal: dict,
    decision: str = "APPROVED",
    suffix: str = "1",
) -> tuple[str, Path, str]:
    unigov_auth = pytest.importorskip("unigov.auth_provider")
    unigov_issuer = pytest.importorskip("unigov.credential_issuer")
    unigov_gov = pytest.importorskip("unigov.governance_approvals")
    unigov_agg = pytest.importorskip("unigov.aggregate_approvals")

    auth_dir = tmp_path / f"auth_{suffix}"
    reg_path = auth_dir / "trusted_principals.json"
    pw = "founder-ephemeral-pass-2026"
    p_priv, p_pub = unigov_auth.generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id=f"p-key-{suffix}", passphrase=pw)
    i_priv, i_pub = unigov_auth.generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id=f"i-key-{suffix}", passphrase=pw)
    records = [
        unigov_auth.create_key_record(
            key_id=f"p-key-{suffix}",
            principal_id="shoeb-founder",
            principal_role="founder",
            issuer_id="unigov-local-founder-issuer",
            key_type="principal",
            public_key_bytes=p_pub,
        ),
        unigov_auth.create_key_record(
            key_id=f"i-key-{suffix}",
            principal_id="unigov-local-founder-issuer",
            principal_role="founder",
            issuer_id="unigov-local-founder-issuer",
            key_type="issuer",
            public_key_bytes=i_pub,
        ),
    ]
    unigov_auth.TrustedKeyRegistry(reg_path).save_records(records)
    issuer = unigov_issuer.TrustedCredentialIssuer(
        issuer_id="unigov-local-founder-issuer",
        issuer_key_id=f"i-key-{suffix}",
        issuer_private_key_path=i_priv,
        registry_path=reg_path,
    )

    req = unigov_agg.request_upis_proposal_approval(
        gov_db,
        proposal_id=proposal["proposal_id"],
        project_scope="proj-alpha",
        proposal_revision=int(proposal["proposal_revision"]),
        content_hash=str(proposal["content_hash"]),
        decision=decision,
    )
    req_id = str(req["approval_request_id"])
    bindings = {"proposal_id": proposal["proposal_id"], "project_scope": "proj-alpha"}
    ch = unigov_gov.create_approval_challenge(gov_db, approval_request_id=req_id, operation_bindings=bindings)

    scope = upis_proposal_approval_scope(
        proposal["proposal_id"],
        "proj-alpha",
        int(proposal["proposal_revision"]),
        str(proposal["content_hash"]),
        decision=decision,
    )
    assertion = unigov_auth.authenticate_human_principal(
        challenge=ch,
        principal_id="shoeb-founder",
        principal_role="founder",
        key_id=f"p-key-{suffix}",
        private_key_path=p_priv,
        passphrase_reader=lambda _p: pw,
        enforce_tty=False,
    )
    cred = issuer.issue_credential(
        challenge=ch,
        assertion=assertion,
        passphrase_reader=lambda _p: pw,
        enforce_tty=False,
    )
    unigov_gov.record_verified_human_decision(
        gov_db,
        registry_path=reg_path,
        credential=cred,
        expected_scope=scope,
        expected_bindings=bindings,
    )
    return req_id, reg_path, f"p-key-{suffix}"


def test_valid_ed25519_unigov_proposal_approval_and_idempotency(tmp_path: Path) -> None:
    conn, mgr, staged = _stage_sample_proposal(tmp_path)
    try:
        gov_db = tmp_path / "gov.db"
        req_id, _, _ = _mint_ed25519_unigov_approval(tmp_path, gov_db=gov_db, proposal=staged)

        unigov_agg = pytest.importorskip("unigov.aggregate_approvals")
        approved = unigov_agg.finalize_upis_proposal_approval(
            gov_db,
            mgr,
            proposal_id=staged["proposal_id"],
            project_scope="proj-alpha",
            approval_request_id=req_id,
        )
        assert approved["lifecycle_status"] == "APPROVED"
        assert approved["idempotent_reuse"] is False

        link_row = conn.execute(
            "SELECT * FROM proposal_unigov_links WHERE governance_approval_request_id = ?",
            (req_id,),
        ).fetchone()
        assert link_row is not None
        assert link_row["approver_id"] == "shoeb-founder"

        # Atomic idempotency on replay of the same approval_request_id
        replayed = mgr.approve_with_unigov(
            proposal_id=staged["proposal_id"],
            project_scope="proj-alpha",
            governance_db_path=gov_db,
            approval_request_id=req_id,
        )
        assert replayed["lifecycle_status"] == "APPROVED"
        assert replayed["idempotent_reuse"] is True
    finally:
        conn.close()


def test_string_only_actor_bypass_rejected_by_unigov_governance(tmp_path: Path) -> None:
    conn, mgr, staged = _stage_sample_proposal(tmp_path)
    try:
        with pytest.raises(ApprovalGovernanceError):
            mgr.decide_proposal(
                proposal_id=staged["proposal_id"],
                project_scope="proj-alpha",
                decision="APPROVED",
                actor_id="shoeb-founder",
                actor_type="founder",
                require_unigov=True,
            )

        gov_db = tmp_path / "gov_empty.db"
        gov_db.touch()
        with pytest.raises(ApprovalGovernanceError):
            mgr.approve_with_unigov(
                proposal_id=staged["proposal_id"],
                project_scope="proj-alpha",
                governance_db_path=gov_db,
                approval_request_id="forged-req-id",
            )
    finally:
        conn.close()


def test_stale_proposal_revision_rejected(tmp_path: Path) -> None:
    conn, mgr, staged = _stage_sample_proposal(tmp_path)
    try:
        gov_db = tmp_path / "gov.db"
        req_id, _, _ = _mint_ed25519_unigov_approval(tmp_path, gov_db=gov_db, proposal=staged)

        # Mutate proposal_revision in DB to simulate stale approval against newer revision
        conn.execute(
            "UPDATE knowledge_proposals SET proposal_revision = proposal_revision + 1 WHERE proposal_id = ?",
            (staged["proposal_id"],),
        )
        conn.commit()

        with pytest.raises(ApprovalGovernanceError, match="mismatch"):
            mgr.approve_with_unigov(
                proposal_id=staged["proposal_id"],
                project_scope="proj-alpha",
                governance_db_path=gov_db,
                approval_request_id=req_id,
            )
    finally:
        conn.close()


def test_revoked_approval_or_key_rejected(tmp_path: Path) -> None:
    conn, mgr, staged = _stage_sample_proposal(tmp_path)
    try:
        gov_db = tmp_path / "gov.db"
        req_id, _, key_id = _mint_ed25519_unigov_approval(tmp_path, gov_db=gov_db, proposal=staged)

        unigov_gov = pytest.importorskip("unigov.governance_approvals")
        unigov_gov.revoke_approval(
            gov_db,
            approval_request_id=req_id,
            revoked_by="shoeb-founder",
            reason="Compromised session",
        )

        with pytest.raises(ApprovalGovernanceError, match="revoked"):
            mgr.approve_with_unigov(
                proposal_id=staged["proposal_id"],
                project_scope="proj-alpha",
                governance_db_path=gov_db,
                approval_request_id=req_id,
            )

        # Also test key revocation on a fresh approval
        req_id2, reg_path2, key_id2 = _mint_ed25519_unigov_approval(
            tmp_path, gov_db=gov_db, proposal=staged, suffix="2"
        )
        unigov_gov.revoke_signing_key(
            gov_db,
            key_id=key_id2,
            revoked_by="shoeb-founder",
            reason="Key rotation",
        )
        with pytest.raises(ApprovalGovernanceError, match="revoked"):
            mgr.approve_with_unigov(
                proposal_id=staged["proposal_id"],
                project_scope="proj-alpha",
                governance_db_path=gov_db,
                approval_request_id=req_id2,
            )
    finally:
        conn.close()


def test_graph_projection_preserves_superseded_and_revoked_status_and_version(tmp_path: Path) -> None:
    db_path = tmp_path / "facts.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    run_migrations(conn)
    conn.executemany(
        """
        INSERT INTO semantic_triplets (
            fact_id, subject, predicate, object, confidence,
            valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "fact-active",
                "UniMemory",
                "uses",
                "WAL",
                0.98,
                "2026-12-01T00:00:00Z",
                None,
                1,
                "2026-12-01T00:00:00Z",
                None,
                "upis-v2",
                "verified_human",
            ),
            (
                "fact-superseded",
                "UniMemory",
                "used",
                "DELETE_MODE",
                0.80,
                "2026-11-01T00:00:00Z",
                "2026-12-01T00:00:00Z",
                0,
                "2026-11-01T00:00:00Z",
                "2026-12-01T00:00:00Z",
                "upis-v1",
                "verified_human",
            ),
            (
                "fact-revoked",
                "LegacyActor",
                "bypassed",
                "Gate",
                0.50,
                "2026-11-15T00:00:00Z",
                None,
                0,
                "2026-11-15T00:00:00Z",
                "2026-12-10T00:00:00Z",
                "audit-trail",
                "revoked_by_governance",
            ),
        ],
    )
    conn.commit()
    before_hash = hashlib.sha256(db_path.read_bytes()).hexdigest()
    conn.close()

    proj = GraphProjectionBuilder.build_global(db_path, include_inactive=True)
    by_fact = {edge.fact_id: edge for edge in proj.edges}
    assert by_fact["fact-active"].lifecycle_status == "active"
    assert by_fact["fact-superseded"].lifecycle_status == "superseded"
    assert by_fact["fact-revoked"].lifecycle_status == "revoked"
    assert by_fact["fact-superseded"].attributes["source_version"] == "2026-11-01T00:00:00Z"
    assert "status:superseded" in by_fact["fact-superseded"].evidence[0].locator
    assert "status:revoked" in by_fact["fact-revoked"].evidence[0].locator
    assert hashlib.sha256(db_path.read_bytes()).hexdigest() == before_hash


def test_p2_4_proposal_submodules_direct_contract() -> None:
    """Verify split proposal_governance, proposal_staging, and proposal_integration modules directly."""
    assert issubclass(KnowledgeProposalManager, _ProposalStagingMixin)
    assert issubclass(KnowledgeProposalManager, _ProposalIntegrationMixin)
    scope = upis_proposal_approval_scope(
        project_scope="proj-x",
        proposal_id="prop-1",
        proposal_revision=1,
        content_hash="abc",
        decision="APPROVED",
    )
    op_id = upis_proposal_operation_id(scope)
    assert len(op_id) == 64
