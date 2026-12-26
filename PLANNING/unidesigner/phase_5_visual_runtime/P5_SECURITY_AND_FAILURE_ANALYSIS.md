# P5 Security & Failure Analysis

- **Multi-Device Ambiguity:** `select_target_device` fails closed (`ValueError`) if `>1` device is connected without `--device` (`test_parse_adb_devices_and_explicit_device_selection`).
- **Offline / Unauthorized Devices:** Rejected with `RuntimeError` (`not ready`).
- **Baseline Tampering & Traversal:** `VisualBaselineManager` verifies SHA-256 against `.approved.json` and rejects `..` / symlinks (`test_baseline_approval_tamper_and_traversal_protection`).
- **Non-PNG & Corrupt Images:** `ScreenshotCaptureEngine` rejects non-PNG bytes; `VisualComparisonEngine` classifies corrupt images and dimension mismatches as `VISUAL_FAIL` (`test_visual_comparison_pass_fail_mismatch_corrupt_and_ignored_region`).
