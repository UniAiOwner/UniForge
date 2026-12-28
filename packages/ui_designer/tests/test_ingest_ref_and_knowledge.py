"""Stage 2 Track A Tests: `query_design_knowledge` & `ingest_reference` (Offline `--no-llm`)."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw
from typer.testing import CliRunner

from ui_designer.cli import ui_app
from ui_designer.design_intelligence.decision_engine import query_design_knowledge
from ui_designer.visual_intelligence.ref_ingestor import (
    compute_dct_phash,
    ingest_reference,
)


def test_query_design_knowledge_resolves_exact_index_categories() -> None:
    typo = query_design_knowledge(territory="T1_WARM_EDITORIAL", component_type="typography", max_items=2)
    assert typo["category_id"] == "02_typography_and_numerals"
    assert len(typo["items"]) >= 1

    bento = query_design_knowledge(territory="T1_WARM_EDITORIAL", component_type="bento", max_items=2)
    assert bento["category_id"] == "05_layout_bento_and_spacing"

    chart = query_design_knowledge(territory="T1_WARM_EDITORIAL", component_type="chart", max_items=2)
    assert chart["category_id"] == "09_data_viz_and_financial_ledgers"
    assert len(chart["items"]) >= 1


def test_ingest_ref_app_screenshot_vs_infographic_promo_and_phash_dedup(tmp_path: Path) -> None:
    # 1. Synthetic flat app screenshot with clear high-contrast cards -> SoM enabled
    app_img = Image.new("RGB", (400, 800), (245, 243, 238))
    for y in (60, 260, 480):
        for px in range(24, 376):
            for py in range(y, y + 140):
                app_img.putpixel((px, py), (255, 255, 255) if py > y + 4 else (194, 69, 33))
    app_path = tmp_path / "app_screen.png"
    app_img.save(app_path)

    out_app = tmp_path / "out_app"
    res_app = ingest_reference(
        app_path,
        category_id="05_layout_bento_and_spacing",
        screen_type_hint="app_screenshot",
        out_dir=out_app,
        no_llm=True,
    )
    assert res_app.schema_version == "2.0"
    assert res_app.screen_type == "app_screenshot"
    assert res_app.som_applied is True
    assert len(res_app.regions) >= 1
    assert (out_app / "knowledge_v2.json").is_file()
    assert "canvas" in res_app.oklch_roles
    assert abs(sum(res_app.luminance_60_30_10) - 1.0) <= 0.01

    # 2. Duplicate detection via DCT pHash
    dup_res = ingest_reference(
        app_path,
        screen_type_hint="app_screenshot",
        no_llm=True,
        existing_phashes={res_app.phash: "existing_app_screen"},
    )
    assert dup_res.duplicate_of == "existing_app_screen"

    # 3. Real promotional Instagram slide from categories/ -> bypass SoM
    cat_dir = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "ui_designer"
        / "design_intelligence"
        / "categories"
        / "01_color_and_contrast"
        / "items"
    )
    real_jpg = next(cat_dir.rglob("*.jpg"))
    res_promo = ingest_reference(
        real_jpg,
        category_id="01_color_and_contrast",
        screen_type_hint="infographic_promo",
        no_llm=True,
    )
    assert res_promo.screen_type == "infographic_promo"
    assert res_promo.som_applied is False
    assert res_promo.regions == []
    assert len(res_promo.apca_pairs) >= 1


def test_ingest_ref_cli_no_llm_json(tmp_path: Path) -> None:
    img_path = tmp_path / "cli_sample.png"
    Image.new("RGB", (360, 640), (245, 243, 238)).save(img_path)
    runner = CliRunner()
    result = runner.invoke(
        ui_app,
        ["ingest-ref", str(img_path), "--screen-type", "app_screenshot", "--no-llm", "--json"],
    )
    assert result.exit_code == 0, result.output
    assert '"schema_version": "2.0"' in result.output


def test_ingest_ref_video_ffmpeg_spring_fit(tmp_path: Path) -> None:
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for idx in range(12):
        t = idx / 15.0
        progress = 1.0 - math.exp(-5.0 * t)
        img = Image.new("RGB", (256, 256), (245, 243, 238))
        draw = ImageDraw.Draw(img)
        x_right = int(round(progress * 200))
        if x_right > 0:
            draw.rectangle([0, 64, x_right, 192], fill=(24, 24, 28))
        img.save(frames_dir / f"frame_{idx:04d}.png")

    mp4_path = tmp_path / "slide_in.mp4"
    proc = subprocess.run(
        [
            "/usr/bin/ffmpeg",
            "-y",
            "-framerate",
            "15",
            "-i",
            str(frames_dir / "frame_%04d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert mp4_path.is_file()

    res = ingest_reference(mp4_path, no_llm=True, video=True)
    assert res.motion_spring is not None
    assert "stiffness" in res.motion_spring
    assert "damping_ratio" in res.motion_spring
    assert "duration_ms" in res.motion_spring
    assert res.motion_spring["stiffness"] > 0
    assert 0.0 < res.motion_spring["damping_ratio"] < 1.0
    assert res.motion_spring["duration_ms"] > 0
