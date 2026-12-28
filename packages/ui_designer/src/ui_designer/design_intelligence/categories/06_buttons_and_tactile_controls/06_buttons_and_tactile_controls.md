# 06 — Buttons, 4-Signal FSM & Tactile Controls

**Category ID:** `06_buttons_and_tactile_controls`  
**Sources:** `instavault_248_knowledge.json` + `captions_all_248.txt` + `UniUI 2.0`

## Summary
Interactive controls must give immediate physical feedback (`<16ms`), prevent accidental double-billing via re-entry tap locks, enforce `>= 3.0:1` WCAG SC 1.4.11 boundary contrast on toggles and sliders, and protect high-stakes actions with 4-Signal FSM states and `8dp` dead-zone steppers.

---

## Core Rules

1. **4-Signal Button FSM (`BTN-01`)**
   - **`S0` (I heard you):** Immediate press/ripple/depress feedback in `< 16ms`.
   - **`S1` (Working on it):** In-button spinner or progress fill (`> 100ms`) with **strict tap lock** to prevent duplicate submissions.
   - **`S2` (Done):** Checkmark morph, `"Copied!"`, or fly-to-cart confirmation.
   - **`S3` (Careful / Error):** `150ms` horizontal shake on invalid input (e.g., duplicate IMEI), Hold-to-confirm, Cooldown, or `4s` `[Undo]` toast on financial/destructive commits.
2. **CRED NeoPOP Primary Trigger (`BTN-02`)**
   - Primary high-intent POS triggers may use `2px` crisp borders with a `3dp` hard bevel (zero blur) that physically depresses (`+3dp` translation) on `S0`.
3. **`48dp` `- / +` Steppers with `8dp` Dead-Zone Gap (`BTN-03`)**
   - `-` and `+` buttons must each be `>= 48x48dp` separated by an `>= 8dp` non-interactive dead-zone gap around the tabular count (`tnum`) to eliminate mis-taps.
4. **WCAG 2.2 SC 1.4.11 Toggle & Slider Borders (`BTN-04`)**
   - Toggles, switches, sliders, and focus rings must declare `1.0dp–1.5dp` borders with `>= 3.0:1` contrast (`GATE-WCAG-BORDER`). Shadow-only neumorphic controls are banned.
5. **Button Proportions & Action-Verb Copy (`BTN-05`)**
   - Minimum `48dp` height, `16dp` vertical / `32dp` horizontal padding (`2:1` ratio), `>= 4.5:1` label contrast (`APCA |Lc| >= 60–75`), and explicit action verbs (`"Confirm & Print"`, `"Save & Continue"`, `"Settle Due"`).

---

## Formulas & Tokens

- **4-Signal Timing:** `T_S0 < 16ms` | `T_S1_lock > 100ms` | `T_S3_shake = 150ms` | `T_S3_undo = 4000ms`
- **Stepper Minimum Width:** `W_stepper >= 2 * 48dp + 2 * 8dp + W_count`
- **Hick-Hyman Row Cap:** `n_row_controls <= 3`

| Token | Value | Usage |
| :--- | :--- | :--- |
| `button_min_height_dp` | `48dp` | Minimum CTA height |
| `neopop_border_px` / `bevel_dp` | `2px` / `3dp` | Primary NeoPOP trigger geometry |
| `stepper_button_size_dp` | `48dp` | `- / +` touch envelope |
| `stepper_deadzone_gap_dp` | `8dp` | Non-interactive gap around count |
| `wcag_sc_1_4_11_min_contrast` | `3.0:1` | Toggle/slider/focus border contrast |

---

## Strict Bans
- Shadow-only neumorphic toggles, sliders, or buttons without `>= 3.0:1` borders.
- Async buttons lacking `S1` tap-lock (risk of double-charging).
- `- / +` stepper buttons without an `>= 8dp` dead-zone gap.
- Vague CTA copy (`"OK"`, `"Submit"`).
- Destructive/financial commits without `S3` protection (Hold-to-confirm, Cooldown, or 4s Undo).

---

## Verified Reference Images & Evidence
- `@uiux_maryambintkarim` (Caption `[125]`): [024_uiux_maryambintkarim_Dhcv0uHIK-5.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/024_uiux_maryambintkarim_Dhcv0uHIK-5.jpg) — 4-Signal Button FSM.
- `@ale.uiux` (Caption `[189]`): [060_ale.uiux_DgMoCGnp12H.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/060_ale.uiux_DgMoCGnp12H.jpg) — 5 rules for button sizing, padding, contrast, copy, and states.
- `@uxmurad` (Caption `[139]`): [010_uxmurad_DhcBOoQBLnm.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/010_uxmurad_DhcBOoQBLnm.jpg) — Tactile sliding-tray button progress (`S1`).
- `@uixlokesh` (Caption `[108]` & `[091]`): [041_uixlokesh_DhcvJB2sz5Q.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/041_uixlokesh_DhcvJB2sz5Q.jpg), [058_uixlokesh_DhZ1X_cML90.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/058_uixlokesh_DhZ1X_cML90.jpg) — Tactile 3D switches, dials, and sliders.
- `@imdpksaini` (Caption `[192]`): [057_imdpksaini_Dg442dLKquV.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/057_imdpksaini_Dg442dLKquV.jpg) — Solid, pill, and brutalist/NeoPOP button styles.
- `@uiximran` (Caption `[129]` & `[093]`): [020_uiximran_DhcFn48gVcJ.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/020_uiximran_DhcFn48gVcJ.jpg), [056_uiximran_DhZtdYbgEjF.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/056_uiximran_DhZtdYbgEjF.jpg) — Button morphs (`S1->S2`) and Hold-to-confirm (`S3`).
- `@ui_motion_prompts` (Caption `[176]` & `[179]`): [073_ui_motion_prompts_DgIA4FolWy-.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/073_ui_motion_prompts_DgIA4FolWy-.jpg), [070_ui_motion_prompts_DgKKMy8ne4r.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/070_ui_motion_prompts_DgKKMy8ne4r.jpg) — Tactile tab bar and cut-out button physics.

## Per-Image Knowledge Folders (`items/`)
- [010_watch_the_upload_button](items/010_watch_the_upload_button/knowledge.md)
- [020_16_ways_to_make_waiting_feel_good](items/020_16_ways_to_make_waiting_feel_good/knowledge.md)
- [024_every_tap_deserves_an_answer](items/024_every_tap_deserves_an_answer/knowledge.md)
- [041_turn_it_on_watch_the_studio_disappear](items/041_turn_it_on_watch_the_studio_disappear/knowledge.md)
- [056_nobody_notices_them_everybody_feels_them](items/056_nobody_notices_them_everybody_feels_them/knowledge.md)
- [057_16_button_styles_jo_har_ui_designer_ko_pata](items/057_16_button_styles_jo_har_ui_designer_ko_pata/knowledge.md)
- [058_amber_mint_or_violet_which_dark_mode_ui_woul](items/058_amber_mint_or_violet_which_dark_mode_ui_woul/knowledge.md)
- [060_button_ui_design_5_rules_for_the_perfect_but](items/060_button_ui_design_5_rules_for_the_perfect_but/knowledge.md)
- [070_button_part_7_the_six_button_moves_redrawn_a](items/070_button_part_7_the_six_button_moves_redrawn_a/knowledge.md)
- [073_tab_bar_part_18_the_six_tab_moves_redrawn_as](items/073_tab_bar_part_18_the_six_tab_moves_redrawn_as/knowledge.md)
