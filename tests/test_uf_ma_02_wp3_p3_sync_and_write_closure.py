"""UF-MA-02 WP-3 P3: Adversarial & Regression Tests for Sync & Write Closure (N04..N07, N13)."""

from __future__ import annotations

import inspect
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
from uniskill.elevate import elevate_skill_to_100_percent
from uniskill.forge import synthesize_new_skill
from uniskill.promotion_engine import DurablePromotionEngine, SyncStatus
from uniskill.registry import compute_file_sha256
from uniskill.sync import (
    ENVIRONMENTS,
    EnvironmentSyncRequest,
    request_environment_sync,
    sync_all_skills_across_environments,
    sync_skill_to_all_environments,
)
from uniskill.upgrader import upgrade_skill_file


def _init_catalog_and_gov_db(db_path: Path, skill_name: str, skill_file: Path, desc: str = "Demo skill.") -> None:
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
        CREATE TABLE IF NOT EXISTS skill_lifecycle_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            skill_name TEXT NOT NULL,
            diff_summary TEXT,
            sha256_before TEXT,
            sha256_after TEXT,
            status TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    sha = compute_file_sha256(skill_file) if skill_file.exists() else "0" * 64
    conn.execute(
        """
        INSERT OR REPLACE INTO skills_catalog
        (id, name, category, description, version, sha256_hash, status, file_path)
        VALUES (?, ?, 'Software Architecture', ?, '2026.1', ?, 'ACTIVE', ?)
        """,
        (skill_name, skill_name, desc, sha, str(skill_file)),
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# P3-A: Sentinel Alert-Only Tests (N04 / N04a..d)
# ---------------------------------------------------------------------------

def test_p3a_sentinel_records_drift_without_auto_sync(tmp_path: Path) -> None:
    skills_root = tmp_path / "skills"
    skill_dir = skills_root / "alpha-skill"
    skill_dir.mkdir(parents=True)
    skill_md = skill_dir / "SKILL.md"
    skill_md.write_text("---\nname: alpha-skill\ndescription: >-\n  Initial.\n---\n# Body\n", encoding="utf-8")

    # Ensure sentinel module has no sync_skill_to_all_environments reference
    import unigov.sentinel as sentinel_mod
    sentinel_src = inspect.getsource(sentinel_mod)
    assert "sync_skill_to_all_environments" not in sentinel_src

    handler = SkillsCatalogSentinelHandler(canonical_root=skills_root)
    # Modify file manually -> triggers MODIFIED drift alert
    skill_md.write_text("---\nname: alpha-skill\ndescription: >-\n  Manual edit.\n---\n# Edited\n", encoding="utf-8")
    handler.on_modified(SimpleNamespace(is_directory=False, src_path=str(skill_md)))
    handler.on_created(SimpleNamespace(is_directory=False, src_path=str(skill_md)))
    # Duplicate event for same digest should deduplicate
    handler.on_modified(SimpleNamespace(is_directory=False, src_path=str(skill_md)))

    assert len(handler.drift_alerts) >= 2
    mod_alert = handler.drift_alerts[0]
    assert mod_alert["skill_id"] == "alpha-skill"
    assert mod_alert["event_type"] == "MODIFIED"
    assert mod_alert["observed_digest"] == compute_file_sha256(skill_md)
    assert mod_alert["auto_synced"] is False

    # Deleted file -> triggers DELETED drift alert with observed_digest="MISSING"
    skill_md.unlink()
    handler.on_deleted(SimpleNamespace(is_directory=False, src_path=str(skill_md)))
    del_alert = handler.drift_alerts[-1]
    assert del_alert["event_type"] == "DELETED"
    assert del_alert["observed_digest"] == "MISSING"
    assert del_alert["auto_synced"] is False


# ---------------------------------------------------------------------------
# P3-B: Periodic Monitor Alert-Only Verification
# ---------------------------------------------------------------------------

def test_p3b_unigov_monitor_loop_never_auto_syncs() -> None:
    import unigov.cli as unigov_cli
    import unigov.cli_commands.execution_and_watch as exec_watch

    combined_src = inspect.getsource(unigov_cli) + "\n" + inspect.getsource(exec_watch)
    assert "sync_all_skills_across_environments" not in combined_src
    assert "PARITY_DRIFT_OBSERVED" in combined_src


# ---------------------------------------------------------------------------
# P3-C & P3-D: Governed Sync Wrapper & CLI (N13a..g)
# ---------------------------------------------------------------------------

def test_p3c_sync_fails_closed_on_missing_or_human_gated_auth(tmp_path: Path) -> None:
    cfg = tmp_path / "cfg"
    ag = tmp_path / "ag"
    ide = tmp_path / "ide"
    (cfg / "demo-skill").mkdir(parents=True)
    ag.mkdir(parents=True)
    ide.mkdir(parents=True)
    skill_md = cfg / "demo-skill" / "SKILL.md"
    skill_md.write_text("---\nname: demo-skill\ndescription: >-\n  Demo.\n---\n", encoding="utf-8")

    db_path = tmp_path / "state.db"
    _init_catalog_and_gov_db(db_path, "demo-skill", skill_md)
    digest = compute_file_sha256(skill_md)

    fake_envs = {"config": cfg, "antigravity": ag, "antigravity_ide": ide}
    with patch.dict(ENVIRONMENTS, fake_envs, clear=True):
        # 1. Missing auth in legacy wrapper
        ok, msg = sync_skill_to_all_environments("demo-skill", source_env="config", db_path=db_path)
        assert not ok
        assert "SYNC_AUTHORIZATION_REQUIRED" in msg

        # 2. Bulk sync fails closed without auth
        bulk_res = sync_all_skills_across_environments(source_env="config", db_path=db_path)
        assert not bulk_res["success"]
        assert any("SYNC_AUTHORIZATION_REQUIRED" in e for e in bulk_res["errors"])

        # 3. Path traversal rejected
        bad_path_res = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="../escape",
                state_db_path=db_path,
                authorization_decision_id="fake",
                require_human_approval=False,
            )
        )
        assert not bad_path_res["success"]
        assert "PATH_CONFINEMENT_VIOLATION" in bad_path_res["error"]

        # 4. Canonical digest mismatch rejected
        mismatch_res = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="demo-skill",
                canonical_digest="deadbeef" * 8,
                state_db_path=db_path,
                authorization_decision_id="fake",
                require_human_approval=False,
            )
        )
        assert not mismatch_res["success"]
        assert "CANONICAL_DIGEST_MISMATCH" in mismatch_res["error"]

        # 5. Human-gated sync stays AUTHORIZATION_PENDING
        pending_res = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="demo-skill",
                canonical_digest=digest,
                state_db_path=db_path,
                authorization_decision_id="fake",
                require_human_approval=True,
            )
        )
        assert not pending_res["success"]
        assert pending_res["status"] == "AUTHORIZATION_PENDING"

        # 6. Forged decision_id rejected
        forged_res = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="demo-skill",
                canonical_digest=digest,
                state_db_path=db_path,
                authorization_decision_id="gov-forged-123",
                require_human_approval=False,
            )
        )
        assert not forged_res["success"]
        assert forged_res["status"] == "REJECTED"

        # 7. Authorized policy decision succeeds & records per-env SYNCED status
        dec = evaluate_governance_approval(
            db_path,
            operation_id="skill.sync:demo-skill",
            operation_type="SKILL_SYNC",
            scope={
                "skill_id": "demo-skill",
                "canonical_version": "1.0.0",
                "canonical_digest": digest,
                "target_envs": ["antigravity", "antigravity_ide"],
            },
            evidence_ids=["ev-sync-1"],
            require_human_approval=False,
        )
        assert dec["approved"]
        ok_res = request_environment_sync(
            EnvironmentSyncRequest(
                skill_id="demo-skill",
                canonical_digest=digest,
                state_db_path=db_path,
                authorization_decision_id=dec["decision_id"],
                require_human_approval=False,
                governance_verifier=verify_governance_decision_in_db,
            )
        )
        assert ok_res["success"], ok_res
        assert ok_res["results"]["antigravity"] == SyncStatus.SYNCED.value
        assert ok_res["results"]["antigravity_ide"] == SyncStatus.SYNCED.value

        engine = DurablePromotionEngine(db_path, cfg)
        statuses = {s.environment_name: s for s in engine.list_env_sync_status("demo-skill")}
        assert statuses["antigravity"].sync_status == SyncStatus.SYNCED
        assert statuses["antigravity_ide"].sync_status == SyncStatus.SYNCED


