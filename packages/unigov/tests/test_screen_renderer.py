"""Unit tests for UniForge Screen Studio v2 (screen-render & screen-live)."""

from pathlib import Path
from PIL import Image
from typer.testing import CliRunner

from unigov.cli import app
from unigov.screen_renderer import (
    _find_matching_snapshot_tests,
    detect_screenshot_engines,
    diff_screen_images,
    extract_screen_blueprint,
    render_interactive_preview,
    render_screen_bundle,
    render_screen_image,
    setup_screenshot_engine,
    verify_screen_snapshots,
)


def _create_sample_compose_project(root: Path) -> Path:
    theme_dir = root / "app" / "src" / "main" / "java" / "com" / "sample" / "theme"
    ui_dir = root / "app" / "src" / "main" / "java" / "com" / "sample" / "ui"
    comp_dir = ui_dir / "components"
    theme_dir.mkdir(parents=True)
    comp_dir.mkdir(parents=True)
    (root / "settings.gradle.kts").write_text('rootProject.name = "Sample"', encoding="utf-8")

    (theme_dir / "Color.kt").write_text(
        "val TealPrimary = Color(0xFF00897B)\nval AmberWarn = Color(0xFFF59E0B)\n",
        encoding="utf-8",
    )
    (ui_dir / "DashboardUiState.kt").write_text(
        'data class DashboardUiState(val storeName: String = "Sample Store")',
        encoding="utf-8",
    )
    (comp_dir / "HeroNewSaleCard.kt").write_text(
        '@Composable fun HeroNewSaleCard() { Text("START NEW SALE") }',
        encoding="utf-8",
    )
    (comp_dir / "TactileActionGrid.kt").write_text(
        '@Composable fun TactileActionGrid() { Text("Scan Medicine"); Text("Add Stock") }',
        encoding="utf-8",
    )
    screen = ui_dir / "DashboardScreen.kt"
    screen.write_text(
        "@Composable\nfun DashboardScreen(onNavigateToPos: () -> Unit) {\n"
        "  var showScannerSheet by remember { mutableStateOf(false) }\n"
        "  HeroNewSaleCard()\n"
        "  TactileActionGrid()\n"
        "}\n",
        encoding="utf-8",
    )
    return screen


def test_extract_blueprint_and_render_png_jpg_and_interactive_html(tmp_path: Path) -> None:
    screen = _create_sample_compose_project(tmp_path)
    bp = extract_screen_blueprint(screen)

    assert bp.screen_name == "DashboardScreen"
    assert bp.theme_tokens["primary"] == "#00897B"
    assert bp.ui_state_defaults.get("storeName") == "Sample Store"
    assert "Pos" in bp.nav_targets
    assert len(bp.nodes) >= 2

    png_out = tmp_path / "out" / "dash.png"
    jpg_out = tmp_path / "out" / "dash_tab.jpg"
    html_out = tmp_path / "out" / "dash.html"

    render_screen_image(screen, png_out, theme="light", device="phone", engine="ast")
    render_screen_image(screen, jpg_out, theme="dark", device="tablet", engine="ast")
    render_interactive_preview(screen, html_out)

    assert png_out.exists()
    assert jpg_out.exists()
    assert html_out.exists()

    with Image.open(png_out) as im_p:
        assert im_p.size[0] >= 540 and im_p.size[1] >= 1000
    with Image.open(jpg_out) as im_t:
        assert im_t.size[0] >= 1200 and im_t.size[1] >= 800

    html_text = html_out.read_text(encoding="utf-8")
    assert "UniForge Screen Studio" in html_text
    assert "HeroNewSaleCard" in html_text


