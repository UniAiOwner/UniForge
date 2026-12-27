"""Integration tests for products/unidesign <-> packages/ui_designer bridge."""

from __future__ import annotations

import ast
import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
UI_DESIGNER_SRC = REPO_ROOT / "packages" / "ui_designer" / "src"
for candidate in (str(REPO_ROOT), str(UI_DESIGNER_SRC)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

from ui_designer.core.intelligence_models import ComponentSpec  # noqa: E402
from ui_designer.design_system.component_registry import ComponentRegistry  # noqa: E402
from ui_designer.design_system.token_engine import _flatten_tokens  # noqa: E402

from integrations.unidesign import (  # noqa: E402
    DEFAULT_CATALOGUE_PATH,
    DEFAULT_TOKENS_PATH,
    UniDesignBridge,
    UniDesignTypographyRole,
    build_ui_designer_component_registry,
    compile_unidesign_compose_tokens,
    load_unidesign_catalogue,
    load_unidesign_tokens,
    to_dtcg_dict,
    to_dtcg_document,
    to_ui_designer_component_specs,
    verify_contrast_pairs,
)


def _load_generate_shared_contracts():
    tools_path = REPO_ROOT / "products" / "unidesign" / "tools" / "generate_shared_contracts.py"
    spec = importlib.util.spec_from_file_location("unidesign_generate_shared_contracts", tools_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def test_full_token_parity_between_unidesign_json_and_dtcg() -> None:
    raw = json.loads(DEFAULT_TOKENS_PATH.read_text(encoding="utf-8"))
    registry = load_unidesign_tokens()
    dtcg_dict = to_dtcg_dict(registry)
    doc = to_dtcg_document(registry)
    flattened = _flatten_tokens(dtcg_dict)

    assert set(doc.tokens.keys()) == set(flattened.keys())

    expected_count = 0
    for theme_name, sections in raw["themes"].items():
        for token_name, hex_val in sections["color"].items():
            key = f"color.{theme_name}.{token_name}"
            assert key in doc.tokens
            assert doc.tokens[key].token_type == "color"
            assert doc.tokens[key].resolved_value == hex_val
            expected_count += 1

    for token_name, dp_val in raw["shape"]["radiusDp"].items():
        key = f"dimension.radius.{token_name}"
        assert doc.tokens[key].token_type == "dimension"
        assert doc.tokens[key].resolved_value == f"{dp_val}dp"
        expected_count += 1

    for token_name, dp_val in raw["spacing"]["valuesDp"].items():
        key = f"dimension.spacing.{token_name}"
        assert doc.tokens[key].token_type == "dimension"
        assert doc.tokens[key].resolved_value == f"{dp_val}dp"
        expected_count += 1

    for token_name, dp_val in raw["elevation"]["levelDp"].items():
        key = f"dimension.elevation.{token_name}"
        assert doc.tokens[key].token_type == "dimension"
        assert doc.tokens[key].resolved_value == f"{dp_val}dp"
        expected_count += 1

    for token_name, ms_val in raw["motion"]["durationMs"].items():
        key = f"duration.motion.{token_name}"
        assert doc.tokens[key].token_type == "duration"
        assert doc.tokens[key].resolved_value == f"{ms_val}ms"
        expected_count += 1

    assert len(doc.tokens) == expected_count

    for role_name, role_spec in raw["typography"]["roles"].items():
        parsed_role = UniDesignTypographyRole.model_validate(role_spec)
        assert parsed_role.lineHeightSp >= parsed_role.sizeSp, (
            f"Typography role {role_name} has lineHeightSp < sizeSp"
        )

    kotlin_src = compile_unidesign_compose_tokens(registry)
    for theme_name, sections in raw["themes"].items():
        for hex_val in sections["color"].values():
            expected_color = f"Color(0xFF{hex_val.lstrip('#').upper()})"
            assert expected_color in kotlin_src, f"Missing {theme_name} color {expected_color}"


def test_component_contract_conformance_with_ui_designer() -> None:
    assert DEFAULT_CATALOGUE_PATH.is_file(), f"Missing catalogue: {DEFAULT_CATALOGUE_PATH}"
    catalogue = load_unidesign_catalogue()
    specs = to_ui_designer_component_specs(catalogue)

    assert len(specs) == len(catalogue.components)
    assert all(isinstance(spec, ComponentSpec) for spec in specs)

    registry = build_ui_designer_component_registry(catalogue)
    assert isinstance(registry, ComponentRegistry)
    registered_ids = [comp.component_id for comp in registry.list_components()]
    expected_ids = sorted(comp.component_id for comp in catalogue.components)
    assert registered_ids == expected_ids

    for spec in specs:
        assert spec.component_type in {"atom", "molecule", "organism"}
        assert spec.min_touch_target_dp >= 48
        assert len(spec.variants) >= 1
        assert len(spec.states) >= 2
        assert len(spec.platforms) >= 1

    errors = UniDesignBridge().validate_component_conformance()
    assert errors == [], f"Component token_refs failed conformance: {errors}"


def test_generate_shared_contracts_outputs_in_sync_with_tokens_and_catalogue() -> None:
    gen = _load_generate_shared_contracts()

    assert gen.OUT_TS.is_file(), f"Missing generated TS contracts: {gen.OUT_TS}"
    assert gen.OUT_CSS.is_file(), f"Missing generated CSS tokens: {gen.OUT_CSS}"
    assert gen.OUT_KT.is_file(), f"Missing generated Kotlin contracts: {gen.OUT_KT}"

    assert gen.OUT_TS.read_text(encoding="utf-8") == gen.generate_ts(), (
        "sdk/web/src/generated_contracts.ts is out of sync with generate_shared_contracts.py"
    )
    assert gen.OUT_CSS.read_text(encoding="utf-8") == gen.generate_css(), (
        "sdk/web/src/unidesign.tokens.css is out of sync with generate_shared_contracts.py"
    )
    assert gen.OUT_KT.read_text(encoding="utf-8") == gen.generate_kotlin(), (
        "GeneratedSharedContracts.kt is out of sync with generate_shared_contracts.py"
    )


def test_generate_shared_contracts_embeds_exact_unidesign_tokens() -> None:
    gen = _load_generate_shared_contracts()
    tokens_raw = json.loads(DEFAULT_TOKENS_PATH.read_text(encoding="utf-8"))
    catalogue_raw = json.loads(DEFAULT_CATALOGUE_PATH.read_text(encoding="utf-8"))

    ts_text = gen.OUT_TS.read_text(encoding="utf-8")
    css_text = gen.OUT_CSS.read_text(encoding="utf-8")
    kt_text = gen.OUT_KT.read_text(encoding="utf-8")

    for role in tokens_raw["themes"]["light"]["color"]:
        assert f'"{role}"' in ts_text
        assert f'"{role}"' in kt_text
    for role in tokens_raw["themes"]["dark"]["color"]:
        assert f'"{role}"' in ts_text
        assert f'"{role}"' in kt_text

    for hex_val in tokens_raw["themes"]["light"]["color"].values():
        assert hex_val in css_text
        assert hex_val in ts_text
    for hex_val in tokens_raw["themes"]["dark"]["color"].values():
        assert hex_val in css_text
        assert hex_val in ts_text

    for radius_key, radius_val in tokens_raw["shape"]["radiusDp"].items():
        assert f"--uni-radius-{radius_key}: {radius_val}px;" in css_text
        assert f'"{radius_key}"' in kt_text

    for motion_key, motion_val in tokens_raw["motion"]["durationMs"].items():
        assert f"--uni-motion-{motion_key}: {motion_val}ms;" in css_text

    for comp in catalogue_raw["components"]:
        comp_id = comp["component_id"]
        assert f'"{comp_id}"' in ts_text
        assert f'"{comp_id}"' in kt_text
