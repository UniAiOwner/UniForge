"""Tests for static accessibility analysis reusing P1 color_engine."""

from __future__ import annotations

import json
from typing import Any, Dict

from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import LayerId, LayerStatus
from ui_designer.verification.accessibility import AccessibilityStaticAnalyzer


def _contract(tabular: bool = True, rtl: bool = True) -> UniDesignContract:
    payload: Dict[str, Any] = {
        "contract_version": "1.0",
        "contract_id": "udc.a11y.test.v1",
        "product_context": {"project_name": "A11yTest"},
        "design_tokens": {"tabular_numerals_required": tabular},
        "architecture": {"applicable_layers": [layer.value for layer in LayerId], "excluded_layers": {}},
        "states": ["loading", "content"],
        "accessibility": {"touch_target_min_dp": 48, "min_contrast_ratio": 4.5, "rtl_required": rtl},
    }
    return UniDesignContract.model_validate(payload)


def test_token_contrast_pass_fail_and_unverified_dynamic() -> None:
    analyzer = AccessibilityStaticAnalyzer()
    c = _contract()

    low_contrast = json.dumps(
        {
            "light": {"surface": "#FFFFFF", "text_primary": "#CBD5E1", "text_secondary": "#0F172A", "primary": "#0F766E", "on_primary": "#FFFFFF", "error": "#DC2626"},
            "dark": {"surface": "#111827", "text_primary": "#F8FAFC", "text_secondary": "#CBD5E1", "primary": "#2DD4BF", "on_primary": "#0F172A", "error": "#F87171"},
        }
    )
    findings = analyzer.analyze_tokens_contrast([("design_tokens.json", low_contrast, "abc")], c)
    assert len(findings) == 1
    assert findings[0].rule_id == "UD-L13-002"
    assert findings[0].status == LayerStatus.FAIL

    dynamic_tokens = json.dumps({"light": {"surface": "@color/bg", "text_primary": "#111111"}})
    dyn_findings = analyzer.analyze_tokens_contrast([("design_tokens.json", dynamic_tokens, "def")], c)
    assert len(dyn_findings) == 1
    assert dyn_findings[0].status == LayerStatus.UNVERIFIED


def test_kotlin_accessibility_catches_48dp_semantics_rtl_and_typography() -> None:
    analyzer = AccessibilityStaticAnalyzer()
    c = _contract(tabular=True, rtl=True)
    bad_kt = """
    @Composable
    fun BadScreen() {
        Text("Total price: 100", fontSize = 14.dp)
        Row(horizontalArrangement = Arrangement.Left) {
            IconButton(onClick = {}, modifier = Modifier.size(32.dp)) {
                Icon(Icons.Default.Delete, contentDescription = null)
            }
        }
    }
    """
    res = analyzer.analyze_kotlin_accessibility([("BadScreen.kt", bad_kt, "h1")], c)
    l03_rules = {f.rule_id for f in res[LayerId.L03]}
    l09_rules = {f.rule_id for f in res[LayerId.L09]}
    l13_rules = {f.rule_id for f in res[LayerId.L13]}
    assert "UD-L03-001" in l03_rules
    assert "UD-L03-002" in l03_rules
    assert "UD-L09-001" in l09_rules
    assert "UD-L13-001" in l13_rules
    assert "UD-L13-003" in l13_rules
