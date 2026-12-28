# 01 — Color Science, Perceptual Contrast & Living Spectrum Tokens

> **Category ID**: `01_color_and_contrast`  
> **Corpus Grounding**: InstaVault `248` items + `UniUI 2.0` / `UniDesign` Style Gates (`GATE-APCA-BODY`, `GATE-WCAG-BORDER`)

---

## 1. Core Principles & Harmony Geometry
- **60-30-10 Volumetric Budget** (`[006]`, `[069]`, `[118]`, `[149]`, `[202]`):
  - **60%** dominant neutral/tinted canvas (`#F5F3EE` / `#FFF8F4` light, `#0E1116` dark).
  - **30%** secondary structural surfaces & containers.
  - **<= 10%** high-chroma primary CTAs and semantic status signals. Never size a third accent equally (`[165]`).
- **Tint Your Grays** (`[165]` `@designmotionhq`): Add `4%–9%` warm or brand undertone to all neutral grays and hairline borders; never use dead achromatic gray.
- **Thermal Relativity Axis** (`[127]` `@colorhexcom`):
  - **Warm Pole**: `#EE4E26` ($Y = 0.238$, OKLCH $h \approx 32^\circ$).
  - **Cool Pole**: `#0F9A93` ($Y = 0.253$, OKLCH $h \approx 183^\circ$, $\Delta h \approx 151^\circ$).
  - Complementary pairings cross the wheel warm-to-cool (e.g., `#F8B22B` $\leftrightarrow$ `#4A489E`, `#E8442C` $\leftrightarrow$ `#1B9C82`).

---

## 2. Mathematical Proofs & Formulas

### 2.1 Tint / Tone / Shade Affine Algebra (`[036]`, `[046]`)
$$\text{Mix}(B, M, \alpha) = (1 - \alpha)B + \alpha M$$
Applied to reference blue `#1F5AD6` (`RGB(31, 90, 214)`):
- **Tints** ($M = \text{White}$): `#4B7ADE`, `#789CE6`, `#A5BDEE`, `#D2DEF6`
- **Tones** ($M = \text{Gray}$): `#3261C4`, `#4569B3`, `#5970A2`, `#6C7891`
- **Shades** ($M = \text{Black}$): `#1848AB`, `#123680`, `#0C2455`, `#06122A`

### 2.2 Muddy-Gradient Avoidance Proof (`[016]`)
Linear sRGB interpolation between complementary colors cuts through the interior of the chromaticity diagram, producing an olive-brown midpoint `(127.5, 127.5, 0)` at $t=0.5$ with a gamma luminance dip of $0.5^{2.2} \approx 0.218$.
- **Fix**: Restrict sRGB gradient endpoints to **$|\Delta h| \le 60^\circ$**, or interpolate in **OKLCH polar coordinates** (`oklch()`).

### 2.3 Showroom Glare & APCA Perceptual Contrast
Under $600\text{–}1500\text{ lux}$ showroom veiling glare ($L_{\text{glare}} \approx 15\text{–}35\text{ cd/m}^2$):
$$CR_{\text{eff}} = \frac{L_{\text{fg}} + L_{\text{glare}}}{L_{\text{bg}} + L_{\text{glare}}}$$
- **Dark-Mode WCAG Illusion**: `#EE4E26` on `#0B1026` passes **WCAG 5.15:1** yet scores **APCA $L_c = -38.2$** (unreadable).
- **Matte Neumorphism Failure**: `#D2DEF6` on `#FFFFFF` scores **WCAG 1.35:1, APCA $L_c = 17.3$**.
- **Enforced Thresholds**:
  - `GATE-APCA-BODY`: **$|L_c| \ge 75$** for body/ledger text ($\ge 14\text{sp}$, `w400+`); **$|L_c| \ge 60$** for UI labels.
  - `GATE-WCAG-BORDER`: **$\ge 3.0:1$** contrast (`1dp–1.5dp` strokes) for interactive borders, toggles, and focus rings.

---

## 3. Sovereign Living Spectrum & Dark Obsidian Tokens

### 3.1 Sovereign Living Spectrum (`UniUI 2.0`)
| Token Role | Value | Usage |
| :--- | :--- | :--- |
| Warm Alabaster Canvas | `#F5F3EE` | Primary daylight canvas (60% budget) |
| Terracotta / Coral Primary | `#C24521` | Primary brand CTA & active focus (<=10% budget) |
| Kinetic Volt Lime | `#D9FF3F` | High-energy kinetic highlight / badge accent |
| Semantic Orb | `UniOrb` | Living ambient status/agent orb token |

