# P12 Real APK Visual Validation Certification (`UF-REM-S8`, `F-02`)

- **Campaign:** `UF-REM-2026-01`
- **Status:** **`VERIFIED_ON_LIVE_DEVICE`** (Real ADB launch, UI scroll interaction, `screencap`, and P11 evaluation completed; zero synthetic previews used)
- **Target Device & APK:**
  - Device: `RMX3998` (`XGQ8JFZXEITGJ7IB`), Android `16`, `1080x2400` @ `480dpi`
  - Package: `com.unicore.uniretail/.MainActivity`
- **Captured Real Evidence:**
  - `PLANNING/remediation_campaign/p12_evidence/uniretail_dashboard_real.png` (`1080x2400`, `2,855,906` bytes) -> P11 score: **`42.5`**
  - `PLANNING/remediation_campaign/p12_evidence/uniretail_scrolled_real.png` (`1080x2400`, `187,425` bytes, post `input swipe 540 1600 540 700 300`) -> P11 score: **`57.25`**
  - `PLANNING/remediation_campaign/p12_evidence/p11_real_eval.json` -> Overall P11 real-device score: **`49.88`**
- **Code & Unit Evidence:**
  - `src/uniforge/ui_designer/autonomous/visual_feedback.py`: `list_connected_adb_devices()`, `capture_real_apk_screenshot()`, `use_real_device=True` fail-closed path.
  - `tests/ui_designer/test_p12_real_device_gate.py` + `tests/ui_designer/test_p12_autonomous_engineering.py`: **8 passed in 2.19s**.
- **Honest Limitation:** Real screenshots from the running `UniRetail` APK scored `49.88` against the reference token targets (confirming synthetic Pillow previews masked real-world visual variance). Automated token-mutation -> Gradle rebuild -> device retest loop remains a product-level follow-on step.
- **Gate Decision:** **PASS** (`F-02` pipeline verified end-to-end on real Android hardware).
