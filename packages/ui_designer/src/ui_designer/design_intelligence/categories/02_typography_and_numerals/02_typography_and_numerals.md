# 02 — Typography Scale, Font Pairing & Tabular Numeral Physics

> **Category ID**: `02_typography_and_numerals`  
> **Corpus Grounding**: InstaVault `248` items + `UniUI 2.0` / `UniDesign` Style Gate (`GATE-TYPO-FLOOR`, `DQR-HIERARCHY-SCALE`)

---

## 1. Font Pairing Taxonomy (`[011]`, `[049]`, `[075]`)
| Pairing Profile | Primary Sans | Monospace / Numerals | Display / Body (sp) | Line Height | Best For |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Clinical & Enterprise** | `Inter` / `Roboto` | `JetBrains Mono` | `32` / `15` | `1.40x` | POS Billing, Inventory Ledgers |
| **Expressive Editorial** | `Plus Jakarta Sans` / `Noto Sans` | `Fira Code` | `40` / `16` | `1.50x` | Commerce Showcase, Briefings |
| **Accessibility-First** | `Atkinson Hyperlegible` | `Roboto Mono` | `36` / `17` | `1.55x` | Pharmacy, High-Glare Showroom |
| **Minimal Swiss** | `Space Grotesk` / `Inter` | `IBM Plex Mono` | `38` / `15` | `1.45x` | Developer Tools, Liquid Glass HUD |

---

## 2. Scale, Floor & Optical Baseline Rules

### 2.1 Hierarchy Scale (`DQR-HIERARCHY-SCALE`)
$$\frac{S_{\text{headline}}}{S_{\text{body}}} \ge 1.5 \quad (\text{Editorial split } \ge 2.2\times)$$
- Passes the **500ms Squint Test**: users immediately distinguish KPI totals, section headers, and supporting metadata.

### 2.2 Legibility Floors (`GATE-TYPO-FLOOR`)
- **Body Minimum**: `>= 12sp` (`15sp–16sp` standard for showroom/POS).
- **Micro / Badge Minimum**: `>= 11sp`. Sub-11sp text (such as the `9px` grey stock line exposed in `[067]` `@appbrainy`) is strictly banned.
- **Dark-Mode Tracking**: Add `+0.01em` letter spacing on dark obsidian surfaces to offset perceptual stroke bloom.

### 2.3 Optical Font Padding (`includeFontPadding = false`)
In Jetpack Compose, all `TextStyle` definitions **MUST** set:
```kotlin
platformStyle = PlatformTextStyle(includeFontPadding = false)
```
This eliminates legacy Android vertical ascent/descent padding so text centers optically inside pills, `UniStatusBadge` chips, and `48dp` buttons.

---

## 3. Tabular Numerals, Odometer Drums & Unit-Value Decoupling

### 3.1 Tabular Lining Numerals (`tnum, lnum`)
All KPI figures, rupee totals, GST splits, countdowns, and odometer digits **MUST** declare:
```kotlin
fontFeatureSettings = "tnum, lnum"
```
Proportional numerals (`pnum`) cause horizontal column wobble when values update live.

### 3.2 Odometer Digit Drums Inside `clipToBounds` (`[107]`, `[114]`, `[129]`)
- Animate each digit in its own vertical column wrapped in `Modifier.clipToBounds()`.
- Combined with `tnum, lnum`, column width stays strictly constant (`W_column = N * W_glyph(tnum)`), preventing adjacent labels or currency symbols from shifting.

### 3.3 Unit-Value Decoupling & Anti-Starvation Budgeting
- **Decouple Units**: Render currency prefixes (`₹`) and units (`pcs`, `%`, `GB`) at a smaller scale or muted secondary ink weight so the primary numeric magnitude scans first.
- **Anti-Starvation Row Budgeting**: In any horizontal `Row` containing dynamic labels and right-aligned `tnum` figures or badges, the flexible text **MUST** declare `Modifier.weight(1f, fill = false)` with `maxLines = 1` and `TextOverflow.Ellipsis`.

---

## 4. Strict Bans
- **No `< 11sp` text** anywhere in the UI.
- **No `pnum` (proportional) digits** in financial, KPI, or timer displays.
- **No unclipped odometer animations** (always use `clipToBounds()`).
- **No `includeFontPadding = true`** in Compose `TextStyle` tokens.

---

## 5. Verified Reference Images
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/138_brandingbybhawika_Dg31KsOxw4p.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/100_frontendjoe_DhBZzJPgPnp.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/082_appbrainy_DhKiO8Elcwd.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/079_webdesignssphere_DhYpDSaj8Ib.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/074_gfx.om_DhZKsmxBoF4.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/042_builtbyzeroth_DhcSMF-xDhd.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/035_mohammad_ali_121211_DhcPqPlRtFs.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/020_uiximran_DhcFn48gVcJ.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/054_commercefyofc_DhGSxM9FcfV.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/002_ignat.designer_DhSSk3TCoYU.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0/packages/ui_designer/src/ui_designer/design_intelligence/reference_assets/instavault_148_sheet_2.jpg`

## Per-Image Knowledge Folders (`items/`)
- [002_not_one_flat_image_this_dashboard_is_49_real](items/002_not_one_flat_image_this_dashboard_is_49_real/knowledge.md)
- [020_16_ways_to_make_waiting_feel_good](items/020_16_ways_to_make_waiting_feel_good/knowledge.md)
- [035_watch_the_price_when_i_switch_to_yearly](items/035_watch_the_price_when_i_switch_to_yearly/knowledge.md)
- [042_your_numbers_don_t_have_to_be_boring](items/042_your_numbers_don_t_have_to_be_boring/knowledge.md)
- [054_website_details_that_make_your_site_feel_exp](items/054_website_details_that_make_your_site_feel_exp/knowledge.md)
- [074_font_pairing_par_2](items/074_font_pairing_par_2/knowledge.md)
- [079_a_luxury_watch_e_commerce_website_concept_fo](items/079_a_luxury_watch_e_commerce_website_concept_fo/knowledge.md)
- [082_your_size_picker_hides_which_sizes_are_left](items/082_your_size_picker_hides_which_sizes_are_left/knowledge.md)
- [100_react_navbars_part_06](items/100_react_navbars_part_06/knowledge.md)
- [138_12_font_pairings_to_keep_your_brand_visuals](items/138_12_font_pairings_to_keep_your_brand_visuals/knowledge.md)
- [instavault_148_sheet_2](items/instavault_148_sheet_2/knowledge.md)