### 3.2 Dark Obsidian Halation-Free Ramp
Pure `#000000` dilates the iris and causes `#FFFFFF` text to bloom (astigmatism halation) plus OLED black-smear. Use stepped OKLCH luminance ($\Delta L \in [0.03, 0.05]$):
- `S0`: `#0E1116` | `S1`: `#14181F` | `S2`: `#1B212B` | `S3`: `#232A36`
- Primary Ink `I0`: `#E6EDF3` (or warm ivory `#F3EFE6`)
- Hairline Border: `rgba(255, 255, 255, 0.10)`

### 3.3 Okabe-Ito 8-Color CVD-Safe Palette (Reports & Inventory)
| Slot | Semantic Role | Hex | OKLCH (`L C H`) |
| :--- | :--- | :--- | :--- |
| **C1** | Primary Revenue / Sales | `#0052CC` | `0.48 0.19 262°` |
| **C2** | UPI / Digital Settlements | `#008793` | `0.56 0.11 205°` |
| **C3** | Cash / Settled Profit | `#007A4D` | `0.51 0.14 158°` |
| **C4** | Pending / Low Stock Warning | `#D97706` | `0.68 0.17 65°` |
| **C5** | Credit / Khata Due | `#D55E00` | `0.60 0.19 44°` |
| **C6** | Returns / Loss / Overdue | `#BE123C` | `0.49 0.20 12°` |
| **C7** | Accessories / Secondary Cat. | `#7E22CE` | `0.48 0.23 305°` |
| **C8** | Dead Stock / Baseline | `#64748B` | `0.55 0.03 255°` |

---

## 4. Strict Bans
- **No `#000000` or `#FFFFFF` pure extremes** on primary surfaces.
- **No complementary sRGB gradients** ($|\Delta h| > 60^\circ$).
- **No translucent `alpha = 0.14f` status pills** on warm surfaces (use filled `status` + `onStatus` pairs).
- **No shadow-only neumorphism** without $\ge 3.0:1$ border contrast.

---

## 5. Verified Reference Images
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/022_colorhexcom_DgpphOVziHk.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/113_colorhexcom_DhS2KvnhCdz.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/122_colorhexcom_Dg7rGaGhKUg.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/143_colorhexcom_DgAcxI0v7gL.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/133_raghav_graphix_Dguej_ozqWd.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/001_gfx.om_DhddMqENGBs.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/031_revixsolutions_DhYbnoCA_ff.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/080_falandocomdaniel_Dgiu5ACpHEQ.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/084_designmotionhq_Df9fWE8hcgI.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/100_webconbelen_Dffjxi1sJBU.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/047_quanovaai_DhDE3tvpMEI.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/056_leohartman.ai_Dg8UnRcoQVf.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0/packages/ui_designer/src/ui_designer/design_intelligence/reference_assets/instavault_148_sheet_1.jpg`

## Per-Image Knowledge Folders (`items/`)
- [001_learn_color_harmony_in_6_formulas_save_this](items/001_learn_color_harmony_in_6_formulas_save_this/knowledge.md)
- [022_six_color_families_and_each_one_has_a_warm_s](items/022_six_color_families_and_each_one_has_a_warm_s/knowledge.md)
- [031_3_colours_future_dashboard](items/031_3_colours_future_dashboard/knowledge.md)
- [047_comment_color_and_i_ll_dm_you_the_3_palettes](items/047_comment_color_and_i_ll_dm_you_the_3_palettes/knowledge.md)
- [056_a_30_second_design_rule_a_full_colour_palett](items/056_a_30_second_design_rule_a_full_colour_palett/knowledge.md)
- [080_repara_onde_fica_a_cor_que_pede_o_clique](items/080_repara_onde_fica_a_cor_que_pede_o_clique/knowledge.md)
- [084_two_colors_that_match_then_a_third_one_shows](items/084_two_colors_that_match_then_a_third_one_shows/knowledge.md)
- [100_dos_colores_hacen_una_web_correcta_el_tercer](items/100_dos_colores_hacen_una_web_correcta_el_tercer/knowledge.md)
- [113_tint_tone_and_shade_all_from_one_blue](items/113_tint_tone_and_shade_all_from_one_blue/knowledge.md)
- [122_bright_paint_straight_from_the_tube_rarely_l](items/122_bright_paint_straight_from_the_tube_rarely_l/knowledge.md)
- [133_gradient_lagaya_aur_design_premium_ki_jagah](items/133_gradient_lagaya_aur_design_premium_ki_jagah/knowledge.md)
- [143_save_this_before_your_next_colour_decision](items/143_save_this_before_your_next_colour_decision/knowledge.md)
- [instavault_148_sheet_1](items/instavault_148_sheet_1/knowledge.md)
