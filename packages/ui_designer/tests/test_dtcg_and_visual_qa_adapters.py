"""Tests for W3C DTCG codec and Roborazzi / Playwright+axe-core Visual QA adapters."""

import json
from pathlib import Path
import pytest

from ui_designer.design_system.dtcg_codec import (
    compile_dtcg_to_compose_kotlin,
    export_dtcg_json,
    parse_dtcg_json,
)
from ui_designer.visual_qa.runner_adapters import (
    RunnerState,
    generate_playwright_axe_spec,
    generate_roborazzi_compose_test,
    probe_playwright_axe_runner,
    probe_roborazzi_runner,
    run_roborazzi_verify,
)


def test_dtcg_parse_alias_export_and_compose_compile() -> None:
    dtcg_raw = json.dumps({
        "color": {
            "$type": "color",
            "brand": {"primary": {"$value": "#2563EB", "$description": "Primary brand blue"}},
            "cta": {"$value": "{color.brand.primary}"},
        },
        "spacing": {
            "$type": "dimension",
            "touchMin": {"$value": "48dp"},
        },
    })
    doc = parse_dtcg_json(dtcg_raw)
    assert doc.tokens["color.cta"].resolved_value == "#2563EB"
    assert doc.tokens["spacing.touchMin"].resolved_value == "48dp"

    roundtrip = json.loads(export_dtcg_json(doc))
    assert roundtrip["color"]["brand"]["primary"]["$value"] == "#2563EB"

    kt = compile_dtcg_to_compose_kotlin(doc, package_name="com.uniai.test.theme", object_name="AppTokens")
    assert "package com.uniai.test.theme" in kt
    assert "val ColorCta = Color(0xFF2563EB)" in kt
    assert "val SpacingTouchMin = 48.dp" in kt


def test_dtcg_rejects_cyclic_aliases() -> None:
    cyclic = json.dumps({
        "a": {"$type": "color", "$value": "{b}"},
        "b": {"$type": "color", "$value": "{a}"},
    })
    with pytest.raises(ValueError, match="Cyclic"):
        parse_dtcg_json(cyclic)


def test_roborazzi_and_playwright_axe_adapters(tmp_path: Path) -> None:
    probe = probe_roborazzi_runner(tmp_path)
    assert probe.state == RunnerState.UNAVAILABLE

    fail_run = run_roborazzi_verify(tmp_path)
    assert fail_run.executed is False
    assert fail_run.passed is False

    pw_probe = probe_playwright_axe_runner()
    assert pw_probe.runner == "playwright_axe"

    robo_kt = generate_roborazzi_compose_test("com.uniai.ui", "BillingCard", "billing_card")
    assert "captureRoboImage(\"billing_card.png\")" in robo_kt

    pw_spec = generate_playwright_axe_spec("http://localhost:3000", "home")
    assert "AxeBuilder" in pw_spec
    assert "toHaveScreenshot('home.png')" in pw_spec