def test_p3d_cli_sync_requires_skill_and_decision_id_and_preserves_learn_cmd(tmp_path: Path) -> None:
    runner = CliRunner()
    # Missing --skill / --decision-id fails
    res_missing = runner.invoke(uniskill_app, ["sync"])
    assert res_missing.exit_code != 0

    # Forged decision fails closed with exit code 1
    cfg = tmp_path / "cfg"
    (cfg / "cli-skill").mkdir(parents=True)
    skill_md = cfg / "cli-skill" / "SKILL.md"
    skill_md.write_text("---\nname: cli-skill\ndescription: >-\n  CLI.\n---\n", encoding="utf-8")
    db_path = tmp_path / "state.db"
    _init_catalog_and_gov_db(db_path, "cli-skill", skill_md)

    fake_envs = {"config": cfg, "antigravity": tmp_path / "ag", "antigravity_ide": tmp_path / "ide"}
    with patch.dict(ENVIRONMENTS, fake_envs, clear=True):
        res_forged = runner.invoke(
            uniskill_app,
            ["sync", "--skill", "cli-skill", "--decision-id", "forged", "--state-db", str(db_path)],
        )
        assert res_forged.exit_code == 1

    # P2 learn_cmd still exists in uniskill CLI
    cmd_names = [c.name or c.callback.__name__ for c in uniskill_app.registered_commands]
    assert "learn" in cmd_names or "learn_cmd" in cmd_names


