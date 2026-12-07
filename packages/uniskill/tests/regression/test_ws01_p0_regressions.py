import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from uniskill.cli import app
from uniskill.economizer import economize_skill
from uniskill.elevate import elevate_skill_to_100_percent
from uniskill.linter import lint_skill_content


class TestWS01P0Regressions(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner()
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
        conn.execute(
            """
            CREATE TABLE skill_lifecycle_events (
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
        self.skill_file = self.base / "generic-skill" / "SKILL.md"
        self.skill_file.parent.mkdir()
        self.skill_file.write_text(
            "---\nname: generic-skill\ndescription: >-\n  Generic skill.\n---\n# Generic\nBody.\n",
            encoding="utf-8",
        )
        conn.execute(
            "INSERT INTO skills_catalog (id, name, category, description, version, sha256_hash, file_path) "
            "VALUES ('generic-skill', 'generic-skill', 'General', 'Generic skill', '2026.1', 'h0', ?)",
            (str(self.skill_file),),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_linter_unpacks_vehicle_metaphor_tuple_correctly(self):
        bad_term = "fl" + "eet"
        content = (
            "---\nname: test-skill\ndescription: >-\n  Test desc.\n---\n"
            f"Manage the entire {bad_term} from one console.\n"
        )
        issues = lint_skill_content(content, "test-skill")
        nomen = [i for i in issues if i["rule_id"] == "CONST-NOMEN-001"]
        self.assertEqual(len(nomen), 1)
        self.assertEqual(nomen[0]["severity"], "CRITICAL")
        self.assertIn(f"'{bad_term}'", nomen[0]["name"])
        self.assertNotIn("Manage the entire", nomen[0]["name"])

    def test_elevate_refuses_unverified_stub_and_sync_failure(self):
        res = elevate_skill_to_100_percent(
            "Quantum hyperdrive telemetry stabilization",
            target_skill_name="generic-skill",
            db_path=self.db_path,
        )
        self.assertFalse(res["success"])
        self.assertLess(res["final_score"], 100.0)
        self.assertNotIn("Synthesized SOTA Production Implementation", self.skill_file.read_text(encoding="utf-8"))

    def test_cli_doctor_exits_nonzero_on_parity_drift(self):
        with patch("uniskill.cli.DEFAULT_SKILLS_ROOT", self.base), patch(
            "uniskill.cli.DEFAULT_DB_PATH", self.db_path
        ), patch("uniskill.cli.get_catalog_stats", return_value={"total_skills": 5}), patch(
            "uniskill.cli.audit_triple_env_parity",
            return_value={
                "total_skills": 5,
                "in_sync_count": 4,
                "parity_percentage": 80.0,
                "mismatches": [{"skill": "x", "target_env": "antigravity", "issue": "HASH_MISMATCH"}],
                "missing_in_targets": [],
            },
        ):
            result = self.runner.invoke(app, ["doctor"])
        self.assertEqual(result.exit_code, 1)
        self.assertIn("1 hash mismatch(es)", result.output)

    def test_cli_audit_exits_nonzero_on_violations(self):
        with patch("uniskill.cli.list_skills", return_value=[{"name": "bad", "file_path": str(self.base / "missing.md")}]), patch(
            "uniskill.cli.validate_skill_file", return_value={"valid": False, "errors": ["Missing"]}
        ):
            result = self.runner.invoke(app, ["audit"])
        self.assertEqual(result.exit_code, 1)

    def test_economizer_labels_estimation_and_handles_empty_body(self):
        empty_md = self.base / "empty.md"
        empty_md.write_text("---\nname: empty\ndescription: >-\n  Empty.\n---\n", encoding="utf-8")
        res = economize_skill(str(empty_md))
        self.assertEqual(res["token_estimation_method"], "char_div_4_heuristic")
        self.assertFalse(res["token_count_is_exact"])
        self.assertGreaterEqual(res["compression_percentage"], 0.0)
