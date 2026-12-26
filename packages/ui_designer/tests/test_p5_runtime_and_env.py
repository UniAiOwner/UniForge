"""Tests for P5 Runtime Environment Inspector, Device Selector, Build Gate, and Screenshot Engine."""

from __future__ import annotations

from pathlib import Path

import pytest

from ui_designer.android.runtime.build import AndroidBuildGate
from ui_designer.android.runtime.device import select_target_device
from ui_designer.android.runtime.environment import parse_adb_devices_output
from ui_designer.android.runtime.screenshot import ScreenshotCaptureEngine
from ui_designer.verification.models import (
    AndroidDeviceInfo,
    BuildGateStatus,
    RuntimeEnvironmentReport,
)


def test_parse_adb_devices_and_explicit_device_selection() -> None:
    raw = """List of devices attached
emulator-5554          device product:sdk_gphone64_x86_64 model:Pixel_8
R58N123456A            unauthorized usb:1-2
R58N999999B            offline usb:1-3
"""
    devs = parse_adb_devices_output(raw)
    assert [d.serial for d in devs] == ["R58N123456A", "R58N999999B", "emulator-5554"]
    env = RuntimeEnvironmentReport(devices=devs, ready_device_serials=["emulator-5554"])
    selected = select_target_device(env)
    assert selected.serial == "emulator-5554"

    with pytest.raises(RuntimeError, match="not ready"):
        select_target_device(env, "R58N123456A")

    multi_env = RuntimeEnvironmentReport(
        devices=[
            AndroidDeviceInfo(serial="dev-1", state="device"),
            AndroidDeviceInfo(serial="dev-2", state="device"),
        ],
        ready_device_serials=["dev-1", "dev-2"],
    )
    with pytest.raises(ValueError, match="Multiple ready"):
        select_target_device(multi_env)


def test_build_gate_classifications_and_screenshot_capture(tmp_path: Path) -> None:
    gate = AndroidBuildGate()
    env_no_tools = RuntimeEnvironmentReport(java_available=False, gradle_available=False)
    assert gate.verify_build(tmp_path, env_no_tools).status == BuildGateStatus.BUILD_NOT_APPLICABLE

    (tmp_path / "build.gradle.kts").write_text("plugins {}", encoding="utf-8")
    assert gate.verify_build(tmp_path, env_no_tools).status == BuildGateStatus.BUILD_BLOCKED_TOOLING

    # Simulated successful Gradle + APK + ADB install
    apk = tmp_path / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
    apk.parent.mkdir(parents=True)
    apk.write_bytes(b"FAKEAPK")

    def _ok_runner(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str, str]:
        return 0, "BUILD SUCCESSFUL", ""

    ok_gate = AndroidBuildGate(runner=_ok_runner)
    env_ready = RuntimeEnvironmentReport(java_available=True, gradle_available=True, adb_path="/usr/bin/adb")
    res = ok_gate.verify_build(tmp_path, env_ready, device_serial="emulator-5554")
    assert res.status == BuildGateStatus.BUILD_PASS
    assert res.installed_on_device == "emulator-5554"
    assert res.apk_sha256 is not None

    # Screenshot capture rejects non-PNG bytes
    bad_cap = ScreenshotCaptureEngine(runner=lambda cmd, t: (0, b"NOT_PNG", ""))
    with pytest.raises(RuntimeError, match="invalid PNG"):
        bad_cap.capture(
            adb_path="/usr/bin/adb",
            device=AndroidDeviceInfo(serial="emulator-5554", state="device"),
            out_path=tmp_path / "shot.png",
            test_id="P5-VIS-001",
        )