def test_screen_diff_dpi_aspect_normalization_and_report_pruning(tmp_path: Path) -> None:
    from unigov.db import prune_reports_dir

    ref = tmp_path / "ref.png"
    act = tmp_path / "act.png"
    diff_out = tmp_path / "diff.png"
    Image.new("RGB", (360, 800), (16, 185, 129)).save(ref)
    Image.new("RGB", (1080, 2400), (16, 185, 129)).save(act)

    res = diff_screen_images(ref, act, diff_out_path=diff_out)
    assert res["resized_reference"] is True
    assert res["match_percent"] >= 99.0
    assert diff_out.exists()

    rep_dir = tmp_path / "reports"
    rep_dir.mkdir()
    for i in range(30):
        (rep_dir / f"rep_{i:02d}.json").write_text("{}", encoding="utf-8")
    removed = prune_reports_dir(rep_dir, keep_latest=25)
    assert removed == 5
    assert len(list(rep_dir.iterdir())) == 25


def test_screen_render_and_live_cli_registered() -> None:
    runner = CliRunner()
    assert runner.invoke(app, ["screen-render", "--help"]).exit_code == 0
    assert runner.invoke(app, ["screen-live", "--help"]).exit_code == 0
    assert runner.invoke(app, ["screen-setup", "--help"]).exit_code == 0
    assert runner.invoke(app, ["screen-verify", "--help"]).exit_code == 0
    assert runner.invoke(app, ["screen-diff", "--help"]).exit_code == 0


def test_diff_heatmap_bundle_audit_and_targeted_tests(tmp_path: Path) -> None:
    screen = _create_sample_compose_project(tmp_path)
    test_file = tmp_path / "app" / "src" / "test" / "java" / "com" / "sample" / "ScreenSnapshotTest.kt"
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text(
        "package com.sample\nclass ScreenSnapshotTest {\n    fun captureDashboardScreen() { DashboardScreen() }\n}\n",
        encoding="utf-8",
    )
    matched = _find_matching_snapshot_tests(tmp_path, "DashboardScreen")
    assert matched == ["com.sample.ScreenSnapshotTest"]

    out_png = tmp_path / "out" / "dash_bundle.png"
    bundle = render_screen_bundle(screen, out_png, engine="ast", write_audit=True)
    assert Path(bundle["output_path"]).exists()
    assert Path(bundle["audit_path"]).exists()
    assert bundle["screen_name"] == "DashboardScreen"

    # Visual diff: identical = 100%, altered = <100% + heatmap
    diff_same = diff_screen_images(out_png, out_png, diff_out_path=tmp_path / "out" / "same_diff.png")
    assert diff_same["match_percent"] == 100.0
    assert diff_same["passed"] is True

    altered_png = tmp_path / "out" / "altered.png"
    with Image.open(out_png) as im:
        changed = im.convert("RGB")
        changed.paste((255, 0, 0), [0, 0, changed.width // 2, changed.height // 2])
        changed.save(altered_png)
    diff_changed = diff_screen_images(out_png, altered_png, diff_out_path=tmp_path / "out" / "changed_diff.png")
    assert diff_changed["match_percent"] < 80.0
    assert diff_changed["passed"] is False
    assert Path(diff_changed["diff_image"]).exists()

    # Real snapshot embedded in interactive HTML defaults to Real PNG mode
    snap_dir = tmp_path / "app" / "build" / "outputs" / "roborazzi"
    snap_dir.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (100, 200), (0, 137, 123)).save(snap_dir / "DashboardScreenSnapshot.png")
    html_out = tmp_path / "out" / "studio_real.html"
    render_interactive_preview(screen, html_out)
    html_text = html_out.read_text(encoding="utf-8")
    assert "data:image/png;base64," in html_text
    assert "function toggleSnapshotMode()" in html_text


def test_mcp_screen_tools_and_dead_code_decorator_filter(tmp_path: Path) -> None:
    from unigov.dead_code import DeadCodeScanner
    from unigov.mcp import dispatch_mcp_request

    screen = _create_sample_compose_project(tmp_path)
    out_png = tmp_path / "out" / "mcp_render.png"

    tools_resp = dispatch_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    tool_names = [t["name"] for t in tools_resp["result"]["tools"]]
    assert "unigov_screen_render" in tool_names
    assert "unigov_screen_diff" in tool_names
    assert "unigov_screen_verify" in tool_names

    call_resp = dispatch_mcp_request({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": "unigov_screen_render",
            "arguments": {"screen_file": str(screen), "out_path": str(out_png), "engine": "ast"},
        },
    })
    assert out_png.exists()
    assert '"screen_name": "DashboardScreen"' in call_resp["result"]["content"][0]["text"]

    cli_py = tmp_path / "cli_sample.py"
    cli_py.write_text(
        "@app.command('hello')\ndef hello_cmd():\n    pass\n\ndef test_unit():\n    pass\n",
        encoding="utf-8",
    )
    rep = DeadCodeScanner(tmp_path).scan()
    dead_names = {d.symbol_name for d in rep.dead_symbols}
    assert "hello_cmd" not in dead_names
    assert "test_unit" not in dead_names


