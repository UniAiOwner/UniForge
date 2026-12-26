"""Wave 4 Invariant Tests: `ui_designer.android.*` generators, compiler & toolchain bridge."""

from __future__ import annotations

from ui_designer.android.camera_generator import CameraGenerator
from ui_designer.android.component_compiler import ComponentCompiler
from ui_designer.android.os_shell import OsShellGenerator
from ui_designer.android.screen_generator import ScreenGenerator
from ui_designer.android.theme_generator import (
    ThemeGenerator,
    _dp_int,
    _hex_to_compose_color,
)
from ui_designer.android.toolchain_bridge import (
    FallbackBuildReport,
    FallbackToolchainInfo,
    get_android_engine,
)


def test_camera_and_theme_helpers() -> None:
    files = CameraGenerator().emit_files("com.demo.shop", app_name="ShopOS")
    assert len(files) >= 3
    assert any("Scanner" in path or "Gs1" in path or path.endswith(".kt") for path, _ in files)

    assert _hex_to_compose_color("#1E88E5").startswith("Color(0xFF")
    assert _dp_int("48dp") == 48
    assert isinstance(ThemeGenerator(), ThemeGenerator)
    assert isinstance(ComponentCompiler(), ComponentCompiler)
    assert isinstance(ScreenGenerator(), ScreenGenerator)
    assert isinstance(OsShellGenerator(), OsShellGenerator)


def test_toolchain_bridge_returns_valid_protocol_engine() -> None:
    engine = get_android_engine()
    assert hasattr(engine, "detect_toolchain")
    assert hasattr(engine, "check_compliance")
    info = FallbackToolchainInfo()
    report = FallbackBuildReport(passed=True)
    assert info.sdk_root is None
    assert report.passed is True
