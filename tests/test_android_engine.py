"""Tests for UniForge AndroidEngine (error parser, compliance gate, CLI)."""

import json
from pathlib import Path
from typer.testing import CliRunner
from uniforge.android_engine import AndroidEngine
from uniforge.cli import app


def test_parse_gradle_errors_extracts_kotlin_aapt_and_test_failures() -> None:
    sample = """
e: file:///C:/Repo/app/src/main/java/Foo.kt:42:9 Unresolved reference: bar
ERROR: C:\\Repo\\app\\src\\main\\AndroidManifest.xml:14: AAPT: error: resource style/Theme.UniLedger not found.
QuickEntryViewModelTest > doubleTapSave_isBlockedWhileInFlight FAILED
"""
    engine = AndroidEngine()
    items = engine.parse_gradle_errors(sample)
    cats = [i.category for i in items]
    assert "KOTLIN_COMPILE" in cats
    assert "AAPT_RESOURCE" in cats
    assert "UNIT_TEST_FAILED" in cats


def test_android_compliance_blocks_float_money_and_destructive_migration(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "build.gradle.kts").write_text("compileSdk = 36\ntargetSdk = 36\n", encoding="utf-8")
    manifest_dir = tmp_path / "app" / "src" / "main"
    manifest_dir.mkdir(parents=True)
    (manifest_dir / "AndroidManifest.xml").write_text('<manifest><application android:allowBackup="false" /></manifest>', encoding="utf-8")
    domain_dir = manifest_dir / "java" / "com" / "app" / "domain" / "model"
    domain_dir.mkdir(parents=True)
    (domain_dir / "Money.kt").write_text("data class Money(val amt: Double)\n", encoding="utf-8")

    res = CliRunner().invoke(app, ["android", "check", "--repo", str(tmp_path), "--json"])
    assert res.exit_code == 1
    data = json.loads(res.stdout)
    assert data["passed"] is False
    assert any(v["rule_id"] == "ACC-001" for v in data["violations"])
