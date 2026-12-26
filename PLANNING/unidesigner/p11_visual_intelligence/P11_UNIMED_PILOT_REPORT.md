# UniUiDesigner P11 — UniMed 9-Screen Visual Intelligence Pilot (`P11.8`)

**Pilot Application:** `UniMed` (`com.uniforge.unimed`, 9 screens from `build_unimed_application_contract()`)  
**Physical Device Checked:** `RMX3998` (`XGQ8JFZXEITGJ7IB`, Android 16) — live `uiautomator` XML captured (`FLAG_SECURE` respected, zero bypass).  

---

## 1. Suite Evaluation Metrics (Rendered Previews — 9/9 Screens)

- **Screens Analyzed:** `9 / 9` (`dashboard`, `medicine_search`, `inventory`, `purchase`, `sales`, `customers`, `suppliers`, `reports`, `settings`)
- **Suite Overall Score:** `90.0 / 100`
  - **Hierarchy:** `100.0 / 100`
  - **Alignment:** `60.0 / 100`
  - **Accessibility:** `100.0 / 100`
  - **Consistency:** `100.0 / 100`
- **Additional Configurations:**
  - `dashboard_dark` (compact dark): `88.0 / 100`
  - `dashboard_tablet` (`1600x1000` expanded light): `77.75 / 100`
- **Token Alignment:** `1.0` across all 9 screens against `TokenEngine` / `DesignSystemSpec` DTCG light palette.

---

## 2. Refinement & Visual Regression Verification

- **Deliberately Cramped Preview (`cramped_before.png`):**
  - Findings detected: `2` (horizontal edge clipping + sub-48dp touch target)
  - Refinement proposals generated: `2`
  - `dry_run` result: `applied=False` (state unmutated)
  - `apply` (`approved_by="shoeb"`): `applied=True`
  - `rollback`: `action="rollback"` (prior state restored)
- **Self-Comparison Regression (`dashboard` @ `1080x2400`):** `VISUAL_PASS` (`viewport_matched=True`).

---

## 3. Honest Verification Boundaries

- **Verified (`VISUAL_PIXEL_HEURISTIC` + `UNIT_TEST` + `INTEGRATION_TEST`):** Deterministic preview rendering, structural segmentation, DTCG token mapping, quality scoring, refinement lifecycle, and viewport/masked regression.
- **Verified (`UI_HIERARCHY_XML`):** `RMX3998` live `uiautomator` window XML capture with `FLAG_SECURE` intact.
- **Unverified (`UNVERIFIED`):** Live `FLAG_SECURE`-protected pixel screenshots on `RMX3998`, TalkBack spoken traversal, and dynamic animation jank.
