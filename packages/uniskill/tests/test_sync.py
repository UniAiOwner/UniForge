import unittest
import tempfile
import sqlite3
from pathlib import Path
from unittest.mock import patch
from uniskill.registry import compute_file_sha256
from uniskill.sync import audit_triple_env_parity, sync_skill_to_all_environments
from unigov.governance_approvals import (
    ensure_governance_approval_schema,
    evaluate_governance_approval,
    verify_governance_decision_in_db,
)


class TestSync(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        base = Path(self.temp_dir.name)
        self.config = base / "config" / "skills"
        self.antigravity = base / "antigravity" / "skills"
        self.antigravity_ide = base / "antigravity-ide" / "skills"

        self.config.mkdir(parents=True)
        self.antigravity.mkdir(parents=True)
        self.antigravity_ide.mkdir(parents=True)

        self.db_path = base / "state.db"
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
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
        """)
        conn.commit()
        conn.close()

        # Create sample skill in config
        s = self.config / "test-sync-skill"
        s.mkdir()
        (s / "SKILL.md").write_text("---\nname: test-sync-skill\ndescription: >-\n  Sync test.\n---\n")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_sync_and_audit(self):
        mock_envs = {
            "config": self.config,
            "antigravity": self.antigravity,
            "antigravity_ide": self.antigravity_ide,
        }
        with patch("uniskill.sync.ENVIRONMENTS", mock_envs):
            # Initially missing in targets
            audit_before = audit_triple_env_parity()
            self.assertEqual(audit_before["parity_percentage"], 0.0)

            # Fail closed without authorization
            unauth_ok, unauth_msg = sync_skill_to_all_environments("test-sync-skill", source_env="config", db_path=self.db_path)
            self.assertFalse(unauth_ok)
            self.assertIn("SYNC_AUTHORIZATION_REQUIRED", unauth_msg)

            # Authorize via UniGov policy decision (machine-scoped, require_human_approval=False)
            conn = sqlite3.connect(self.db_path)
            ensure_governance_approval_schema(conn)
            conn.commit()
            conn.close()
            digest = compute_file_sha256(self.config / "test-sync-skill" / "SKILL.md")
            dec = evaluate_governance_approval(
                self.db_path,
                operation_id="skill.sync:test-sync-skill",
                operation_type="SKILL_SYNC",
                scope={
                    "skill_id": "test-sync-skill",
                    "canonical_version": "1.0.0",
                    "canonical_digest": digest,
                    "target_envs": ["antigravity", "antigravity_ide"],
                },
                evidence_ids=["ev-sync-test-1"],
                require_human_approval=False,
            )
            self.assertTrue(dec["approved"])

            # Authorized Sync
            ok, msg = sync_skill_to_all_environments(
                "test-sync-skill",
                source_env="config",
                db_path=self.db_path,
                state_db_path=self.db_path,
                authorization_decision_id=dec["decision_id"],
                require_human_approval=False,
                governance_verifier=verify_governance_decision_in_db,
            )
            self.assertTrue(ok, msg)

            # After sync: 100% parity
            audit_after = audit_triple_env_parity()
            self.assertEqual(audit_after["parity_percentage"], 100.0)
            self.assertEqual(audit_after["in_sync_count"], 1)


if __name__ == "__main__":
    unittest.main()
