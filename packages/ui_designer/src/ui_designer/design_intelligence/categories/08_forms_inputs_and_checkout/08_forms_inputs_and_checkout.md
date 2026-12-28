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

## Per-Image Knowledge Folders (`items/`)
- [013_raise_the_limit_see_the_impact](items/013_raise_the_limit_see_the_impact/knowledge.md)
- [024_every_tap_deserves_an_answer](items/024_every_tap_deserves_an_answer/knowledge.md)
- [026_wait_for_the_second_try](items/026_wait_for_the_second_try/knowledge.md)
- [032_comment_send_and_get_the_code_free_in_your_d](items/032_comment_send_and_get_the_code_free_in_your_d/knowledge.md)
- [035_watch_the_price_when_i_switch_to_yearly](items/035_watch_the_price_when_i_switch_to_yearly/knowledge.md)
- [041_great_interfaces_start_long_before_pixels_ma](items/041_great_interfaces_start_long_before_pixels_ma/knowledge.md)
- [044_6_search_bars_free_focus_ring_expand_lift_fl](items/044_6_search_bars_free_focus_ring_expand_lift_fl/knowledge.md)
- [056_nobody_notices_them_everybody_feels_them](items/056_nobody_notices_them_everybody_feels_them/knowledge.md)
- [073_otp_fingerprint_animation](items/073_otp_fingerprint_animation/knowledge.md)
- [082_your_size_picker_hides_which_sizes_are_left](items/082_your_size_picker_hides_which_sizes_are_left/knowledge.md)
- [088_an_agentic_app_for_crypto_automations_and_al](items/088_an_agentic_app_for_crypto_automations_and_al/knowledge.md)
- [109_planning_next_year_s_budget_should_not_take](items/109_planning_next_year_s_budget_should_not_take/knowledge.md)
- [118_animated_otp_verification_v2](items/118_animated_otp_verification_v2/knowledge.md)
- [instavault_older_sheet_5](items/instavault_older_sheet_5/knowledge.md)
