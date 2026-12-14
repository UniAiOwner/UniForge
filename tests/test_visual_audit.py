"""Tests for Plan #1: Live UIAutomator layout, touch-target, clipping, and overlap auditing."""

from __future__ import annotations

from uniforge.ui_designer.autonomous.visual_feedback import audit_uiautomator_xml


def test_clean_hierarchy_passes_all_checks() -> None:
    # 480dpi => 3px = 1dp; 48dp = 144px
    xml = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
    <hierarchy rotation="0">
      <node index="0" class="android.widget.LinearLayout" bounds="[0,0][1080,2400]">
        <node index="0" text="Save Bill" content-desc="" class="android.widget.Button"
              clickable="true" bounds="[48,2000][520,2150]" />
        <node index="1" text="" content-desc="Scan IMEI" class="android.widget.ImageButton"
              clickable="true" bounds="[800,400][950,550]" />
      </node>
    </hierarchy>
    """
    res = audit_uiautomator_xml(xml, density_dpi=480)
    assert res["passed"] is True
    assert res["clickable_nodes_checked"] == 2
    assert res["finding_count"] == 0


def test_small_touch_target_and_missing_label_flagged() -> None:
    # 480dpi => 90x90px = 30x30dp (< 48dp)
    xml = """<hierarchy>
      <node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">
        <node text="" content-desc="" class="android.widget.ImageButton"
              clickable="true" bounds="[100,100][190,190]" />
      </node>
    </hierarchy>"""
    res = audit_uiautomator_xml(xml, density_dpi=480)
    codes = {f["code"] for f in res["findings"]}
    assert res["passed"] is False
    assert "SMALL_TOUCH_TARGET" in codes
    assert "MISSING_ACCESSIBILITY_LABEL" in codes


def test_zero_bounds_and_overlapping_clickables_flagged() -> None:
    xml = """<hierarchy>
      <node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">
        <node text="Clipped" class="android.widget.Button" clickable="true" bounds="[100,100][100,200]" />
        <node text="Btn A" class="android.widget.Button" clickable="true" bounds="[100,500][400,660]" />
        <node text="Btn B" class="android.widget.Button" clickable="true" bounds="[150,510][450,670]" />
      </node>
    </hierarchy>"""
    res = audit_uiautomator_xml(xml, density_dpi=480)
    codes = {f["code"] for f in res["findings"]}
    assert res["passed"] is False
    assert "ZERO_OR_CLIPPED_BOUNDS" in codes
    assert "OVERLAPPING_CLICKABLES" in codes
