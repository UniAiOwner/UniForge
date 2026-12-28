# Category 08 — Forms, Inputs & Checkout

> **Source Corpus**: `248`-item InstaVault (`UI Designing`) + `UniUI 2.0` POS Checkout & Law ACC-001  
> **Core Standards**: Hick-Hyman `3–4` Primary Tender Cap (`~464–606ms`), Bottom `3x4` OTP/PIN Pads, Stock-Aware Poka-Yoke Pickers, Zero-Loss Inline Recovery, Integer Paise (`Long`).

---

## 1. Hick-Hyman Primary Tender Cap
Under $RT = 200\text{ms} + 175\text{ms} \cdot \log_2(n + 1)$:
* **`3–4` Primary Tenders (`Cash`, `UPI QR`, `Card`, `Khata`)**: **`~464–606ms`** decision time (**Optimal**).
* **`12–16` Flat Payment Icons**: **`848–915ms`** (~45% slower). Collapse secondary tenders (`Split Payment`, `Cheque`) into a single secondary sheet.

## 2. Bottom `3x4` OTP/PIN Pads & Stock-Aware Poka-Yoke Pickers
* **3x4 Numeric Keypads (`[031]`, `[076]`, `[223]`)**: Anchor in the bottom Natural Thumb Zone with `>= 48 x 48dp` keys, segmented OTP slots, and a `150ms` horizontal shake on invalid input without wiping valid context.
* **Stock-Aware Variant Pickers (`[067]`)**: Never hide stock counts in `9px` grey captions. Render stock directly inside each `>= 48dp` variant chip:
  * **Out of Stock**: Greyed out, strikethrough label, disabled click.
  * **Low Stock**: Inline `2 left` badge in `C4` Amber (`#D97706`) at `>= 11sp`.
* **Steppers & Row Control Cap**: Quantity `- / +` steppers MUST have `48 x 48dp` hit-slop and `>= 8dp` gap; max `3` interactive controls per cart row.

## 3. Zero-Loss Inline Recovery
1. **POS UPI / Network Failure (`[217]`)**: Never clear the cart or lose `Long` paise totals. Show an inline recovery banner with **`[Retry UPI]`**, **`[Switch to Cash]`**, and **`[Save Pending]`**.
2. **IMEI Duplicate / Luhn Guard**: Validate 15-digit Luhn + duplicate set before cart insert. On duplicate, trigger a `150ms` shake + inline chip **`IMEI already in Bill #1042 — [View] [Scan Next]`** without closing the camera, plus a `48dp` **`Type last 4 digits`** thumb fallback.
3. **Khata Settlement (`[040]`, `[114]`, `[136]`, `[161]`)**: Preview live balance delta (`₹12,500 → ₹7,500`) before commit and surface a **`4s` `[Undo]`** toast after commit.

## 4. `sanitizeCurrencyInput` & 4-Signal Button FSM
* **Law ACC-001**: Every currency field MUST route through `sanitizeCurrencyInput(raw): Long` returning integer paise. Zero `Float` or `Double` currency math.
* **4-Signal Button FSM (`[125]`)**: `S0` (Press `<16ms`) $\to$ `S1` (Inline loading `>100ms`, locks double-tap) $\to$ `S2` (Success tick) $\to$ `S3` (Shake/Retry/Undo).
* **Destructive Guard (`[093]`)**: Reserve `Hold to Confirm` / `Slide` strictly for destructive actions (`Void Invoice`, `Clear Khata`).


## Local Reference Images (`images/`)
- [082_appbrainy_DhKiO8Elcwd.jpg](images/082_appbrainy_DhKiO8Elcwd.jpg)
- [024_uiux_maryambintkarim_Dhcv0uHIK-5.jpg](images/024_uiux_maryambintkarim_Dhcv0uHIK-5.jpg)
- [118_uixalamin75_DhUfLNXBP1G.jpg](images/118_uixalamin75_DhUfLNXBP1G.jpg)
- [073_ui_shawon_DhXtHQTiHk1.jpg](images/073_ui_shawon_DhXtHQTiHk1.jpg)
- [035_mohammad_ali_121211_DhcPqPlRtFs.jpg](images/035_mohammad_ali_121211_DhcPqPlRtFs.jpg)
- [109_hridoycraft_DhXVV4WPM9g.jpg](images/109_hridoycraft_DhXVV4WPM9g.jpg)
- [013_ui.iliasmiah000_DhM_8_6hkIn.jpg](images/013_ui.iliasmiah000_DhM_8_6hkIn.jpg)
- [056_uiximran_DhZtdYbgEjF.jpg](images/056_uiximran_DhZtdYbgEjF.jpg)
- [026_mohammad_ali_121211_DhR8KJexFsy.jpg](images/026_mohammad_ali_121211_DhR8KJexFsy.jpg)
- [032_starloom.in_Dg2ZJLJJ-NK.jpg](images/032_starloom.in_Dg2ZJLJJ-NK.jpg)
- [041_deluxewebsite_Dg2upXTNFDV.jpg](images/041_deluxewebsite_Dg2upXTNFDV.jpg)
- [044_ui_motion_prompts_Dg3sDa2yg6W.jpg](images/044_ui_motion_prompts_Dg3sDa2yg6W.jpg)
- [088_ui.iliasmiah000_Df8Nh5iBFPO.jpg](images/088_ui.iliasmiah000_Df8Nh5iBFPO.jpg)
- [instavault_older_sheet_5.jpg](images/instavault_older_sheet_5.jpg)
