"""P8 Shadow Mode Deployment, Governed UPIS Promotion & Rollback Tests."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from unimemory.db import run_migrations
from unimemory.graph_intelligence import (
    GovernedPromotionPipeline,
    GraphProjectionBuilder,
    IntelligenceRouter,
    ShadowPredictionStore,
    evaluate_shadow_outcomes,
    run_shadow_prediction,
)
from unimemory.graph_intelligence.engines import EngineTaskKind, IntelligenceRequest
from unimemory.project_intelligence.proposals import (
    ApprovalGovernanceError,
    upis_proposal_approval_scope,
)


def _init_authoritative_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    run_migrations(conn)
    rows = [
        ("f1", "Alice", "works_with", "Bob", 0.95, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-1", "verified"),
        ("f2", "Carol", "works_with", "Bob", 0.92, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-2", "verified"),
        ("f3", "Alice", "works_with", "Dave", 0.90, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-3", "verified"),
        ("f4", "Carol", "works_with", "Dave", 0.88, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "src-4", "verified"),
    ]
    conn.executemany(
        """
        INSERT INTO semantic_triplets (
            fact_id, subject, predicate, object, confidence,
            valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    return conn


def _mint_ed25519_approval(tmp_path: Path, *, gov_db: Path, proposal: dict, project_scope: str) -> str:
    unigov_auth = pytest.importorskip("unigov.auth_provider")
    unigov_issuer = pytest.importorskip("unigov.credential_issuer")
    unigov_gov = pytest.importorskip("unigov.governance_approvals")
    unigov_agg = pytest.importorskip("unigov.aggregate_approvals")

    auth_dir = tmp_path / "unigov_auth"
    reg_path = auth_dir / "trusted_principals.json"
    pw = "founder-ephemeral-pass-2026"
    p_priv, p_pub = unigov_auth.generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id="p-key-p8", passphrase=pw)
    i_priv, i_pub = unigov_auth.generate_ed25519_keypair(key_dir=auth_dir / "keys", key_id="i-key-p8", passphrase=pw)
    records = [
        unigov_auth.create_key_record(
            key_id="p-key-p8",
            principal_id="shoeb-founder",
            principal_role="founder",
            issuer_id="unigov-local-founder-issuer",
            key_type="principal",
            public_key_bytes=p_pub,
        ),
        unigov_auth.create_key_record(
            key_id="i-key-p8",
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
        issuer_key_id="i-key-p8",
        issuer_private_key_path=i_priv,
        registry_path=reg_path,
    )

    req = unigov_agg.request_upis_proposal_approval(
        gov_db,
        proposal_id=proposal["proposal_id"],
        project_scope=project_scope,
        proposal_revision=int(proposal["proposal_revision"]),
        content_hash=str(proposal["content_hash"]),
        decision="APPROVED",
    )
    req_id = str(req["approval_request_id"])
    bindings = {"proposal_id": proposal["proposal_id"], "project_scope": project_scope}
    ch = unigov_gov.create_approval_challenge(gov_db, approval_request_id=req_id, operation_bindings=bindings)
    scope = upis_proposal_approval_scope(
        proposal["proposal_id"],
        project_scope,
        int(proposal["proposal_revision"]),
        str(proposal["content_hash"]),
        decision="APPROVED",
    )
    assertion = unigov_auth.authenticate_human_principal(
        challenge=ch,
        principal_id="shoeb-founder",
        principal_role="founder",
        key_id="p-key-p8",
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
    return req_id


def test_p8_shadow_mode_zero_authoritative_writes_and_outcome_eval(tmp_path: Path) -> None:
    auth_db = tmp_path / "auth.db"
    conn = _init_authoritative_db(auth_db)
    before_count = conn.execute("SELECT COUNT(*) FROM semantic_triplets").fetchone()[0]
    proj = GraphProjectionBuilder.build_global(auth_db)
    alice = next(n for n in proj.nodes if n.display_name == "Alice")

    shadow_store = ShadowPredictionStore(tmp_path / "shadow.db")
    req = IntelligenceRequest(
        request_id="req-p8-shadow",
        task=EngineTaskKind.COMMON_NEIGHBORS,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
        source_node_id=alice.node_id,
    )
    _, obs_list = run_shadow_prediction(router=IntelligenceRouter(), request=req, projection=proj, shadow_store=shadow_store)
    assert len(obs_list) == 1

    # Zero writes to authoritative memory
    after_count = conn.execute("SELECT COUNT(*) FROM semantic_triplets").fetchone()[0]
    assert after_count == before_count

    # Label outcome and evaluate
    shadow_store.record_outcome(obs_list[0].observation_id, outcome_label=True)
    report = evaluate_shadow_outcomes(shadow_store)
    assert report.total_observations == 1
    assert report.labeled_observations == 1
    assert report.precision == 1.0
    assert report.hit_rate == 1.0
    conn.close()


def test_p8_governed_promotion_requires_ed25519_and_supports_rollback(tmp_path: Path) -> None:
    auth_db = tmp_path / "auth_promo.db"
    gov_db = tmp_path / "gov.db"
    conn = _init_authoritative_db(auth_db)
    proj = GraphProjectionBuilder.build_global(auth_db)
    alice = next(n for n in proj.nodes if n.display_name == "Alice")

    shadow_store = ShadowPredictionStore(tmp_path / "shadow_promo.db")
    req = IntelligenceRequest(
        request_id="req-p8-promo",
        task=EngineTaskKind.COMMON_NEIGHBORS,
        snapshot_id=proj.manifest.snapshot_id,
        source_revision=proj.manifest.source_revision,
        scope=proj.manifest.scope,
        source_node_id=alice.node_id,
    )
    _, obs_list = run_shadow_prediction(router=IntelligenceRouter(), request=req, projection=proj, shadow_store=shadow_store)
    obs = obs_list[0]

    pipeline = GovernedPromotionPipeline(
        conn=conn,
        shadow_store=shadow_store,
        project_scope="GLOBAL",
        expected_database_path=auth_db,
    )
    staged = pipeline.stage_shadow_candidate(obs, actor_id="um-gif-shadow")
    proposal_id = staged["proposal_id"]

    # Fail-closed without Ed25519 UniGov approval
    with pytest.raises(ApprovalGovernanceError):
        pipeline.promote_with_approval(
            obs,
            proposal_id=proposal_id,
            governance_db_path=gov_db,
            approval_request_id="req-missing",
        )

    approval_req_id = _mint_ed25519_approval(tmp_path, gov_db=gov_db, proposal=staged, project_scope="GLOBAL")

    promo = pipeline.promote_with_approval(
        obs,
        proposal_id=proposal_id,
        governance_db_path=gov_db,
        approval_request_id=approval_req_id,
        subject="Alice",
        target_object="Carol",
        rationale="Verified shadow link",
    )
    row = conn.execute(
        "SELECT is_current, authority FROM semantic_triplets WHERE fact_id = ?",
        (promo.fact_id,),
    ).fetchone()
    assert row is not None
    assert int(row["is_current"]) == 1
    assert row["authority"] == "human_approved"

    # Rollback revokes the promoted fact cleanly
    rolled = pipeline.rollback_promotion(promo.promotion_id, rollback_token=promo.rollback_token)
    assert rolled.rolled_back is True
    row_after = conn.execute(
        "SELECT is_current, authority, tx_to FROM semantic_triplets WHERE fact_id = ?",
        (promo.fact_id,),
    ).fetchone()
    assert int(row_after["is_current"]) == 0
    assert row_after["authority"] == "revoked"
    assert row_after["tx_to"] is not None
    conn.close()
