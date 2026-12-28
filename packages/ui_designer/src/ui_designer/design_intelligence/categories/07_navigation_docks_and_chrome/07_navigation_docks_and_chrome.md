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

## Per-Image Knowledge Folders (`items/`)
- [009_a_smooth_and_modern_glassy_navigation_tabs_u](items/009_a_smooth_and_modern_glassy_navigation_tabs_u/knowledge.md)
- [011_a_smooth_and_modern_liquid_glass_sidebar_fea](items/011_a_smooth_and_modern_liquid_glass_sidebar_fea/knowledge.md)
- [019_flutter_appbar_understanding_the_basics](items/019_flutter_appbar_understanding_the_basics/knowledge.md)
- [049_9_mobile_ui_patterns_every_app_designer_shou](items/049_9_mobile_ui_patterns_every_app_designer_shou/knowledge.md)
- [054_website_details_that_make_your_site_feel_exp](items/054_website_details_that_make_your_site_feel_exp/knowledge.md)
- [055_a_modern_glassy_sidebar_v5_featuring_a_clean](items/055_a_modern_glassy_sidebar_v5_featuring_a_clean/knowledge.md)
- [059_frosted_glass_sidebar_ui](items/059_frosted_glass_sidebar_ui/knowledge.md)
- [066_top_guessing_your_apps_navigation](items/066_top_guessing_your_apps_navigation/knowledge.md)
- [072_modal_or_drawer_most_people_mix_these_up](items/072_modal_or_drawer_most_people_mix_these_up/knowledge.md)
- [073_tab_bar_part_18_the_six_tab_moves_redrawn_as](items/073_tab_bar_part_18_the_six_tab_moves_redrawn_as/knowledge.md)
- [096_quick_create_dock_a_tab_bar_that_turns_into](items/096_quick_create_dock_a_tab_bar_that_turns_into/knowledge.md)
- [097_menu_part_6_the_six_classic_menus_redrawn_in](items/097_menu_part_6_the_six_classic_menus_redrawn_in/knowledge.md)
- [100_react_navbars_part_06](items/100_react_navbars_part_06/knowledge.md)
- [107_nobody_ever_fell_in_love_with_a_sidebar](items/107_nobody_ever_fell_in_love_with_a_sidebar/knowledge.md)
- [instavault_older_sheet_4](items/instavault_older_sheet_4/knowledge.md)
