"""Tests for UniForge DesignEngine, DesignLearningEngine, WCAG math, and Screen Studio compatibility."""

import json
from pathlib import Path
from typer.testing import CliRunner

from uniforge.cli import app
from uniforge.design_engine import (
    DesignEngine,
    DesignLearningEngine,
    contrast_ratio,
    ensure_contrast,
)
from uniforge.design_engine_learning import DesignLearningEngine as DirectLearningEngine
from uniforge.design_engine_models import ARCHETYPE_PRESETS, DesignAuditReport
from unigov.screen_renderer import extract_screen_blueprint, render_screen_image


def test_wcag_contrast_math_and_auto_heal() -> None:
    # Black on white is 21:1
    assert contrast_ratio("#000000", "#FFFFFF") == 21.0
    # Light gray on white fails 4.5:1; ensure_contrast heals it
    assert contrast_ratio("#CBD5E1", "#FFFFFF") < 4.5
    healed = ensure_contrast("#CBD5E1", "#FFFFFF", min_ratio=4.5)
    assert contrast_ratio(healed, "#FFFFFF") >= 4.5


def test_design_learner_offline_and_html_extraction(tmp_path: Path) -> None:
    learner = DesignLearningEngine(tmp_path)
    res = learner.learn_curated(offline_seed_only=True)
    assert res["seeded_baselines"] >= 2
    assert res["total_patterns"] >= 2

    # Repeated run must deduplicate cleanly
    res2 = learner.learn_curated(offline_seed_only=True)
    assert res2["seeded_baselines"] == 0
    assert res2["total_patterns"] == res["total_patterns"]

    # HTML extraction
    card = learner._extract_pattern_from_text(
        "<html><title>M3 Expressive</title><body>WCAG contrast spring tokens #0F766E</body></html>",
        title="M3 Expressive",
        domain="MOBILE_UI",
        source_url="https://m3.material.io",
    )
    assert "#0F766E" in card.palette_hints
    assert len(card.layout_rules) >= 2


def test_design_engine_generate_compose_and_render_with_screen_studio(tmp_path: Path) -> None:
    runner = CliRunner()
    res = runner.invoke(
        app,
        [
            "design",
            "generate",
            "Offline-first mobile shop POS billing app",
            "--repo",
            str(tmp_path),
            "--name",
            "ShopPOS",
            "--stack",
            "kotlin_android",
            "--json",
        ],
    )
    assert res.exit_code == 0
    data = json.loads(res.stdout)
    assert data["spec"]["archetype"] == "TACTILE_SHOP_POS"
    assert data["audit"]["passed"] is True
    assert (tmp_path / "design_tokens.json").is_file()

    screen_kt = tmp_path / "app" / "src" / "main" / "java" / "com" / "uniforge" / "ui" / "HomeDashboard.kt"
    theme_dir = tmp_path / "app" / "src" / "main" / "java" / "com" / "uniforge" / "ui" / "theme"
    assert screen_kt.is_file()
    assert (theme_dir / "Type.kt").is_file()
    assert (theme_dir / "Motion.kt").is_file()
    assert (theme_dir / "Theme.kt").is_file()
    assert "fontFeatureSettings" in (theme_dir / "Type.kt").read_text(encoding="utf-8")
    screen_txt = screen_kt.read_text(encoding="utf-8")
    assert "BoxWithConstraints" in screen_txt
    assert "ModalBottomSheet" in screen_txt
    assert "UiScreenState.Loading" in screen_txt
    assert len(data["spec"]["learned_rules"]) >= 1

    bp = extract_screen_blueprint(screen_kt)
    assert bp.screen_name == "HomeDashboard"

    png_out = tmp_path / "preview.png"
    render_screen_image(screen_kt, png_out, engine="ast")
    assert png_out.is_file()


def test_design_audit_repo_catches_missing_weight_and_48dp(tmp_path: Path) -> None:
    ui_dir = tmp_path / "app" / "src" / "main" / "java" / "ui"
    ui_dir.mkdir(parents=True)
    (ui_dir / "BrokenScreen.kt").write_text(
        "@Composable fun BrokenScreen() { Row() { Text(\"Long\"); Button(onClick = {}) { Text(\"Go\") } } }\n",
        encoding="utf-8",
    )
    rep = DesignEngine(tmp_path).audit_repo_ui()
    assert rep.passed is False
    assert any("48.dp" in v for v in rep.violations)
    assert any("weight(1f)" in v for v in rep.violations)


def test_design_cli_learn_knowledge_and_audit(tmp_path: Path) -> None:
    runner = CliRunner()
    assert runner.invoke(app, ["design", "learn", "--repo", str(tmp_path), "--offline-only", "--json"]).exit_code == 0
    k_res = runner.invoke(app, ["design", "knowledge", "--repo", str(tmp_path), "--json"])
    assert k_res.exit_code == 0
    assert len(json.loads(k_res.stdout)) >= 2
    assert runner.invoke(app, ["design", "audit", "Pharmacy inventory app", "--json"]).exit_code == 0


def test_design_engine_submodules_direct_contract(tmp_path: Path) -> None:
    assert "TACTILE_SHOP_POS" in ARCHETYPE_PRESETS
    audit = DesignAuditReport(target=str(tmp_path), passed=True)
    assert audit.passed is True
    assert DirectLearningEngine is DesignLearningEngine
    assert DirectLearningEngine(tmp_path).load_patterns(include_global=False) == []

