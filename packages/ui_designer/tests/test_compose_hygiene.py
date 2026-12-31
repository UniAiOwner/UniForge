"""Tests for Phase 3: Design DNA, multi-line <48dp, ComposeHygieneAnalyzer, PsychologyRubricScore & DesignEngine."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pytest
from pydantic import ValidationError

from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import LayerId, LayerStatus, ProductContext
from ui_designer.verification.accessibility import AccessibilityStaticAnalyzer
from ui_designer.verification.compose_hygiene import ComposeHygieneAnalyzer
from ui_designer.verification.layer_audit import LayerAuditEngine
from uniforge.design_engine import DesignEngine


def _contract(
    *,
    feedback_channel: str = "snackbar",
    positive_dna: list[str] | None = None,
    forbidden_dna: list[str] | None = None,
) -> UniDesignContract:
    payload: Dict[str, Any] = {
        "contract_version": "1.0",
        "contract_id": "udc.hygiene.test.v1",
        "product_context": {
            "project_name": "RetailPosApp",
            "domain": "RETAIL_POS",
            "positive_design_dna": positive_dna or ["Crisp Tonal", "Tabular Numerals"],
            "forbidden_design_dna": forbidden_dna or ["NeuGlass clutter", "Square POS"],
            "feedback_channel": feedback_channel,
        },
        "architecture": {"applicable_layers": [layer.value for layer in LayerId], "excluded_layers": {}},
        "states": ["loading", "content"],
        "verification": {
            "static_14_layer": "required",
            "visual_regression": "optional",
            "runtime_ui_test": "optional",
        },
    }
    return UniDesignContract.model_validate(payload)


def test_product_context_design_dna_and_extra_forbid() -> None:
    ctx = ProductContext(project_name="Demo")
    assert ctx.positive_design_dna == []
    assert ctx.forbidden_design_dna == []
    assert ctx.feedback_channel == "snackbar"

    with pytest.raises(ValidationError):
        ProductContext(project_name="Demo", unknown_extra="nope")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        ProductContext(project_name="Demo", feedback_channel="banner")  # type: ignore[arg-type]


def test_multiline_sub_48dp_excludes_nested_icon_children() -> None:
    analyzer = AccessibilityStaticAnalyzer()
    c = _contract()

    kt_bad = """
    @Composable
    fun ActionBar() {
        IconButton(
            onClick = { },
            modifier = Modifier
                .padding(4.dp)
                .size(32.dp)
        ) {
            Icon(
                Icons.Default.Delete,
                contentDescription = "Delete",
                modifier = Modifier.size(20.dp)
            )
        }
        Box(
            modifier = Modifier
                .height(36.dp)
                .clickable { }
        ) {
            Icon(
                Icons.Default.Add,
                contentDescription = "Add",
                modifier = Modifier.size(16.dp)
            )
        }
    }
    """
    res = analyzer.analyze_kotlin_accessibility([("ActionBar.kt", kt_bad, "h1")], c)
    l09 = res[LayerId.L09]
    assert len(l09) == 2
    evidences = " ".join(f.evidence for f in l09)
    assert "32.0dp" in evidences
    assert "36.0dp" in evidences
    assert "20.0dp" not in evidences
    assert "16.0dp" not in evidences

    kt_good = """
    @Composable
    fun GoodActionBar() {
        IconButton(
            onClick = { },
            modifier = Modifier
                .defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
        ) {
            Icon(
                Icons.Default.Check,
                contentDescription = "Confirm",
                modifier = Modifier.size(18.dp)
            )
        }
    }
    """
    res_good = analyzer.analyze_kotlin_accessibility([("GoodActionBar.kt", kt_good, "h2")], c)
    assert res_good[LayerId.L09] == []


def test_compose_hygiene_analyzer_rules_and_pending_exclusion() -> None:
    hygiene = ComposeHygieneAnalyzer()
    c = _contract(feedback_channel="snackbar", forbidden_dna=["NeuGlass clutter", "Square POS"])

    bad_screen = """
    @Composable
    fun BillingScreen() {
        Toast.makeText(ctx, "Saved", Toast.LENGTH_SHORT).show()
        Surface(color = Color(0xFF121212)) {
            Text("DEF-104: Law FVL-02 DPC LockTask TODO", color = Color.White)
            Text("Pending")
        }
        Box(modifier = Modifier.blur(12.dp)) {
            Text("Square POS Layout")
        }
    }
    """
    theme_kt = """
    val BrandDark = Color(0xFF121212)
    val PureWhite = Color.White
    """
    helper_kt = """
    fun logToast() {
        Toast.makeText(ctx, "Debug", Toast.LENGTH_SHORT).show()
    }
    """

    toast_findings = hygiene.check_toast_vs_snackbar(
        [("BillingScreen.kt", bad_screen, "a"), ("Helper.kt", helper_kt, "b")], c
    )
    assert len(toast_findings) == 1
    assert toast_findings[0].rule_id == "UD-L07-002"
    assert toast_findings[0].file_path == "BillingScreen.kt"

    # When feedback_channel == "toast", UD-L07-002 is not emitted
    assert hygiene.check_toast_vs_snackbar([("BillingScreen.kt", bad_screen, "a")], _contract(feedback_channel="toast")) == []

    color_findings = hygiene.check_static_colors(
        [("BillingScreen.kt", bad_screen, "a"), ("Theme.kt", theme_kt, "t")]
    )
    assert len(color_findings) == 2
    assert all(f.rule_id == "UD-L02-003" and f.file_path == "BillingScreen.kt" for f in color_findings)

    copy_findings = hygiene.check_copy_hygiene([("BillingScreen.kt", bad_screen, "a")])
    assert len(copy_findings) == 1
    assert copy_findings[0].rule_id == "UD-L13-004"

    # Valid retail "Pending" alone must NOT trigger UD-L13-004
    pending_only = '@Composable fun StatusScreen() { Text("Pending") }'
    assert hygiene.check_copy_hygiene([("StatusScreen.kt", pending_only, "p")]) == []

    dna_findings = hygiene.check_design_dna([("BillingScreen.kt", bad_screen, "a")], c)
    dna_rules = {f.rule_id for f in dna_findings}
    assert "UD-L02-004" in dna_rules
    assert "UD-L07-003" in dna_rules

    rubric_bad = hygiene.score_psychology_rubric([("BillingScreen.kt", bad_screen, "a")], c)
    assert rubric_bad.score == 20  # only touch_targets_48dp passed (20/100)
    assert rubric_bad.checks_passed == 1
    assert rubric_bad.checks_total == 5
    assert len(rubric_bad.deductions) == 4


def test_layer_audit_and_design_engine_share_compose_hygiene(tmp_path: Path) -> None:
    (tmp_path / "AndroidManifest.xml").write_text('<manifest package="com.example"/>\n', encoding="utf-8")
    (tmp_path / "design_tokens.json").write_text(
        json.dumps(
            {
                "light": {"primary": "#0F766E", "on_primary": "#FFFFFF", "surface": "#FFFFFF", "text_primary": "#0F172A", "text_secondary": "#334155", "error": "#DC2626"},
                "dark": {"primary": "#2DD4BF", "on_primary": "#0F172A", "surface": "#111827", "text_primary": "#F8FAFC", "text_secondary": "#CBD5E1", "error": "#F87171"},
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "BillingScreen.kt").write_text(
        """
        @Composable
        fun BillingScreen() {
            Toast.makeText(ctx, "Saved", Toast.LENGTH_SHORT).show()
            Text("Pending")
            Button(
                onClick = {},
                modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
            ) {
                Text("Pay", modifier = Modifier.weight(1f))
            }
        }
        """,
        encoding="utf-8",
    )

    report = LayerAuditEngine().audit(_contract(), tmp_path)
    assert report.psychology_score is not None
    assert report.psychology_score.score == 80  # feedback_channel failed (-20)
    assert "UD-L07-002" in {f.rule_id for layer in report.layers for f in layer.findings}

    engine = DesignEngine(repo_root=tmp_path)
    audit = engine.audit_repo_ui()
    assert audit.passed is False
    assert any("UD-L07-002" in v for v in audit.violations)
