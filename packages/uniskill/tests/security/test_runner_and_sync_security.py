import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import uniskill.runner as runner_mod
from uniskill import sync as sync_mod
from uniskill.runner import configure_uniexec_adapter, run_skill_script


class TestRunnerAndSyncSecurity(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)
        self.db_path = self.base / "state.db"

        conn = sqlite3.connect(self.db_path)
        conn.execute(
            """
            CREATE TABLE skills_catalog (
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

        skill_dir = self.base / "sec-skill"
        skill_dir.mkdir()
        skill_file = skill_dir / "SKILL.md"
        skill_file.write_text("---\nname: sec-skill\ndescription: >-\n  Security test skill.\n---\n")
        scripts_dir = skill_dir / "scripts"
        scripts_dir.mkdir()
        (scripts_dir / "ok.py").write_text("print('ok')\n")
        (self.base / "outside.py").write_text("print('escaped')\n")

        conn.execute(
            "INSERT INTO skills_catalog (id, name, category, description, version, sha256_hash, file_path) "
            "VALUES ('sec-skill', 'sec-skill', 'Security', 'Security test skill', '2026.1', 'h1', ?)",
            (str(skill_file),),
        )
        conn.commit()
        conn.close()
        configure_uniexec_adapter(None)

    def tearDown(self):
        configure_uniexec_adapter(None)
        self.temp_dir.cleanup()

    def test_runner_has_no_subprocess_import(self):
        runner_src = Path(runner_mod.__file__).read_text(encoding="utf-8")
        self.assertNotIn("import subprocess", runner_src)
        self.assertNotIn("subprocess.run", runner_src)

    def test_runner_fails_closed_without_uniexec_adapter(self):
        res = run_skill_script("sec-skill", "ok.py", db_path=self.db_path)
        self.assertFalse(res["success"])
        self.assertTrue(res["blocked"])
        self.assertEqual(res["error_code"], "NO_UNIEXEC_ADAPTER")

    def test_runner_blocks_path_traversal_and_absolute_paths(self):
        res_rel = run_skill_script("sec-skill", "../../outside.py", db_path=self.db_path)
        self.assertFalse(res_rel["success"])
        self.assertTrue(res_rel["blocked"])

        res_abs = run_skill_script("sec-skill", str(self.base / "outside.py"), db_path=self.db_path)
        self.assertFalse(res_abs["success"])
        self.assertTrue(res_abs["blocked"])

    def test_sync_rollback_preserves_target_on_integrity_failure(self):
        cfg = self.base / "env_config"
        ag = self.base / "env_ag"
        ide = self.base / "env_ide"
        for d in (cfg / "demo-skill", ag / "demo-skill", ide / "demo-skill"):
            d.mkdir(parents=True)

        (cfg / "demo-skill" / "SKILL.md").write_text("new-content", encoding="utf-8")
        (ag / "demo-skill" / "SKILL.md").write_text("previous-valid-content", encoding="utf-8")
        (ide / "demo-skill" / "SKILL.md").write_text("previous-valid-content", encoding="utf-8")

        fake_envs = {"config": cfg, "antigravity": ag, "antigravity_ide": ide}

        def _corrupt_manifest(directory: Path):
            if ".tmp_sync_" in directory.name:
                return {"SKILL.md": "corrupted-digest"}
            return sync_mod.compute_file_sha256(directory / "SKILL.md") and {
                "SKILL.md": sync_mod.compute_file_sha256(directory / "SKILL.md")
            }

        from unigov.governance_approvals import (
            ensure_governance_approval_schema,
            evaluate_governance_approval,
            verify_governance_decision_in_db,
        )

        conn = sqlite3.connect(self.db_path)
        ensure_governance_approval_schema(conn)
        conn.commit()
        conn.close()
        digest = sync_mod.compute_file_sha256(cfg / "demo-skill" / "SKILL.md")
        dec = evaluate_governance_approval(
            self.db_path,
            operation_id="skill.sync:demo-skill",
            operation_type="SKILL_SYNC",
            scope={
                "skill_id": "demo-skill",
                "canonical_version": "1.0.0",
                "canonical_digest": digest,
                "target_envs": ["antigravity", "antigravity_ide"],
            },
            evidence_ids=["ev-sync-sec-1"],
            require_human_approval=False,
        )

        with patch.dict(sync_mod.ENVIRONMENTS, fake_envs, clear=True):
            with patch("uniskill.sync._compute_dir_manifest", side_effect=_corrupt_manifest):
                ok, msg = sync_mod.sync_skill_to_all_environments(
                    "demo-skill",
                    source_env="config",
                    db_path=self.db_path,
                    state_db_path=self.db_path,
                    authorization_decision_id=dec["decision_id"],
                    require_human_approval=False,
                    governance_verifier=verify_governance_decision_in_db,
                )
        self.assertFalse(ok)
        self.assertIn("Integrity verification failed in staging directory", msg)
        self.assertEqual((ag / "demo-skill" / "SKILL.md").read_text(encoding="utf-8"), "previous-valid-content")