# ---------------------------------------------------------------------------
# P3-E: Forge Initial-Creation & Overwrite Protection (N05a..g)
# ---------------------------------------------------------------------------

def test_p3e_forge_blocks_overwrite_traversal_and_auto_sync(tmp_path: Path) -> None:
    skills_dir = tmp_path / "skills"
    skills_dir.mkdir()
    db_path = tmp_path / "state.db"
    _init_catalog_and_gov_db(db_path, "seed-skill", skills_dir / "seed-skill" / "SKILL.md")

    # 1. Path traversal blocked
    ok_trav, msg_trav, _ = synthesize_new_skill(
        skill_name="../escape",
        description="Bad skill.",
        category="Testing",
        target_root=skills_dir,
        db_path=db_path,
    )
    assert not ok_trav

    # 2. New skill creation succeeds with synced=False
    ok_new, msg_new, det_new = synthesize_new_skill(
        skill_name="fresh-forge-skill",
        description="Freshly synthesized skill.",
        category="Software Architecture",
        target_root=skills_dir,
        db_path=db_path,
    )
    assert ok_new, msg_new
    assert det_new["synced"] is False

    # 3. Overwrite of existing canonical skill is strictly prohibited
    ok_dup, msg_dup, det_dup = synthesize_new_skill(
        skill_name="fresh-forge-skill",
        description="Overwrite attempt.",
        category="Software Architecture",
        target_root=skills_dir,
        db_path=db_path,
    )
    assert not ok_dup
    assert "EXISTING_SKILL_OVERWRITE_PROHIBITED" in msg_dup

    # 4. Opt-in sync=True fails closed without state_db_path + authorization_decision_id
    ok_sync, msg_sync, det_sync = synthesize_new_skill(
        skill_name="fresh-forge-skill-2",
        description="Another skill.",
        category="Software Architecture",
        target_root=skills_dir,
        db_path=db_path,
        sync=True,
    )
    assert not ok_sync
    assert det_sync["synced"] is False
    assert "SYNC_AUTHORIZATION_REQUIRED" in msg_sync


# ---------------------------------------------------------------------------
# P3-F & P3-G: Upgrader & Elevate Governed Proposal Routing (N06, N07)
# ---------------------------------------------------------------------------

def test_p3f_upgrader_never_direct_writes_and_fails_closed_on_auto_promote(tmp_path: Path) -> None:
    skills_dir = tmp_path / "skills"
    sdir = skills_dir / "legacy-up"
    sdir.mkdir(parents=True)
    skill_md = sdir / "SKILL.md"
    orig = "---\nname: legacy-up\ndescription: Coordinates an aircraft cluster.\n---\n# Old\n"
    skill_md.write_text(orig, encoding="utf-8")

    db_path = tmp_path / "state.db"
    _init_catalog_and_gov_db(db_path, "legacy-up", skill_md)

    ok, msg, details = upgrade_skill_file(
        skill_md,
        db_path=db_path,
        state_db_path=db_path,
        canonical_root=skills_dir,
        auto_promote=True,
        require_human_approval=True,
    )
    assert ok, msg
    assert details["promoted"] is False
    assert details["synced"] is False
    assert details["error_code"] == "MISSING_VERIFICATION_BINDING"
    assert skill_md.read_text(encoding="utf-8") == orig
    assert Path(details["staged_path"]).exists()


def test_p3g_elevate_never_direct_writes_and_fails_closed_on_auto_promote(tmp_path: Path) -> None:
    skills_dir = tmp_path / "skills"
    sdir = skills_dir / "camera1-to-camerax"
    sdir.mkdir(parents=True)
    skill_md = sdir / "SKILL.md"
    orig = (
        "---\nname: camera1-to-camerax\ndescription: >-\n"
        "  Migrates Camera1 to CameraX.\n---\n# CameraX\nBasic migration.\n"
    )
    skill_md.write_text(orig, encoding="utf-8")

    db_path = tmp_path / "state.db"
    _init_catalog_and_gov_db(db_path, "camera1-to-camerax", skill_md, desc="Migrates Camera1 to CameraX.")

    res = elevate_skill_to_100_percent(
        "How do I setup 60 FPS barcode scanning in Jetpack Compose using CameraX and ML Kit?",
        target_skill_name="camera1-to-camerax",
        db_path=db_path,
        state_db_path=db_path,
        canonical_root=skills_dir,
        auto_promote=True,
        require_human_approval=True,
    )
    assert res["success"], res
    assert res["promoted"] is False
    assert res["synced"] is False
    assert res["error_code"] == "MISSING_VERIFICATION_BINDING"
    assert skill_md.read_text(encoding="utf-8") == orig
    assert Path(res["staged_path"]).exists()
