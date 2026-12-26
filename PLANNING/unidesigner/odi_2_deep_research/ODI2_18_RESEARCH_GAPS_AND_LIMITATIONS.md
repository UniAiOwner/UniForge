# ODI-2 — Test, Regression & Research Gaps (`ODI2_17`, `ODI2_18`)

- **Tests:** `129 passed` (`0` failed, `0` skipped) across `tests/ui_designer/`, `tests/test_design_engine.py`, and `tests/test_android_engine.py`; Ruff (`F,W`) passed with `0` errors.
- **Unresolved Research Gaps & Limitations:**
  - `11` of `125` discovered external URLs returned HTTP errors/bot-walls (`114` inspected honestly).
  - Rendered experiments are deterministic Pillow previews, not live Compose device renders on physical tablet/foldable hardware.
  - TalkBack spoken traversal and Macrobenchmark frame-jank remain `UNVERIFIED`.
