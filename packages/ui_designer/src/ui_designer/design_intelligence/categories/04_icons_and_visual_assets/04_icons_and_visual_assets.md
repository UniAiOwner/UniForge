# 04 — Icons, Optical Alignment & Visual Assets

**Category ID:** `04_icons_and_visual_assets`  
**Sources:** `instavault_248_knowledge.json` + `captions_all_248.txt` + `UniUI 2.0`

## Summary
Icons and visual assets in mobile POS and enterprise interfaces must balance rapid visual recognition under showroom glare (`600–1500 lux`) with strict ergonomic hit targets and screen-reader accessibility. Visual glyphs stay compact (`20–24dp`) while their interactive envelopes never shrink below `48x48dp`.

---

## Core Rules

1. **Touch Envelope vs. Visual Glyph Decoupling (`ICON-01`)**
   - Visual glyph size: `20dp` (compact list rows, inline chips) or `24dp` (app bars, bottom navigation, primary action icons).
   - Physical touch target: strictly `>= 48x48dp` (`12dp`–`14dp` internal hit padding around the glyph).
2. **Optical Cap-Height Icon Alignment (`ICON-02`)**
   - Inline icons beside labels must align to the **optical cap-height midline** (`Y_icon_center = Y_baseline - H_cap / 2`), not raw bounding-box edges.
   - Asymmetric shapes (e.g., play triangles, directional chevrons) require `+1dp` to `+2dp` optical centroid offset along their pointing axis.
3. **Brand & Hardware Squircle Thumbnails (`ICON-03`)**
   - Hardware and OEM brand thumbnails (`vivo`, `realme`, `iPhone`, `Samsung`, `Xiaomi`, `OnePlus`) must sit inside squircle containers (`10dp`–`16dp` corner radius) with a `1dp` hairline border so light-colored device silhouettes never bleed into light card surfaces.
   - Nested containers must obey concentric radius math: `|R_outer - (R_inner + P)| <= 0.5dp`.
4. **Monochrome Surface + Single Active-Only Semantic Icon Accent (`ICON-04`)**
   - Keep inactive icons on neutral monochrome ink (`onSurfaceVariant`, ~68% contrast weight).
   - Reserve semantic color strictly for the **active** tab, selected filter, or alert-bearing status icon (using the Okabe-Ito showroom palette).
5. **TalkBack `contentDescription` Rules (`ICON-05`)**
   - Standalone `IconButton`s must have concise, action-verb `contentDescription` strings (e.g., `"Scan IMEI"`, `"Print Receipt"`, `"Delete Item"`).
   - Decorative icons paired directly beside visible text labels must set `contentDescription = null` so TalkBack does not read duplicate labels.
6. **Unified Stroke Weight (`ICON-06`)**
   - Maintain a single consistent stroke weight (`1.75dp` default, `1.5dp–2.0dp` range) across all system icons in a viewport.

---

## Formulas & Tokens

- **Touch Padding:** `P_envelope = (D_touch - D_glyph) / 2` -> `(48dp - 24dp) / 2 = 12dp`
- **Concentric Radius:** `|R_outer - (R_inner + P)| <= 0.5dp`
- **Optical Cap-Height Midline:** `Y_icon_center = Y_baseline - (H_cap / 2)`

| Token | Value | Usage |
| :--- | :--- | :--- |
| `touch_envelope_min_dp` | `48dp` | Minimum interactive hit target |
| `visual_icon_compact_dp` | `20dp` | Dense POS rows, inline chips |
| `visual_icon_standard_dp` | `24dp` | Toolbars, navigation, primary actions |
| `squircle_thumb_md_dp` | `48dp` (`12dp` radius) | `vivo`, `realme`, `iPhone` list thumbnails |
| `stroke_weight_dp` | `1.75dp` | Unified vector stroke weight |

---

## Strict Bans
- Interactive icon targets smaller than `48x48dp`.
- Multi-color rainbow icon clusters on neutral dashboards.
- Mixing hairline (`1dp`) and heavy filled icon styles in the same bar.
- Missing `contentDescription` on standalone icon actions, or non-null `contentDescription` on decorative icons next to text.
- Unframed device PNGs without squircle container + hairline border.

---

## Verified Reference Images & Evidence
- `@rozgaarrhythms` (Caption `[156]`): [093_rozgaarrhythms_DeFfJHXz7EP.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/093_rozgaarrhythms_DeFfJHXz7EP.jpg) — SF Symbols & layered icon depth.
- `@gfx.om` (Caption `[133]`): [016_gfx.om_DhcICFSNUO1.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/016_gfx.om_DhcICFSNUO1.jpg) — Structured geometric logo/icon construction.
- `@fahimfaysal09` (Caption `[123]`): [026_fahimfaysal09_Dhc4nBUJ1ny.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/026_fahimfaysal09_Dhc4nBUJ1ny.jpg) — Light & dark icon micro-animations.
- `@uiximran` (Caption `[028]` & `[032]`): [121_uiximran_DhAYW3cAlF8.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/121_uiximran_DhAYW3cAlF8.jpg), [117_uiximran_Dg9e8XnAcHn.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/117_uiximran_Dg9e8XnAcHn.jpg) — High-clarity single-accent monochrome tiles.
- `@ux_surgery` (Caption `[106]`): [043_ux_surgery_DhajmeyPt38.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/043_ux_surgery_DhajmeyPt38.jpg) — Monochrome surface with single active-only orange accent.
- `@appbrainy` (Caption `[067]`): [082_appbrainy_DhKiO8Elcwd.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/082_appbrainy_DhKiO8Elcwd.jpg) — Explicit status clarity on compact tiles.

## Per-Image Knowledge Folders (`items/`)
- [016_learn_logo_design_process_in_6_steps_save_th](items/016_learn_logo_design_process_in_6_steps_save_th/knowledge.md)
- [026_56_micro_animations_light_dark_one_seamless](items/026_56_micro_animations_light_dark_one_seamless/knowledge.md)
- [043_let_this_dashboard_cook](items/043_let_this_dashboard_cook/knowledge.md)
- [082_your_size_picker_hides_which_sizes_are_left](items/082_your_size_picker_hides_which_sizes_are_left/knowledge.md)
- [093_apple_just_laid_out_its_whole_2026_design_pl](items/093_apple_just_laid_out_its_whole_2026_design_pl/knowledge.md)
- [117_24_smartwatch_ui_tiles_micro_interactions_fo](items/117_24_smartwatch_ui_tiles_micro_interactions_fo/knowledge.md)
- [121_16_light_watch_ui_tiles_micro_interactions_i](items/121_16_light_watch_ui_tiles_micro_interactions_i/knowledge.md)
