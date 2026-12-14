"""Tests for P12 real-device ADB screenshot gate and fail-closed isolation (F-02)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from uniforge.ui_designer.autonomous.visual_feedback import VisualFeedbackController


def test_real_device_capture_fails_closed_when_no_adb_device(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(VisualFeedbackController, "list_connected_adb_devices", staticmethod(lambda: []))
    with pytest.raises(RuntimeError, match="REAL_DEVICE_UNAVAILABLE"):
        VisualFeedbackController.capture_real_apk_screenshot(tmp_path / "shot.png")


def test_real_device_capture_writes_png_when_adb_device_present(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(VisualFeedbackController, "list_connected_adb_devices", staticmethod(lambda: ["DEV123"]))
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16

    def _fake_run(cmd, **kwargs):
        return SimpleNamespace(returncode=0, stdout=png_bytes)

    monkeypatch.setattr("uniforge.ui_designer.autonomous.visual_feedback.subprocess.run", _fake_run)
    out = VisualFeedbackController.capture_real_apk_screenshot(tmp_path / "real.png", adb_serial="DEV123")
    assert out.is_file()
    assert out.read_bytes().startswith(b"\x89PNG")
