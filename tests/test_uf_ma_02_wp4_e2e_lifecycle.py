"""UF-MA-02 WP-4: End-to-End Governed Lifecycle, Read-Only Inspection & Recovery Tests."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from typer.testing import CliRunner

from unigov.governance_approvals import (
    ensure_governance_approval_schema,
    evaluate_governance_approval,
    verify_governance_decision_in_db,
)
from unigov.sentinel import SkillsCatalogSentinelHandler
from uniskill.cli import app as uniskill_app
from uniskill.learner import distill_lesson_into_skill
from uniskill.lifecycle_inspector import INSPECTED_TABLES, inspect_learning_lifecycle
from uniskill.promotion_engine import DurablePromotionEngine, SyncStatus
from uniskill.registry import compute_file_sha256
from uniskill.sync import ENVIRONMENTS, EnvironmentSyncRequest, request_environment_sync
from univerify.artifact_verifier import (
    ArtifactExpectation,
    ArtifactOperation,
    ArtifactVerificationVerdict,
    TestExemptionPolicy,
    TrustedExecutionContext,
    TrustedTaskExpectationSpec,
    verify_execution_artifacts,
)


def _bootstrap_e2e_workspace(tmp_path: Path):
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / "dev_logs.txt").write_text(
        "## 📅 Date: 2026-12-12 — E2E Lifecycle Test\n\n"
        "### 🚀 Major Achievements:\n- Verified integer paise ledger invariants.\n",
        encoding="utf-8",
    )

    cfg = tmp_path / "env_config"
    ag = tmp_path / "env_ag"
    ide = tmp_path / "env_ide"
    sdir = cfg / "e2e-skill"
    (sdir / "references").mkdir(parents=True)
    ag.mkdir(parents=True)
    ide.mkdir(parents=True)

    skill_md = sdir / "SKILL.md"
    skill_md.write_text(
        "---\nname: e2e-skill\ndescription: >-\n  E2E governed skill.\n---\n# e2e-skill\n",
        encoding="utf-8",
    )
    lessons_md = sdir / "references" / "LESSONS_LEARNED.md"
    lessons_md.write_text("# Lessons Learned\nInitial baseline.\n", encoding="utf-8")

    db_path = tmp_path / "state.db"
    conn = sqlite3.connect(db_path)
    ensure_governance_approval_schema(conn)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS skills_catalog (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            version TEXT NOT NULL DEFAULT '1.0.0',
            sha256_hash TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            compatibility_matrix_json TEXT NOT NULL DEFAULT '{}',
            file_path TEXT NOT NULL,
            last_audited_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.execute(
        """
        INSERT INTO skills_catalog (id, name, category, description, version, sha256_hash, status, file_path)
        VALUES ('e2e-skill', 'e2e-skill', 'Software Architecture', 'E2E governed skill.', '1.0.0', ?, 'ACTIVE', ?)
        """,
        (compute_file_sha256(skill_md), str(skill_md)),
    )
    conn.commit()
    conn.close()
    return project_root, cfg, ag, ide, skill_md, lessons_md, db_path


def test_wp4_e2e_observation_to_promotion_sync_inspection_and_rollback(tmp_path: Path) -> None:
    project_root, cfg, ag, ide, skill_md, lessons_md, db_path = _bootstrap_e2e_workspace(tmp_path)
    baseline_lessons = lessons_md.read_text(encoding="utf-8")

    # 1. Observation -> WP-1 Proposal (canonical LESSONS_LEARNED.md untouched)
    ok_distill, msg_distill, det_distill = distill_lesson_into_skill(
        project_root,
        target_skill_name="e2e-skill",
        db_path=db_path,
        state_db_path=db_path,
        canonical_root=cfg,
    )
    assert ok_distill, msg_distill
    assert det_distill["promoted"] is False
    assert det_distill["synced"] is False
    assert lessons_md.read_text(encoding="utf-8") == baseline_lessons
    proposal_id = det_distill["proposal_id"]

    engine = DurablePromotionEngine(db_path, cfg, governance_verifier=verify_governance_decision_in_db)
    prop = engine.ledger.get_proposal(proposal_id)
    assert prop is not None
    cand_path = Path(det_distill["staged_path"])

    # 2. UF-MA-04 UniVerify artifact verification & DB binding
    ctx = TrustedExecutionContext(
        execution_id="exec-wp4-e2e",
        workspace_id="ws-e2e-skill",
        workspace_root=str(cand_path.parent),
        producer_id="uniforge-live-exec",
        correlation_id="corr-wp4-e2e",
    )
    spec = TrustedTaskExpectationSpec(
        task_id=proposal_id,
        authorized_by="unigov-policy-engine",
        trust_source="uniskill-manifest",
        expected_artifacts=[
            ArtifactExpectation(
                relative_path="LESSONS_LEARNED.md",
                expected_operation=ArtifactOperation.CREATED,
                run_invariants=False,
            )
        ],
    )
    exemption = TestExemptionPolicy(
        exempt=True,
        reason="Markdown lesson candidate verified via artifact digest.",
        governance_decision_id="pol-wp4-exempt",
        policy_authorized=True,
        scope=proposal_id,
    )
    bundle = verify_execution_artifacts(
        verification_id=f"ver-{proposal_id}",
        exec_context=ctx,
        task_spec=spec,
        test_exemption=exemption,
    )
    assert bundle.verdict == ArtifactVerificationVerdict.VERIFIED
    engine.ledger.attach_verification_binding(
        proposal_id=proposal_id,
        verification_id=bundle.verification_id,
        verification_bundle_digest=bundle.bundle_digest,
        workspace_identity=bundle.workspace_id,
        verifier_producer_id="univerify-gatekeeper",
        verdict=bundle.verdict.value,
        candidate_digest=prop.candidate_digest,
    )

    # 3. UF-MA-01 UniGov policy authorization (machine-scoped)
    promo_dec = evaluate_governance_approval(
        db_path,
        operation_id=f"skill.promote:{prop.skill_id}@{prop.target_version}",
        operation_type="SKILL_PROMOTE",
        scope={
            "proposal_id": prop.proposal_id,
            "skill_id": prop.skill_id,
            "target_version": prop.target_version,
            "candidate_digest": prop.candidate_digest,
            "verification_id": bundle.verification_id,
        },
        evidence_ids=[bundle.verification_id],
        require_human_approval=False,
    )
    assert promo_dec["approved"]

    # 4. WP-2 Durable Promotion
    promo_res = engine.promote_proposal(
        proposal_id=proposal_id,
        verification_bundle=bundle,
        governance_decision_id=promo_dec["decision_id"],
        require_human_approval=False,
    )
    assert promo_res.promoted, promo_res
    assert "Verified integer paise ledger invariants" in lessons_md.read_text(encoding="utf-8")

    # 5. WP-3 P3 Governed Environment Sync
    digest = compute_file_sha256(skill_md)
    sync_dec = evaluate_governance_approval(
        db_path,
        operation_id="skill.sync:e2e-skill",
        operation_type="SKILL_SYNC",
        scope={
            "skill_id": "e2e-skill",
            "canonical_version": prop.target_version,
            "canonical_digest": digest,
            "target_envs": ["antigravity", "antigravity_ide"],
        },
        evidence_ids=["ev-wp4-sync"],
        require_human_approval=False,
    )
    fake_envs = {"config": cfg, "antigravity": ag, "antigravity_ide": ide}
    with patch.dict(ENVIRONMENTS, fake_envs, clear=True):
        sync_res = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="e2e-skill",
                canonical_version=prop.target_version,
                canonical_digest=digest,
                state_db_path=db_path,
                authorization_decision_id=sync_dec["decision_id"],
                require_human_approval=False,
                governance_verifier=verify_governance_decision_in_db,
            )
        )
    assert sync_res["success"], sync_res
    assert sync_res["results"]["antigravity"] == SyncStatus.SYNCED.value
    assert (ide / "e2e-skill" / "references" / "LESSONS_LEARNED.md").exists()

    # 6. WP-4A Read-Only Lifecycle Inspection (API + CLI)
    snapshot = inspect_learning_lifecycle(db_path, skill_id="e2e-skill")
    assert snapshot["db_exists"] is True
    assert set(INSPECTED_TABLES).issubset(set(snapshot["tables_present"]))
    assert snapshot["counts"]["skill_learning_proposals"] == 1
    assert snapshot["counts"]["skill_promotion_journal"] == 1
    assert snapshot["counts"]["skill_version_history"] == 1
    assert snapshot["counts"]["skill_env_sync_status"] == 2
    assert snapshot["counts"]["skill_quarantine_state"] == 0

    runner = CliRunner()
    cli_res = runner.invoke(
        uniskill_app,
        ["lifecycle-audit", "--state-db", str(db_path), "--skill", "e2e-skill", "--json"],
    )
    assert cli_res.exit_code == 0, cli_res.output
    cli_json = json.loads(cli_res.output)
    assert cli_json["counts"]["skill_promotion_journal"] == 1

    # 7. WP-2 Rollback restores baseline snapshot while preserving history
    rb_res = engine.rollback_version(
        skill_id="e2e-skill",
        target_version=prop.target_version,
        actor_id="operator",
    )
    assert rb_res.promoted is True or rb_res.error_code is None, rb_res
    assert lessons_md.read_text(encoding="utf-8") == baseline_lessons

    # 8. WP-4C Recovery: reconcile_incomplete_promotions() runs cleanly on healthy journal
    rec_res = engine.reconcile_incomplete_promotions()
    assert rec_res.recovered_count == 0
    assert rec_res.quarantined_skills == []


def test_wp4_readonly_inspector_never_creates_missing_db_and_sentinel_drift_isolated(tmp_path: Path) -> None:
    missing_db = tmp_path / "does_not_exist.db"
    snap = inspect_learning_lifecycle(missing_db)
    assert snap["db_exists"] is False
    assert not missing_db.exists()

    # Sentinel drift alert recording remains alert-only
    skills_root = tmp_path / "skills"
    sdir = skills_root / "drift-skill"
    sdir.mkdir(parents=True)
    skill_md = sdir / "SKILL.md"
    skill_md.write_text("---\nname: drift-skill\ndescription: >-\n  Drift.\n---\n", encoding="utf-8")
    handler = SkillsCatalogSentinelHandler(canonical_root=skills_root)
    handler.on_modified(SimpleNamespace(is_directory=False, src_path=str(skill_md)))
    assert len(handler.drift_alerts) == 1
    assert handler.drift_alerts[0]["auto_synced"] is False
