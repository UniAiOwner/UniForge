"""Unit tests for UniForge / UniGov Researcher."""

from pathlib import Path
from typer.testing import CliRunner

from unigov.cli import app
from unigov.researcher import audit_latest_standards, run_research, scan_project_stack


def test_researcher_detects_android_and_python_upgrades(tmp_path: Path) -> None:
    app_dir = tmp_path / "admin-app" / "app"
    app_dir.mkdir(parents=True)
    (app_dir / "build.gradle.kts").write_text(
        'plugins {\n    id("com.android.application")\n    id("kotlin-kapt")\n}\n'
        "android {\n    compileSdk = 34\n    defaultConfig { targetSdk = 34 }\n"
        "    buildTypes { release { isMinifyEnabled = false } }\n"
        "    compileOptions { sourceCompatibility = JavaVersion.VERSION_17 }\n}\n",
        encoding="utf-8",
    )
    (tmp_path / "requirements.txt").write_text("fastapi==0.104.1\npydantic==2.5.0\n", encoding="utf-8")

    stack = scan_project_stack(tmp_path)
    assert len(stack["android_modules"]) == 1
    assert stack["python_deps"]["fastapi"] == "0.104.1"

    findings = audit_latest_standards(stack, online=False)
    targets = {f["target"] for f in findings}
    assert "KSP2 (com.google.devtools.ksp)" in targets
    assert "targetSdk 35+ (Android 15/16)" in targets
    assert "Java 21 LTS" in targets
    assert "R8 isMinifyEnabled = true" in targets

    res = run_research(project_root=tmp_path, topic="Upgrade Audit", online=False, write_report=True)
    report_file = tmp_path / "PLANNING" / "RESEARCH_LATEST_STANDARDS.md"
    assert report_file.exists()
    assert res["report_path"] == str(report_file)
    assert "KSP2" in report_file.read_text(encoding="utf-8")


def test_research_cli_registered() -> None:
    runner = CliRunner()
    r = runner.invoke(app, ["research", "--help"])
    assert r.exit_code == 0
    assert "--online" in r.output
