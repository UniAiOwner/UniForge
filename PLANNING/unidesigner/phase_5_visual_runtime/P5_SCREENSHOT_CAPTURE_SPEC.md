# P5 Screenshot Capture Specification

**Module:** `src/uniforge/ui_designer/android/runtime/screenshot.py` (`ScreenshotCaptureEngine`)  
Captures genuine PNG bytes via `adb -s <serial> exec-out screencap -p`, verifies PNG magic header, writes atomically, and records device serial, API level, resolution, density, build hash, and SHA-256. Never emits mock screenshots (`0` live captures on current host).
