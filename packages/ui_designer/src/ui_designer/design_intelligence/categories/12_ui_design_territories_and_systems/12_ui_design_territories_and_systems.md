# 12 — Visual Territories, Hybrid DNA, Breakpoints & Deterministic Style Gates

> **Source**: `UniUI 2.0` (`VISUAL_LAB.md`, `style_gate.py`, `originos7_interactions.py`, `instavault_248_knowledge.json`) + `InstaVault 248` (`@uiuxmanuel`, `@davidm_ai`, `@revixsolutions`, `@appbrainy`, `@uixlokesh`, `@ignat.designer`).

---

## 1. The 4 Visual Territories

| Territory | Moodboard & Tokens | Best Suited For | Weighted Score |
| :--- | :--- | :--- | :---: |
| **T1 Warm Editorial** *(Selected)* | Canvas `#F5F0E9`, Surface `#FFFCF8`, Ink `#26312F`, Accent `#B96545` | Owner dashboards, retail ops, customer flows | **4.40 / 5** |
| **T2 Natural Enterprise** *(Support)* | Mineral white/warm grey, crisp 1dp borders, high density | Inventory, finance, analytics, admin | **4.25 / 5** |
| **T3 Soft Modern** | Porcelain, mist blue, open whitespace, light translucency | Mobile onboarding, lightweight tasks | **3.75 / 5** |
| **T4 Precision Contrast** | High-signal ink, crisp dividers, single accent | POS billing, approvals, exceptions | **4.05 / 5** |

---

## 2. Hybrid DNA Synthesis (`35 / 30 / 20 / 15`)

- **35% Intent-Driven Adaptive UI**: Contextual actions, `UniCortexIntentDock`, calm exception triage.
- **30% TE / Braun Hardware Precision**: Tactile controls, unmistakable labels, `1dp` hairlines, zero clutter.
- **20% Deep Space Obsidian Dark Mode**: Stepped luminance (`S0 #0E1116` -> `S1 #14181F` -> `S2 #1B212B` -> `S3 #232A36`) + `I0 #E6EDF3` + `rgba(255,255,255,0.10)` borders — prevents astigmatism halation.
- **15% NeoPOP Crisp Contrast**: Sharp interactive boundaries and high-visibility CTAs.

---

## 3. Cross-Device Breakpoints

| Tier | Width | Grid & Panes | Navigation & AI Surface |
| :--- | :--- | :--- | :--- |
| **Compact** | `360–599dp` | `4` cols, `1` pane | Bottom bar + floating `UniCortex` capsule |
| **Medium** | `600–1199dp` | `8` cols, `2` panes (`45/55`, `16dp` hinge) | Navigation rail |
| **Expanded** | `1200dp+` | `12` cols, `3` panes | Persistent left drawer + center Bento + right `UniCortex` panel |

---

## 4. The 6 Deterministic Style Gate Compiler Rules

| Gate ID | Formula / Metric | Pass Threshold |
| :--- | :--- | :--- |
| **`GATE-APCA-BODY`** | APCA `\|Lc\|` | `>= 75` body (`>=14sp`), `>= 60` UI label; ban `#000000`/`#FFFFFF` |
| **`GATE-WCAG-BORDER`** | WCAG 2.2 SC 1.4.11 | `>= 3.0:1` non-text contrast on `1.0–1.5dp` strokes |
| **`GATE-RADIUS-MATH`** | `\|R_outer - (R_inner + P)\|` | `<= 0.5dp` (e.g. `24dp = 16dp + 8dp`) |
| **`GATE-BENTO-SPAN`** | `S_k = k*u + (k-1)*g` | `\|W - S_k\| <= 1dp`, `g mod 4 == 0`, `4–9` modules/viewport |
| **`GATE-TYPO-FLOOR`** | `tnum, lnum` + scale | `>= 12sp` body, `>= 11sp` micro/badge |
| **`GATE-GLASS-BUDGET`** | Glass surfaces / viewport | `<= 2` (`API 33+`), `<= 1` (`API 31–32`), `0` (`<= API 30`) |

---

## 5. Verified Reference Images

- [UNIUI_2_APPROVED_DESIGN.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge%203.0/PLANNING/unidesigner/UNIUI_2_APPROVED_DESIGN.jpg) — T1 Warm Editorial North Star
- [057_uiuxmanuel_DhJS3rnhj8L.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/057_uiuxmanuel_DhJS3rnhj8L.jpg) — Concentric Radius Math
- [031_revixsolutions_DhYbnoCA_ff.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/031_revixsolutions_DhYbnoCA_ff.jpg) — Deep Space 60-30-10
- [082_appbrainy_DhKiO8Elcwd.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/082_appbrainy_DhKiO8Elcwd.jpg) — Typography Floor (`9px` failure)
- [058_uixlokesh_DhZ1X_cML90.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/058_uixlokesh_DhZ1X_cML90.jpg) — TE/Braun Tactile Hardware Controls
- [013_davidm_ai_Dg2fuYFg6xd.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/013_davidm_ai_Dg2fuYFg6xd.jpg) — Responsive Bento Grid
- [002_ignat.designer_DhSSk3TCoYU.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/002_ignat.designer_DhSSk3TCoYU.jpg) — 49 Typed UI Components
- [instavault_148_sheet_3.jpg](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge%203.0/packages/ui_designer/src/ui_designer/design_intelligence/reference_assets/instavault_148_sheet_3.jpg) — Contact Sheet 3

## Per-Image Knowledge Folders (`items/`)
- [002_not_one_flat_image_this_dashboard_is_49_real](items/002_not_one_flat_image_this_dashboard_is_49_real/knowledge.md)
- [013_responsive_bento_grid_for_agentic_ui](items/013_responsive_bento_grid_for_agentic_ui/knowledge.md)
- [031_3_colours_future_dashboard](items/031_3_colours_future_dashboard/knowledge.md)
- [041_turn_it_on_watch_the_studio_disappear](items/041_turn_it_on_watch_the_studio_disappear/knowledge.md)
- [057_follow_for_more_ui_design_tips](items/057_follow_for_more_ui_design_tips/knowledge.md)
- [058_amber_mint_or_violet_which_dark_mode_ui_woul](items/058_amber_mint_or_violet_which_dark_mode_ui_woul/knowledge.md)
- [060_button_ui_design_5_rules_for_the_perfect_but](items/060_button_ui_design_5_rules_for_the_perfect_but/knowledge.md)
- [082_your_size_picker_hides_which_sizes_are_left](items/082_your_size_picker_hides_which_sizes_are_left/knowledge.md)
- [uniui_2_approved_desktop_mobile_blueprint](items/uniui_2_approved_desktop_mobile_blueprint/knowledge.md)
- [instavault_148_sheet_3](items/instavault_148_sheet_3/knowledge.md)
