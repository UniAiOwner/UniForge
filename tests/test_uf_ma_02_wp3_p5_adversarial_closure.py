"""UF-MA-02 WP-3 P5 (+ P4 compatibility regression): Cross-Component Adversarial & Security Tests."""

from __future__ import annotations

import hashlib
import os
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from unigov.governance_approvals import (
    ensure_governance_approval_schema,
    evaluate_governance_approval,
    verify_governance_decision_in_db,
)
from unigov.sentinel import auto_heal_file
from uniskill.cli import app as uniskill_app
from uniskill.forge import synthesize_new_skill
from uniskill.learning_lifecycle import (
    EpisodeObservationRef,
    LearningLifecycleError,
    LearningProposalLedger,
    LearningProposalStatus,
)
from uniskill.promotion_engine import DurablePromotionEngine
from uniskill.registry import compute_file_sha256
from uniskill.sync import (
    ENVIRONMENTS,
    EnvironmentSyncRequest,
    request_environment_sync,
)
from univerify.artifact_verifier import (
    ArtifactExpectation,
    ArtifactOperation,
    ArtifactVerificationVerdict,
    TestExemptionPolicy,
    TrustedExecutionContext,
    TrustedTaskExpectationSpec,
    verify_execution_artifacts,
)


def _setup_skill_and_db(tmp_path: Path, skill_id: str = "sec-skill"):
    cfg = tmp_path / "cfg"
    ag = tmp_path / "ag"
    ide = tmp_path / "ide"
    sdir = cfg / skill_id
    (sdir / "references").mkdir(parents=True)
    ag.mkdir(parents=True)
    ide.mkdir(parents=True)

    skill_md = sdir / "SKILL.md"
    skill_md.write_text(
        f"---\nname: {skill_id}\ndescription: >-\n  Security test skill.\n---\n# {skill_id}\n",
        encoding="utf-8",
    )
    lessons = sdir / "references" / "LESSONS_LEARNED.md"
    lessons.write_text("# Lessons\nBaseline lesson.\n", encoding="utf-8")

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
            version TEXT NOT NULL DEFAULT '2026.1',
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
        VALUES (?, ?, 'Security', 'Security test skill.', '2026.1', ?, 'ACTIVE', ?)
        """,
        (skill_id, skill_id, compute_file_sha256(skill_md), str(skill_md)),
    )
    conn.commit()
    conn.close()
    return cfg, ag, ide, skill_md, lessons, db_path


def _stage_and_bind_proposal(
    db_path: Path,
    cfg: Path,
    skill_id: str = "sec-skill",
    lesson_text: str = "### Verified Lesson\nUse fail-closed checks.\n",
):
    ledger = LearningProposalLedger(db_path)
    obs = [
        EpisodeObservationRef(
            episode_id=f"ep-{hashlib.sha256(lesson_text.encode()).hexdigest()[:8]}",
            source_component="uniskill.cli",
            error_category="DEV_LOG",
            failure_signature="sig-1",
        )
    ]
    prop = ledger.create_proposal(
        skill_id=skill_id,
        baseline_version="1.0.0",
        target_version="1.0.1",
        candidate_lesson=lesson_text,
        source_component="uniskill.cli",
        observations=obs,
    )
    engine = DurablePromotionEngine(db_path, cfg, governance_verifier=verify_governance_decision_in_db)
    cand_path = engine.stage_candidate_artifact(prop.proposal_id)

    ver_id = f"ver-{prop.proposal_id}"
    ws_id = f"ws-{skill_id}"
    ctx = TrustedExecutionContext(
        execution_id="exec-1",
        workspace_id=ws_id,
        workspace_root=str(cand_path.parent),
        producer_id="uniforge-live-exec",
        correlation_id="corr-1",
    )
    spec = TrustedTaskExpectationSpec(
        task_id=prop.proposal_id,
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
        reason="Markdown lesson candidate verified via artifact digest & screening.",
        governance_decision_id="pol-exempt-1",
        policy_authorized=True,
        scope=prop.proposal_id,
    )
    bundle = verify_execution_artifacts(
        verification_id=ver_id,
        exec_context=ctx,
        task_spec=spec,
        test_exemption=exemption,
    )
    assert bundle.verdict == ArtifactVerificationVerdict.VERIFIED
    ledger.attach_verification_binding(
        proposal_id=prop.proposal_id,
        verification_id=bundle.verification_id,
        verification_bundle_digest=bundle.bundle_digest,
        workspace_identity=bundle.workspace_id,
        verifier_producer_id="univerify-gatekeeper",
        verdict=bundle.verdict.value,
        candidate_digest=prop.candidate_digest,
    )
    return ledger, engine, prop, cand_path, bundle


# ---------------------------------------------------------------------------
# P4 Compatibility Regression Tests (Sentinel + CLI ensure)
# ---------------------------------------------------------------------------

def test_p4_sentinel_self_heal_uses_governed_upgrader_without_crashing(tmp_path: Path) -> None:
    sdir = tmp_path / "skills" / "broken-skill"
    sdir.mkdir(parents=True)
    skill_md = sdir / "SKILL.md"
    # Missing valid YAML frontmatter description -> invalid SKILL.md
    orig = "---\nname: broken-skill\n---\n# Body\n"
    skill_md.write_text(orig, encoding="utf-8")

    res = auto_heal_file(skill_md, workspace_root=tmp_path)
    assert res["healed"] is False
    assert "proposal_id" in res
    assert skill_md.read_text(encoding="utf-8") == orig


def test_p4_cli_ensure_truthfully_reports_staged_proposal(tmp_path: Path) -> None:
    cfg, _ag, _ide, skill_md, _lessons, db_path = _setup_skill_and_db(tmp_path, "camera1-to-camerax")
    runner = CliRunner()
    with patch("uniskill.cli.elevate_skill_to_100_percent") as mock_el:
        mock_el.return_value = {
            "success": True,
            "skill_name": "camera1-to-camerax",
            "initial_score": 3.2,
            "final_score": 6.1,
            "status": "CLASSIFIED",
            "proposal_id": "prop-demo-1",
            "gaps_resolved": ["barcode"],
            "sha256_before": "aaaa1111",
            "sha256_after": "aaaa1111",
            "promoted": False,
            "sync_status": "PENDING_GOVERNED_SYNC",
            "reading_directive": "read_file Path='staged'",
        }
        res = runner.invoke(uniskill_app, ["ensure", "60 FPS barcode CameraX", "--skill", "camera1-to-camerax"])
        assert res.exit_code == 0, res.output
        assert "PROPOSAL STAGED" in res.output
        assert "PERFECT 100% ALIGNMENT" not in res.output


# ---------------------------------------------------------------------------
# P5.1 Filesystem Attack Tests
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad_id", ["../escape", "/abs/path", "a/../../b", "bad\\slash", "null\x00byte"])
def test_p5_filesystem_traversal_and_bad_skill_ids_rejected(tmp_path: Path, bad_id: str) -> None:
    cfg, ag, ide, _skill_md, _lessons, db_path = _setup_skill_and_db(tmp_path)
    fake_envs = {"config": cfg, "antigravity": ag, "antigravity_ide": ide}
    with patch.dict(ENVIRONMENTS, fake_envs, clear=True):
        sync_res = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id=bad_id,
                state_db_path=db_path,
                authorization_decision_id="any",
                require_human_approval=False,
            )
        )
        assert not sync_res["success"]
        assert "PATH_CONFINEMENT_VIOLATION" in sync_res["error"]

    ok_forge, _msg_forge, _det = synthesize_new_skill(
        skill_name=bad_id,
        description="Traversal test",
        category="Security",
        target_root=cfg,
        db_path=db_path,
    )
    assert not ok_forge


def test_p5_symlink_escape_rejected_on_stage_and_sync(tmp_path: Path) -> None:
    cfg, ag, ide, _skill_md, _lessons, db_path = _setup_skill_and_db(tmp_path)
    outside = tmp_path / "outside_secret"
    outside.mkdir()
    escape_link = cfg / "escape-skill"
    os.symlink(outside, escape_link)

    engine = DurablePromotionEngine(db_path, cfg, governance_verifier=verify_governance_decision_in_db)
    with pytest.raises(LearningLifecycleError, match="SYMLINK_ESCAPE"):
        engine._confine_skill_dir("escape-skill")

    # Missing canonical file fails closed on sync
    fake_envs = {"config": cfg, "antigravity": ag, "antigravity_ide": ide}
    with patch.dict(ENVIRONMENTS, fake_envs, clear=True):
        res_missing = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="nonexistent-skill",
                state_db_path=db_path,
                authorization_decision_id="any",
                require_human_approval=False,
            )
        )
        assert not res_missing["success"]
        assert "missing" in res_missing["error"].lower()


# ---------------------------------------------------------------------------
# P5.2 Authorization & P5.5 Human Gate Attack Tests
# ---------------------------------------------------------------------------

def test_p5_authorization_attacks_and_human_gate_fail_closed(tmp_path: Path) -> None:
    cfg, ag, ide, skill_md, lessons, db_path = _setup_skill_and_db(tmp_path)
    _ledger, engine, prop, _cand_path, bundle = _stage_and_bind_proposal(db_path, cfg)

    # 1. Human-gated promotion stays AUTHORIZATION_PENDING
    res_human = engine.promote_proposal(
        proposal_id=prop.proposal_id,
        verification_bundle=bundle,
        governance_decision_id="gov-any",
        require_human_approval=True,
    )
    assert not res_human.promoted
    assert res_human.status == LearningProposalStatus.AUTHORIZATION_PENDING
    assert res_human.error_code == "AUTHORIZATION_PENDING"

    # 2. Forged / nonexistent decision_id rejected
    res_forged = engine.promote_proposal(
        proposal_id=prop.proposal_id,
        verification_bundle=bundle,
        governance_decision_id="gov-forged-999",
        require_human_approval=False,
    )
    assert not res_forged.promoted

    # 3. Wrong operation_id / scope rejected
    wrong_dec = evaluate_governance_approval(
        db_path,
        operation_id="skill.promote:other-skill@9.9.9",
        operation_type="SKILL_PROMOTE",
        scope={"proposal_id": prop.proposal_id, "skill_id": "other-skill"},
        evidence_ids=[bundle.verification_id],
        require_human_approval=False,
    )
    res_wrong_scope = engine.promote_proposal(
        proposal_id=prop.proposal_id,
        verification_bundle=bundle,
        governance_decision_id=wrong_dec["decision_id"],
        require_human_approval=False,
    )
    assert not res_wrong_scope.promoted

    # 4. Revoked decision rejected
    digest = compute_file_sha256(skill_md)
    fake_envs = {"config": cfg, "antigravity": ag, "antigravity_ide": ide}
    sync_dec = evaluate_governance_approval(
        db_path,
        operation_id="skill.sync:sec-skill",
        operation_type="SKILL_SYNC",
        scope={
            "skill_id": "sec-skill",
            "canonical_version": "1.0.0",
            "canonical_digest": digest,
            "target_envs": ["antigravity", "antigravity_ide"],
        },
        evidence_ids=["ev-sync-1"],
        require_human_approval=False,
    )
    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE governance_policy_decisions SET policy_status = 'REVOKED' WHERE decision_id = ?",
        (sync_dec["decision_id"],),
    )
    conn.commit()
    conn.close()

    with patch.dict(ENVIRONMENTS, fake_envs, clear=True):
        res_revoked = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="sec-skill",
                canonical_digest=digest,
                state_db_path=db_path,
                authorization_decision_id=sync_dec["decision_id"],
                require_human_approval=False,
                governance_verifier=verify_governance_decision_in_db,
            )
        )
        assert not res_revoked["success"]
        assert res_revoked["status"] == "REJECTED"


# ---------------------------------------------------------------------------
# P5.3 Verification Attack & P5.4 Concurrency / TOCTOU Tests
# ---------------------------------------------------------------------------

def test_p5_verification_tamper_and_toctou_blocked(tmp_path: Path) -> None:
    cfg, _ag, _ide, _skill_md, lessons, db_path = _setup_skill_and_db(tmp_path)
    orig_lessons = lessons.read_text(encoding="utf-8")
    _ledger, engine, prop, cand_path, bundle = _stage_and_bind_proposal(db_path, cfg)

    dec = evaluate_governance_approval(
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

    # Forged verification_id rejected
    tampered_bundle = bundle.model_copy(update={"verification_id": "ver-forged"})
    res_forged_ver = engine.promote_proposal(
        proposal_id=prop.proposal_id,
        verification_bundle=tampered_bundle,
        governance_decision_id=dec["decision_id"],
        require_human_approval=False,
    )
    assert not res_forged_ver.promoted
    assert res_forged_ver.error_code == "EVIDENCE_BINDING_MISMATCH"

    # Candidate file tampered after verification (TOCTOU) -> blocked before canonical replace
    cand_path.write_text("### Tampered\nMalicious change after verification.\n", encoding="utf-8")
    res_toctou = engine.promote_proposal(
        proposal_id=prop.proposal_id,
        verification_bundle=bundle,
        governance_decision_id=dec["decision_id"],
        require_human_approval=False,
    )
    assert not res_toctou.promoted
    assert lessons.read_text(encoding="utf-8") == orig_lessons


def test_p5_concurrent_sync_and_toctou_canonical_mutation(tmp_path: Path) -> None:
    cfg, ag, ide, skill_md, _lessons, db_path = _setup_skill_and_db(tmp_path)
    digest = compute_file_sha256(skill_md)
    dec = evaluate_governance_approval(
        db_path,
        operation_id="skill.sync:sec-skill",
        operation_type="SKILL_SYNC",
        scope={
            "skill_id": "sec-skill",
            "canonical_version": "1.0.0",
            "canonical_digest": digest,
            "target_envs": ["antigravity", "antigravity_ide"],
        },
        evidence_ids=["ev-conc-1"],
        require_human_approval=False,
    )
    fake_envs = {"config": cfg, "antigravity": ag, "antigravity_ide": ide}

    barrier = threading.Barrier(2)

    def _worker():
        barrier.wait(timeout=5)
        return request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="sec-skill",
                canonical_digest=digest,
                state_db_path=db_path,
                authorization_decision_id=dec["decision_id"],
                require_human_approval=False,
                governance_verifier=verify_governance_decision_in_db,
            )
        )

    with patch.dict(ENVIRONMENTS, fake_envs, clear=True):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: _worker(), range(2)))

    assert all(r["success"] for r in results)
    assert (ag / "sec-skill" / "SKILL.md").read_text(encoding="utf-8") == skill_md.read_text(encoding="utf-8")

    # Mutate canonical SKILL.md after decision -> digest mismatch fails closed
    skill_md.write_text("---\nname: sec-skill\ndescription: >-\n  Mutated.\n---\n", encoding="utf-8")
    with patch.dict(ENVIRONMENTS, fake_envs, clear=True):
        res_mut = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="sec-skill",
                canonical_digest=digest,
                state_db_path=db_path,
                authorization_decision_id=dec["decision_id"],
                require_human_approval=False,
                governance_verifier=verify_governance_decision_in_db,
            )
        )
    assert not res_mut["success"]
    assert "CANONICAL_DIGEST_MISMATCH" in res_mut["error"]
