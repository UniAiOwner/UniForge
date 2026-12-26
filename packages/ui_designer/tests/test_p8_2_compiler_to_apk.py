"""P8.2-WS07: Reproducibility, Screen Confirm Dialog & Build Failure Mode Tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from ui_designer import UniUiDesigner
from ui_designer.android.ir import AndroidTargetConfig, ProjectMode
from ui_designer.android.runtime.build import AndroidBuildGate, ensure_local_properties
from ui_designer.core.models import TargetPlatform
from ui_designer.verification.models import BuildGateStatus, RuntimeEnvironmentReport


def test_p82_unimed_confirm_dialog_uses_on_event_and_is_reproducible(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    brief = "Pharmacy ERP with medicine batch inventory, FEFO expiry alerts and GS1 DataMatrix scanner"
    ctx = designer.build_product_context(brief, project_name="UniMed", platforms=[TargetPlatform.ANDROID])
    ds = designer.generate_design_system(ctx)
    b1 = designer.compose(ctx, ds)
    b2 = designer.compose(ctx, ds)
    assert b1.metadata.input_hash == b2.metadata.input_hash

    cfg = AndroidTargetConfig(mode=ProjectMode.NEW, package_name="com.uniforge.unimed", application_id="com.uniforge.unimed")
    out1 = tmp_path / "run1"
    out2 = tmp_path / "run2"
    r1 = designer.generate_android(b1, ds, out1, cfg)
    r2 = designer.generate_android(b2, ds, out2, cfg)
    assert r1.written_files == r2.written_files

    screen_kt = (out1 / "app" / "src" / "main" / "java" / "com" / "uniforge" / "unimed" / "screens" / "BatchExpiryScreen.kt").read_text(
        encoding="utf-8"
    )
    assert "onEvent(event)" in screen_kt
    assert "stateHolder.onEvent(event)" not in screen_kt


def test_p82_failure_modes_missing_sdk_missing_apk_and_unsafe_paths(tmp_path: Path) -> None:
    assert ensure_local_properties(tmp_path, sdk_dir=tmp_path / "missing_sdk") is None

    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "build.gradle.kts").write_text("plugins {}", encoding="utf-8")

    # Missing Gradle -> BUILD_BLOCKED_TOOLING
    no_gradle = RuntimeEnvironmentReport(java_available=True, gradle_available=False)
    assert AndroidBuildGate().verify_build(proj, no_gradle).status == BuildGateStatus.BUILD_BLOCKED_TOOLING

    # Gradle exits 0 but no APK produced -> BUILD_FAIL
    env_ok = RuntimeEnvironmentReport(java_available=True, gradle_available=True, gradle_path="gradle", gradle_source="PATH")
    gate_no_apk = AndroidBuildGate(runner=lambda _c, _cwd, _t: (0, "OK", ""))
    res_no_apk = gate_no_apk.verify_build(proj, env_ok)
    assert res_no_apk.status == BuildGateStatus.BUILD_FAIL
    assert "no output APK" in res_no_apk.details

    # Unsafe package name rejected
    with pytest.raises(ValueError):
        AndroidTargetConfig(mode=ProjectMode.NEW, package_name="com..evil", application_id="com..evil")
        from ui_designer.android.validation import validate_package_name

        validate_package_name("com..evil")
