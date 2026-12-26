"""Tests for UniForge AndroidEngine (error parser, compliance gate, CLI)."""

import json
from pathlib import Path
from typer.testing import CliRunner
from uniforge.android_engine import AndroidEngine
from uniforge.android_engine_adb import audit_uiautomator_xml
from uniforge.android_engine_models import ToolchainInfo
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


def test_uiautomator_audit_detects_small_touch_target_and_overlap() -> None:
    xml = """
    <hierarchy rotation="0">
      <node clickable="true" resource-id="btn_ok" bounds="[0,0][200,200]" />
      <node clickable="true" resource-id="btn_tiny" bounds="[150,150][210,210]" />
    </hierarchy>
    """
    count, touch_v, overlap_v = AndroidEngine.audit_uiautomator_xml(xml, density_dpi=420)
    assert count == 2
    assert any("btn_tiny" in v for v in touch_v)
    assert len(overlap_v) == 1


def test_build_heal_rolls_back_when_errors_do_not_decrease(tmp_path: Path) -> None:
    import subprocess
    from uniforge.android_engine import AndroidBuildReport, GradleErrorItem

    subprocess.run(["git", "init"], cwd=str(tmp_path), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(tmp_path), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=str(tmp_path), capture_output=True, check=True)
    target = tmp_path / "Broken.kt"
    target.write_text("val orig = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(tmp_path), capture_output=True, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(tmp_path), capture_output=True, check=True)

    engine = AndroidEngine()

    def _bad_patch(_errs):
        target.write_text("val broken_patch = 2\n", encoding="utf-8")
        return True

    def _fake_build(_root, task):
        return AndroidBuildReport(
            repo_root=str(tmp_path),
            task=task,
            passed=False,
            exit_code=1,
            duration_sec=0.1,
            errors=[GradleErrorItem(category="KOTLIN_COMPILE", message="Unresolved ref")],
        )

    rep = engine.build_heal(tmp_path, max_attempts=3, patch_fn=_bad_patch, build_fn=_fake_build)
    assert rep.healed is False
    assert rep.rolled_back is True
    assert target.read_text(encoding="utf-8") == "val orig = 1\n"


def test_release_check_verifies_minify_and_gitignore(tmp_path: Path) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "build.gradle.kts").write_text("buildTypes { release { isMinifyEnabled = true } }\n", encoding="utf-8")
    (tmp_path / "app" / "google-services.json").write_text("{}", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("google-services.json\n", encoding="utf-8")

    rep = AndroidEngine().release_check(tmp_path)
    assert rep.passed is True
    assert rep.minify_enabled is True


def test_android_engine_submodules_direct_contract() -> None:
    info = ToolchainInfo(ready=False)
    assert info.ready is False
    xml = '<hierarchy><node clickable="true" resource-id="btn" bounds="[0,0][40,40]" /></hierarchy>'
    count, touch_v, overlap_v = audit_uiautomator_xml(xml, density_dpi=160)
    assert count == 1
    assert len(touch_v) == 1
    assert overlap_v == []

