"""Integration tests for products/unidesign <-> packages/ui_designer bridge."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
UI_DESIGNER_SRC = REPO_ROOT / "packages" / "ui_designer" / "src"
for candidate in (str(REPO_ROOT), str(UI_DESIGNER_SRC)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

from integrations.unidesign import (  # noqa: E402
    DEFAULT_TOKENS_PATH,
    UniDesignBridge,
    compile_unidesign_compose_tokens,
    load_unidesign_tokens,
    to_dtcg_document,
    verify_contrast_pairs,
)


def test_unidesign_tokens_json_parses_and_converts_to_dtcg() -> None:
    assert DEFAULT_TOKENS_PATH.is_file(), f"Missing token registry: {DEFAULT_TOKENS_PATH}"
    registry = load_unidesign_tokens()
    assert registry.name == "UniDesign Warm Editorial"
    assert registry.version == "0.3.0"
    assert "light" in registry.themes and "dark" in registry.themes
    assert registry.themes["light"]["color"]["primary"] == "#C24521"
    assert registry.themes["dark"]["color"]["primary"] == "#FF9E7D"

    doc = to_dtcg_document(registry)
    assert "color.light.primary" in doc.tokens
    assert doc.tokens["color.light.primary"].resolved_value == "#C24521"
    assert "dimension.radius.md" in doc.tokens
    assert doc.tokens["dimension.radius.md"].resolved_value == "14dp"
    assert "duration.motion.standard" in doc.tokens
    assert doc.tokens["duration.motion.standard"].resolved_value == "200ms"


def test_unidesign_bridge_compose_emission_and_contrast_verification() -> None:
    bridge = UniDesignBridge()
    report = bridge.verify_and_report()
    assert report.all_passed, f"Contrast failures: {[r for r in report.results if not r.passed]}"
    assert report.total_contrast_pairs == len(load_unidesign_tokens().contrast_pairs)
    assert report.light_color_count > 0
    assert report.dark_color_count > 0

    kotlin_src = compile_unidesign_compose_tokens(bridge.load())
    assert "package com.unidesign.showcase.ui.theme" in kotlin_src
    assert "object UniDesignGeneratedTokens" in kotlin_src
    assert "Color(0xFFC24521)" in kotlin_src


def test_verify_contrast_pairs_matches_declared_ratios() -> None:
    registry = load_unidesign_tokens()
    results = verify_contrast_pairs(registry)
    assert len(results) == len(registry.contrast_pairs)
    assert all(r.passed for r in results)


def test_zero_cycles_into_packages_ui_designer() -> None:
    ui_designer_dir = REPO_ROOT / "packages" / "ui_designer" / "src" / "ui_designer"
    for py_file in sorted(ui_designer_dir.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("integrations.unidesign"), (
                        f"Cycle detected in {py_file}: import {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("integrations.unidesign"), (
                    f"Cycle detected in {py_file}: from {node.module}"
                )
