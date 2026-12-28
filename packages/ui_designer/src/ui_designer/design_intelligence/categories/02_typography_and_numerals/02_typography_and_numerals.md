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


## Local Reference Images (`images/`)
- [138_brandingbybhawika_Dg31KsOxw4p.jpg](images/138_brandingbybhawika_Dg31KsOxw4p.jpg)
- [100_frontendjoe_DhBZzJPgPnp.jpg](images/100_frontendjoe_DhBZzJPgPnp.jpg)
- [082_appbrainy_DhKiO8Elcwd.jpg](images/082_appbrainy_DhKiO8Elcwd.jpg)
- [079_webdesignssphere_DhYpDSaj8Ib.jpg](images/079_webdesignssphere_DhYpDSaj8Ib.jpg)
- [074_gfx.om_DhZKsmxBoF4.jpg](images/074_gfx.om_DhZKsmxBoF4.jpg)
- [042_builtbyzeroth_DhcSMF-xDhd.jpg](images/042_builtbyzeroth_DhcSMF-xDhd.jpg)
- [035_mohammad_ali_121211_DhcPqPlRtFs.jpg](images/035_mohammad_ali_121211_DhcPqPlRtFs.jpg)
- [020_uiximran_DhcFn48gVcJ.jpg](images/020_uiximran_DhcFn48gVcJ.jpg)
- [054_commercefyofc_DhGSxM9FcfV.jpg](images/054_commercefyofc_DhGSxM9FcfV.jpg)
- [002_ignat.designer_DhSSk3TCoYU.jpg](images/002_ignat.designer_DhSSk3TCoYU.jpg)
- [instavault_148_sheet_2.jpg](images/instavault_148_sheet_2.jpg)
