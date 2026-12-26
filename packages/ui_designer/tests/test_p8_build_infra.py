"""P8.1: Android Build Infrastructure, Gradle Discovery, Wrapper & BuildGate Tests."""

from __future__ import annotations

from pathlib import Path

from ui_designer import UniUiDesigner
from ui_designer.android.ir import AndroidTargetConfig, ProjectMode
from ui_designer.android.runtime.build import (
    AndroidBuildGate,
    bootstrap_gradle_wrapper,
    ensure_local_properties,
    escape_gradle_property_path,
)
from ui_designer.android.runtime.environment import discover_gradle_executable
from ui_designer.core.models import TargetPlatform
from ui_designer.verification.models import BuildGateStatus, RuntimeEnvironmentReport


def test_p81_generated_settings_has_repositories(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    ctx = designer.build_product_context("Retail POS billing", project_name="UniRetail", platforms=[TargetPlatform.ANDROID])
    ds = designer.generate_design_system(ctx)
    bundle = designer.compose(ctx, ds)
    out_dir = tmp_path / "app_proj"
    designer.generate_android(
        bundle,
        ds,
        out_dir,
        AndroidTargetConfig(mode=ProjectMode.NEW, package_name="com.uniforge.uniretail", application_id="com.uniforge.uniretail"),
    )
    settings = (out_dir / "settings.gradle.kts").read_text(encoding="utf-8")
    assert "pluginManagement" in settings
    assert "dependencyResolutionManagement" in settings
    assert "google()" in settings
    assert "mavenCentral()" in settings
    assert "gradlePluginPortal()" in settings


def test_p81_discover_gradle_executable_compat_and_corrupt(tmp_path: Path) -> None:
    cache = tmp_path / "dists"
    old_bin = cache / "gradle-8.4-bin" / "abc" / "gradle-8.4" / "bin"
    old_bin.mkdir(parents=True)
    old_exe = old_bin / "gradle"
    old_exe.write_text("#!/bin/sh\n", encoding="utf-8")
    old_exe.chmod(0o755)

    new_bin = cache / "gradle-8.14.5-bin" / "xyz" / "gradle-8.14.5" / "bin"
    new_bin.mkdir(parents=True)
    new_exe = new_bin / "gradle"
    new_exe.write_text("#!/bin/sh\n", encoding="utf-8")
    new_exe.chmod(0o755)

    def _fake_runner(cmd, _timeout):
        if "8.14.5" in cmd[0]:
            return 0, "Gradle 8.14.5\n", ""
        return 0, "Gradle 8.4\n", ""

    exe, ver, src = discover_gradle_executable(_fake_runner, cache_roots=[cache], path_executable="")
    assert exe == str(new_exe)
    assert ver == "8.14.5"
    assert src == "WRAPPER_CACHE"

    # Incompatible only -> returns None
    exe2, _ver2, _src2 = discover_gradle_executable(
        lambda _c, _t: (0, "Gradle 8.4\n", ""),
        cache_roots=[cache],
        path_executable="",
    )
    assert exe2 is None


def test_p81_local_properties_escaping_and_wrapper_bootstrap(tmp_path: Path) -> None:
    sdk = tmp_path / "Android Sdk"
    sdk.mkdir()
    escaped = escape_gradle_property_path(sdk)
    assert "\\ " in escaped

    proj = tmp_path / "proj"
    proj.mkdir()
    lp = ensure_local_properties(proj, sdk_dir=sdk)
    assert lp is not None and lp.is_file()
    assert "sdk.dir=" in lp.read_text(encoding="utf-8")

    # Preserve existing local.properties
    lp.write_text("sdk.dir=/custom/sdk\n", encoding="utf-8")
    ensure_local_properties(proj, sdk_dir=sdk)
    assert lp.read_text(encoding="utf-8") == "sdk.dir=/custom/sdk\n"

    # Wrapper bootstrap & BuildGate failure propagation
    (proj / "build.gradle.kts").write_text("", encoding="utf-8")
    env = RuntimeEnvironmentReport(java_available=True, gradle_available=True, gradle_path="/usr/bin/gradle", gradle_source="WRAPPER_CACHE")
    ok, msg = bootstrap_gradle_wrapper(
        proj,
        env,
        runner=lambda _c, cwd, _t: (
            (cwd / "gradlew").write_text("#!/bin/sh\n", encoding="utf-8") and 0,
            (cwd / "gradle" / "wrapper").mkdir(parents=True, exist_ok=True) or "",
            (cwd / "gradle" / "wrapper" / "gradle-wrapper.jar").write_bytes(b"jar") and "",
        )
        if False
        else (1, "", "simulated failure"),
    )
    assert ok is False
    assert "failed" in msg

    gate = AndroidBuildGate(runner=lambda _c, _cwd, _t: (1, "", "compileDebugKotlin FAILED"))
    res = gate.verify_build(proj, env, allow_cached_gradle=True)
    assert res.status == BuildGateStatus.BUILD_FAIL
    assert res.exit_code == 1
