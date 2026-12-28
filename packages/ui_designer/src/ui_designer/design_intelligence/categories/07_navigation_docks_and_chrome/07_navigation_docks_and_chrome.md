# Category 07 — Navigation, Docks & Chrome

> **Source Corpus**: `248`-item InstaVault (`UI Designing`) + `UniUI 2.0` Ergonomics & Glass Gates  
> **Core Standards**: Hoober `49%` Natural Thumb Zone, Fitts's Law (`>=48dp` targets), Hick-Hyman Cap (`<=5` tabs / `<=6` quick actions), Responsive Breakpoints (`Bottom Nav` / `Nav Rail` / `Sidebar`).

---

## 1. Thumb-Zone Ergonomics & Hard-Zone Ban
* **Hoober `49%` Rule**: `49%` of mobile operators use one hand. All high-frequency POS triggers (`Scan IMEI`, `Cart`, `Review Bill`, `Confirm & Print`) MUST sit in the bottom **Natural Thumb Zone** (`[053]`, `[195]`).
* **Touch Target Floor**: Every interactive dock item, orb, and bar CTA MUST be **`>= 48 x 48dp`** (Material/AAA floor, exceeding the bare WCAG 2.2 SC 2.5.8 `24px` web floor).
* **Top AppBar Hard-Zone Ban**: Never place frequent POS triggers in Top AppBar corners (`[130]`). Reserve the Top AppBar strictly for passive context: store title, sync status pill, drawer/back leading icon, and low-frequency overflow.

## 2. Responsive Multi-Device Chrome Architecture
| Viewport Class | Chrome Pattern | Dimensions / Cap | Reference Evidence |
| :--- | :--- | :--- | :--- |
| **Compact Mobile (`<600dp`)** | Bottom Nav + Floating Island Dock | **`<= 5` top-level items** + `56dp` Scan Orb | `[053]`, `[183]`, `[200]` |
| **Medium Tablet (`600–840dp`)** | Vertical Frosted Quick-Rail | **`72–80dp`** width | `[138]`, `[240]` |
| **Expanded Desktop (`>840dp`)** | Persistent Sidebar | **`210–240dp`** width (collapsible) | `[190]`, `[194]`, `[042]` |

## 3. Floating Island Dock, Quick-Rail & Sticky Checkout Bar
* **Floating Island Dock (`[053]`)**: Suspended pill above bottom system insets with sliding active indicator and a central/primary `Scan` orb (`>= 56dp`). Tapping `+` morphs smoothly into **at most `6` Quick Create actions** (`RT <= 691ms`).
* **Vertical Frosted Quick-Rail (`[138]`, `[190]`)**: Obeys `GATE-GLASS-BUDGET` — max `<= 2` glass surfaces on `API 33+` (`8.33ms` 120Hz budget), `<= 1` on `API 31–32`, and **`0` live blur on `API <= 30`** (opaque tonal matte `92–96%` alpha + `1dp` hairline border at `>= 3.0:1` contrast).
* **Sticky Bottom Checkout Bar (`[195]`)**: Anchored in the Natural Zone during active billing, displaying item count, `Long` paise total (`fontFeatureSettings = "tnum, lnum"`), and primary `Review Bill` / `Confirm & Print` CTA.
* **Anti-Starvation Row Budgeting**: All horizontal bars mixing dynamic labels with totals/badges MUST apply `Modifier.weight(1f, fill = false)` + `maxLines = 1` + `TextOverflow.Ellipsis` to flexible text.

## 4. Explicit Bans
1. **No Top-Corner POS Triggers**: Never put `Scan`, `New Sale`, or `Print` in the Top AppBar hard zone.
2. **No Crowded Bottom Bars**: Never exceed `5` tabs in Mobile Bottom Nav or `6` items in Quick Create morphs.
3. **No Sub-48dp Targets**: Never ship `<48dp` hit boxes on POS navigation or checkout controls.
4. **No Unbounded Glass Overdraw**: Never exceed `2` live blur surfaces per viewport or enable live blur on `API <= 30`.


## Local Reference Images (`images/`)
- [096_uiximran_DhF7MDvRhbY.jpg](images/096_uiximran_DhF7MDvRhbY.jpg)
- [019_northstar.dev__DhcnKopvWL3.jpg](images/019_northstar.dev__DhcnKopvWL3.jpg)
- [011_code.xr_DhabjrqyKnS.jpg](images/011_code.xr_DhabjrqyKnS.jpg)
- [072_uirazzak_DhUaxb0vTyw.jpg](images/072_uirazzak_DhUaxb0vTyw.jpg)
- [100_frontendjoe_DhBZzJPgPnp.jpg](images/100_frontendjoe_DhBZzJPgPnp.jpg)
- [107_regentai.studio_DhWdlRoppDF.jpg](images/107_regentai.studio_DhWdlRoppDF.jpg)
- [009_code.xr_DhVbOVNyo1r.jpg](images/009_code.xr_DhVbOVNyo1r.jpg)
- [049_uirazzak_DhR3P3sPGl1.jpg](images/049_uirazzak_DhR3P3sPGl1.jpg)
- [054_commercefyofc_DhGSxM9FcfV.jpg](images/054_commercefyofc_DhGSxM9FcfV.jpg)
- [055_code.xr_DhHyNnoTlEC.jpg](images/055_code.xr_DhHyNnoTlEC.jpg)
- [059_clevr_ai_DgjWMe4BnN6.jpg](images/059_clevr_ai_DgjWMe4BnN6.jpg)
- [066_design_withazhar_DgLbB_lNiAd.jpg](images/066_design_withazhar_DgLbB_lNiAd.jpg)
- [073_ui_motion_prompts_DgIA4FolWy-.jpg](images/073_ui_motion_prompts_DgIA4FolWy-.jpg)
- [097_ui_motion_prompts_DfoXOPBDIfY.jpg](images/097_ui_motion_prompts_DfoXOPBDIfY.jpg)
- [instavault_older_sheet_4.jpg](images/instavault_older_sheet_4.jpg)
