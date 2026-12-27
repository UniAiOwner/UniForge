# UniDesign + UniUI Ecosystem — Structured TODO List

## Phase U1 — Mandatory Style Interview, 9-Axis Style Packs & `SurfaceRenderer`
- [x] **U1.1** `style_gate.py`: `ProjectStyleContract`, `StyleLockMissingError`, 6-Question Style Interview, `.unigov/ui_style_lock.json` persistence, `brand_seed`, schema version check, and `.unigov/ui_qa_proof.json` stale invalidation.
- [x] **U1.2** `token_engine.py`: 6 Canonical 9-Axis Style Packs (`pack_bento_grid`, `pack_tactile_25d`, `pack_liquid_glass`, `pack_minimal_editorial`, `pack_neo_brutalist`, `pack_m3_expressive`), `WARM_EDITORIAL` preset, WCAG `4.5:1` text + `3:1` non-text outline healing, `UniStylePack.kt` + `uniui-tokens.css` emitters.
- [x] **U1.3** `cli.py`: `uniforge ui style-questions`, `style-init`, `style-switch` commands + fail-closed style-lock gate.
- [x] **U1.4** Phase U1 Verification: unit tests (`test_style_gate_and_packs.py`), `pytest packages/ui_designer/tests`, `ruff`, live CLI smoke.

## Phase U2 — Canonical `UniUI` Kit Extraction & Repo Consolidation
- [x] **U2.1** Create `sdk/uniui/` (`UniStyleContract.kt`, `UniComponents.kt` with `UniButton`/`UniMoneyText`/`UniRowBudgetItem`/`UniStateView`/`UniAdaptiveContainer`, and `sdk/web/src/index.ts`).
- [ ] **U2.2** Absorb remaining `products/unidesign/tools/` into `packages/ui_designer/`, wire Gradle/JVM/Roborazzi cutover, and archive standalone `UniDesign` directory.

## Phase U3 — 5-Gate Fail-Closed QA, Multi-Target Lowering & Self-Learning UI
- [x] **U3.1** `reference_free_inspector.py`: Reference-free bounds/touch-target (`48dp`), WCAG contrast, `budget_no_blur` / `financial_tabular`, Law ACC-001 `Float`/`Double` currency block (`check_law_acc_001_kotlin`), keyed baseline IDs (`build_baseline_key`), and `.unigov/ui_qa_proof.json` proof writer.
- [x] **U3.2** `pattern_sanitizer.py`: `PatternSanitizer` (zero dummy-text leakage) + 6-D Mathematical Aesthetic Scorer (`compute_6d_aesthetic_score`), verified via `test_uniui_and_qa_gates.py`.
