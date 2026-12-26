"""WS-05: Real Device/Emulator Screenshot Capture Engine (no mock captures)."""

from __future__ import annotations

import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, List

from ui_designer.verification.models import AndroidDeviceInfo, ScreenshotArtifact

BytesRunner = Callable[[List[str], int], tuple[int, bytes, str]]


def _default_bytes_runner(cmd: List[str], timeout: int = 20) -> tuple[int, bytes, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)
        err = proc.stderr.decode("utf-8", errors="replace") if proc.stderr else ""
        return proc.returncode, proc.stdout, err
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, b"", str(exc)


class ScreenshotCaptureEngine:
    """Captures genuine PNG screenshots via ADB `exec-out screencap -p`."""

    def __init__(self, runner: BytesRunner = _default_bytes_runner) -> None:
        self._run = runner

    def capture(
        self,
        *,
        adb_path: str,
        device: AndroidDeviceInfo,
        out_path: Path,
        test_id: str,
        route: str = "entry",
        build_hash: str = "unknown",
        orientation: str = "portrait",
    ) -> ScreenshotArtifact:
        if device.state != "device":
            raise RuntimeError(f"Cannot capture screenshot: device '{device.serial}' state={device.state}")
        dest = Path(out_path).resolve()
        if ".." in Path(out_path).parts:
            raise ValueError(f"Unsafe screenshot output path: {out_path}")
        dest.parent.mkdir(parents=True, exist_ok=True)

        rc, png_bytes, err = self._run([adb_path, "-s", device.serial, "exec-out", "screencap", "-p"], 20)
        if rc != 0 or not png_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError(f"ADB screencap failed on '{device.serial}': {err or 'invalid PNG output'}")

        dest.write_bytes(png_bytes)
        sha = hashlib.sha256(png_bytes).hexdigest()[:16]
        return ScreenshotArtifact(
            screenshot_id=f"shot-{sha[:10]}",
            test_id=test_id,
            file_path=str(dest),
            device_serial=device.serial,
            api_level=device.api_level,
            android_release=device.android_release,
            resolution=device.resolution,
            density_dpi=device.density_dpi,
            orientation=orientation,
            route=route,
            build_hash=build_hash,
            captured_at=datetime.now(timezone.utc).isoformat(),
            sha256=sha,
        )
