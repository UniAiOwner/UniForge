import tempfile
import unittest
from pathlib import Path

from typer.testing import CliRunner

from unigov.cli import app
from unigov.db import get_db
from unigov.system_blueprint import (
    BlueprintCriticError,
    build_system_blueprint,
    publish_system_blueprint,
    reconcile_system_blueprint,
    run_stage0_probe,
)


class TestSystemBlueprintEngine(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        (self.root / "src" / "demo").mkdir(parents=True)
        (self.root / "tests").mkdir()
        (self.root / "src" / "demo" / "engine.py").write_text(
            "class TrustGate:\n    def evaluate(self):\n        return True\n",
            encoding="utf-8",
        )
        (self.root / "tests" / "test_engine.py").write_text(
            "def test_ok():\n    assert True\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_stage0_probe_and_deterministic_blueprint(self):
        baseline = run_stage0_probe(self.root)
        self.assertIn("src/demo/engine.py", baseline.source_files)
        self.assertIn("tests/test_engine.py", baseline.test_files)
        self.assertGreaterEqual(baseline.ast_symbol_count, 2)

        spec = build_system_blueprint(topic="Trust Engine", project_root=self.root, use_llm=False)
        self.assertEqual(len(spec.workstreams), 4)
        self.assertTrue(len(spec.invariants) >= 3)
        self.assertTrue(len(spec.threat_model) >= 3)
        self.assertTrue(len(spec.release_gates) >= 4)

    def test_pre_lock_critic_blocks_cycles_and_bad_verify_cmd(self):
        spec = build_system_blueprint(topic="Cycle Test", project_root=self.root)
        spec.workstreams[0].depends_on = [spec.workstreams[1].ws_id]
        with self.assertRaises(BlueprintCriticError):
            publish_system_blueprint(spec, project_root=self.root)

        spec2 = build_system_blueprint(topic="Bad Cmd", project_root=self.root)
        spec2.workstreams[0].verify_cmd = "'unclosed quote"
        with self.assertRaises(BlueprintCriticError):
            publish_system_blueprint(spec2, project_root=self.root)

    def test_idempotent_reingest_preserves_completed_and_reconciles(self):
        spec = build_system_blueprint(topic="Billing Guard", project_root=self.root)
        res = publish_system_blueprint(spec, project_root=self.root, ingest_to_db=True)
        first_ws = spec.workstreams[0].ws_id
        self.assertEqual(res["task_statuses"][first_ws], "READY")

        # Mark first workstream COMPLETED in DB
        conn = get_db(self.root, require_init=False)
        with conn:
            conn.execute("UPDATE tasks SET status = 'COMPLETED' WHERE task_id = ?", (first_ws,))
        conn.close()

        # Re-ingest must preserve COMPLETED
        res2 = publish_system_blueprint(spec, project_root=self.root, ingest_to_db=True)
        self.assertEqual(res2["task_statuses"][first_ws], "COMPLETED")

        md_path = reconcile_system_blueprint(Path(res2["json_path"]), project_root=self.root)
        self.assertIn(f"| `{first_ws}` |", md_path.read_text(encoding="utf-8"))
        self.assertIn("`COMPLETED`", md_path.read_text(encoding="utf-8"))

    def test_cli_blueprint_system_mode(self):
        runner = CliRunner()
        res = runner.invoke(
            app,
            ["blueprint", "Auth Hardening", "--dir", str(self.root), "--mode", "system", "--no-llm"],
        )
        self.assertEqual(res.exit_code, 0, res.output)
        self.assertTrue((self.root / "PLANNING" / "AUTH_HARDENING_BLUEPRINT.md").exists())
        self.assertTrue((self.root / "PLANNING" / "AUTH_HARDENING_BLUEPRINT.blueprint.json").exists())