def test_setup_and_detect_roborazzi_and_paparazzi(tmp_path: Path) -> None:
    proj_robo = tmp_path / "robo_app"
    (proj_robo / "gradle").mkdir(parents=True)
    (proj_robo / "app").mkdir(parents=True)
    (proj_robo / "settings.gradle.kts").write_text('rootProject.name = "RoboApp"', encoding="utf-8")
    (proj_robo / "gradle" / "libs.versions.toml").write_text("[versions]\n\n[libraries]\n\n[plugins]\n", encoding="utf-8")
    (proj_robo / "app" / "build.gradle.kts").write_text(
        'plugins {\n}\nandroid {\n    namespace = "com.test.robo"\n}\ndependencies {\n}\n',
        encoding="utf-8",
    )

    assert detect_screenshot_engines(proj_robo)["recommended"] == "ast"
    res = setup_screenshot_engine(proj_robo, engine="roborazzi", write=True)
    assert res["engine"] == "roborazzi"
    assert Path(res["starter_test"]).exists()
    info = detect_screenshot_engines(proj_robo)
    assert info["roborazzi"] is True
    assert info["robolectric"] is True
    assert info["recommended"] == "roborazzi"

    # Idempotent second run produces zero changes
    res2 = setup_screenshot_engine(proj_robo, engine="roborazzi", write=True)
    assert res2["changed_files"] == []

    # Paparazzi setup on separate project
    proj_papa = tmp_path / "papa_app"
    (proj_papa / "gradle").mkdir(parents=True)
    (proj_papa / "app").mkdir(parents=True)
    (proj_papa / "settings.gradle.kts").write_text('rootProject.name = "PapaApp"', encoding="utf-8")
    (proj_papa / "gradle" / "libs.versions.toml").write_text("[versions]\n\n[plugins]\n", encoding="utf-8")
    (proj_papa / "app" / "build.gradle.kts").write_text(
        'plugins {\n}\nandroid {\n    namespace = "com.test.papa"\n}\n',
        encoding="utf-8",
    )
    res_p = setup_screenshot_engine(proj_papa, engine="paparazzi", write=True)
    assert Path(res_p["starter_test"]).exists()
    info_p = detect_screenshot_engines(proj_papa)
    assert info_p["paparazzi"] is True
    assert info_p["recommended"] == "paparazzi"

    # Verify fails cleanly when gradlew is absent
    v = verify_screen_snapshots(proj_robo, engine="roborazzi")
    assert v["ok"] is False
    assert v["engine"] == "roborazzi"


def test_extract_screen_blueprint_prefers_screen_stem_over_helper_composable(tmp_path: Path) -> None:
    proj = tmp_path / "app_proj"
    screen_dir = proj / "app" / "src" / "main" / "java" / "com" / "example"
    screen_dir.mkdir(parents=True)
    (proj / "settings.gradle.kts").write_text('rootProject.name = "Example"', encoding="utf-8")
    screen = screen_dir / "DashboardScreen.kt"
    screen.write_text(
        """package com.example

import androidx.compose.runtime.Composable

private enum class Dest {
    Overview;
    @Composable
    fun label(): String = "Overview"
}

@Composable
fun DashboardScreen() {}
""",
        encoding="utf-8",
    )
    bp = extract_screen_blueprint(screen)
    assert bp.screen_name == "DashboardScreen"

