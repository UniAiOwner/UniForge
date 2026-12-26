"""Tests for LayerAuditEngine: fixtures, static/runtime separation, determinism, and security."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pytest

from ui_designer import UniUiDesigner
from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import LayerId, LayerStatus


def _make_contract(
    *,
    excluded_l11: bool = False,
    flag_secure: bool = False,
    visual_req: str = "required",
    runtime_req: str = "required",
) -> UniDesignContract:
    if excluded_l11:
        app = [layer.value for layer in LayerId if layer != LayerId.L11]
        exc = {"L11": "Summary screen does not access camera or hardware."}
    else:
        app = [layer.value for layer in LayerId]
        exc = {}
    payload: Dict[str, Any] = {
        "contract_version": "1.0",
        "contract_id": "udc.audit.fixture.v1",
        "product_context": {"project_name": "FixtureApp", "domain": "RETAIL_POS"},
        "design_tokens": {"tabular_numerals_required": True},
        "architecture": {"applicable_layers": app, "excluded_layers": exc},
        "navigation": {"route": "home", "predictive_back": True},
        "states": ["loading", "content", "empty", "error"],
        "security_privacy": {"sensitive_screen": flag_secure, "flag_secure": flag_secure},
        "verification": {
            "static_14_layer": "required",
            "visual_regression": visual_req,
            "runtime_ui_test": runtime_req,
        },
    }
    return UniDesignContract.model_validate(payload)


def _write_compliant_project(root: Path, include_flag_secure: bool = False) -> None:
    (root / "AndroidManifest.xml").write_text("<manifest package=\"com.example\"/>\n", encoding="utf-8")
    (root / "design_tokens.json").write_text(
        json.dumps(
            {
                "light": {
                    "primary": "#0F766E",
                    "on_primary": "#FFFFFF",
                    "surface": "#FFFFFF",
                    "text_primary": "#0F172A",
                    "text_secondary": "#334155",
                    "error": "#DC2626",
                },
                "dark": {
                    "primary": "#2DD4BF",
                    "on_primary": "#0F172A",
                    "surface": "#111827",
                    "text_primary": "#F8FAFC",
                    "text_secondary": "#CBD5E1",
                    "error": "#F87171",
                },
            }
        ),
        encoding="utf-8",
    )
    sec_line = "window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)" if include_flag_secure else ""
    kt = f"""
    @Immutable
    data class HomeUiState(val total: String = "0")
    // states: loading, content, empty, error
    class MainActivity : ComponentActivity() {{
        fun init() {{
            enableEdgeToEdge()
            {sec_line}
        }}
    }}
    @Composable
    fun HomeScreen() {{
        PredictiveBackHandler {{}}
        BoxWithConstraints {{
            composable("home") {{}}
            OutlinedTextField(value = "", onValueChange = {{}}, modifier = Modifier.imePadding())
            Text(text = "100", style = TextStyle(fontFeatureSettings = "tnum", fontSize = 16.sp))
        }}
    }}
    """
    (root / "MainActivity.kt").write_text(kt, encoding="utf-8")


def test_compliant_project_static_pass_keeps_runtime_unverified_and_l11_excluded(tmp_path: Path) -> None:
    _write_compliant_project(tmp_path)
    contract = _make_contract(excluded_l11=True)
    report = UniUiDesigner().audit(contract, tmp_path)

    assert report.static_overall_status == LayerStatus.PASS
    assert report.runtime_overall_status == LayerStatus.UNVERIFIED
    # Required runtime verification unavailable => overall must stay UNVERIFIED, never PASS
    assert report.overall_status == LayerStatus.UNVERIFIED

    l11 = next(layer for layer in report.layers if layer.layer_id == LayerId.L11)
    assert l11.status == LayerStatus.NOT_APPLICABLE
    assert l11.applicable is False
    assert "camera" in (l11.exclusion_reason or "").lower()


def test_static_failures_for_navigation_lifecycle_adaptive_and_security(tmp_path: Path) -> None:
    _write_compliant_project(tmp_path, include_flag_secure=False)
    (tmp_path / "DupNav.kt").write_text(
        'composable("home") {}\n@Composable fun F() { OutlinedTextField(value="", onValueChange={}) }\n',
        encoding="utf-8",
    )
    contract = _make_contract(excluded_l11=False, flag_secure=True)
    report = UniUiDesigner().audit(contract, tmp_path)

    assert report.static_overall_status == LayerStatus.FAIL
    assert report.overall_status == LayerStatus.FAIL
    rule_ids = {f.rule_id for layer in report.layers for f in layer.findings}
    assert "UD-L06-001" in rule_ids  # duplicate route "home"
    assert "UD-L12-001" in rule_ids  # missing FLAG_SECURE


def test_empty_or_unsupported_repo_never_receives_pass(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("hello world", encoding="utf-8")
    report = UniUiDesigner().audit(_make_contract(), tmp_path)
    assert report.static_overall_status == LayerStatus.UNVERIFIED
    assert report.overall_status == LayerStatus.UNVERIFIED
    assert report.discovery.unsupported_files == ["notes.txt"]


def test_determinism_and_security_controls(tmp_path: Path) -> None:
    _write_compliant_project(tmp_path)
    outside = tmp_path.parent / "outside_secret.kt"
    outside.write_text('val secret = "should_not_be_scanned"', encoding="utf-8")
    link = tmp_path / "escape.kt"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Symlink creation unsupported on filesystem")

    designer = UniUiDesigner()
    c = _make_contract(excluded_l11=True)
    r1 = designer.audit(c, tmp_path)
    r2 = designer.audit(c, tmp_path)

    assert "escape.kt" not in r1.discovery.supported_files
    assert r1.discovery.source_tree_hash == r2.discovery.source_tree_hash
    assert r1.summary == r2.summary
    assert [layer.static_status for layer in r1.layers] == [layer.static_status for layer in r2.layers]
