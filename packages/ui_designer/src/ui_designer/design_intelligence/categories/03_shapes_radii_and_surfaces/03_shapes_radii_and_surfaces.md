# 03 — Concentric Radii, G2 Squircles, 15 Card Archetypes & Surface Polarity

> **Category ID**: `03_shapes_radii_and_surfaces`  
> **Corpus Grounding**: InstaVault `248` items + `UniUI 2.0` / `UniDesign` Style Gates (`GATE-RADIUS-MATH`, `GATE-GLASS-BUDGET`)

---

## 1. Concentric Corner Radius Law (`GATE-RADIUS-MATH`)
Along the $45^\circ$ corner bisector of nested rounded rectangles:
$$d(45^\circ) = (\sqrt{2} - 1)(R_{\text{inner}} + P - R_{\text{outer}}) + P$$
Setting **$R_{\text{outer}} = R_{\text{inner}} + P$** (within $\pm 0.5\text{dp}$ tolerance) keeps $d(45^\circ) = P$ strictly constant. Using equal radii on outer and inner containers causes $1.414 P$ optical corner swelling (`[057]`, `[092]`).

| Preset | Outer Radius | Inner Radius | Padding ($P$) |
| :--- | :--- | :--- | :--- |
| `BentoHero` | `24dp` | `16dp` | `8dp` |
| `StandardCard` | `20dp` | `12dp` | `8dp` |
| `CompactRow` | `16dp` | `8dp` | `8dp` |
| `PosTile` | `14dp` | `8dp` | `6dp` |

---

## 2. G2 Squircles (Continuous Curvature)
- Prefer **G2 continuous-curvature squircles** ($|x/a|^n + |y/b|^n = 1,\ n \in [4, 5]$) over abrupt circular `RoundedCornerShape` arcs on hero Bento cards, tactile POS tiles, and primary buttons.
- Eliminates the sudden curvature jump where straight edges meet corner arcs, matching OriginOS 7 and Apple HIG hardware-aligned geometry.

---

## 3. 15 Card Archetypes Taxonomy (`[017]`, `[145]`)
Select card archetypes strictly by functional role:
1. **Containment**: `Simple`, `Outline`, `Split`, `Dashed`
2. **Depth**: `Stacked`, `Floating`, `Offset`, `Inset`
3. **Semantic**: `Accent`, `Ticket`, `Glow`
4. **Decorative**: `Fold`, `Glass`, `Gradient`, `Cut Corner`

### `<360dp` Mobile POS Card Allowlist
On narrow `<360dp` POS screens, **ban** `Fold`, `Offset`, `Ticket`, and `Glow` cards. Restrict strictly to:
- **`Simple`** (standard content containment)
- **`Outline`** (`1dp` hairline border, $\ge 3.0:1$ contrast)
- **`Accent`** (exception / active selection highlight)
- **`Split`** (label vs tabular action/value split)
- **`Dashed`** (empty-state drop/create zone only)

---

## 4. Surface Polarity: Light Soft Shadows vs Dark `1dp` Specular Hairlines
- **Light Mode (`#F5F3EE` / `#FFF8F4`)**: Separate cards with `1dp` warm-tinted strokes (`rgba(23,32,51,0.12)`) or soft low-alpha elevation shadows.
- **Dark Mode (`#0E1116`–`#232A36`)**: Drop shadows disappear against dark obsidian. Separate Z-tiers using stepped OKLCH luminance ($\Delta L \in [0.03, 0.05]$) paired with **`1dp` specular hairline borders** (`rgba(255, 255, 255, 0.10)`).
- **Glass Budget (`GATE-GLASS-BUDGET`)**: Cap optical glass at `<= 2` surfaces/viewport on `API 33+` (`8.33ms` 120Hz budget), `<= 1` on `API 31–32` (`1.15–1.25x` saturation boost), and `0` live blur on `API <= 30` (opaque `92–96%` matte + `1dp` hairline).

---

## 5. Strict Bans
- **No equal radii on nested containers** (violates $R_{\text{outer}} = R_{\text{inner}} + P$).
- **No `Fold`, `Offset`, `Ticket`, or `Glow` cards** on `<360dp` POS viewports.
- **No dark-mode shadow-only elevation** without `1dp` `rgba(255,255,255,0.10)` hairlines.
- **No glass-on-glass stacking** or live blur on `API <= 30`.

---

## 6. Verified Reference Images
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/057_uiuxmanuel_DhJS3rnhj8L.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/132_deluxewebsite_DhF9maINQsY.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/004_uiux.subash_DhC_rNftIgE.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/092_bee_ui.ux_DhXvO9tEX6B.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/055_bee_ui.ux_DhFps5gjRD-.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/108_uxdeepdesign_Dg4InTFzcoQ.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/105_alexander.tiler_DgONpXoN_mR.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing_Recent/010_uxmurad_DhcBOoQBLnm.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault/downloads/UI_Designing/011_ali.builds.things_DhM5wJeTBda.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0/packages/ui_designer/src/ui_designer/design_intelligence/reference_assets/instavault_148_sheet_3.jpg`
- `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0/packages/ui_designer/src/ui_designer/design_intelligence/reference_assets/instavault_148_sheet_6.jpg`


## Local Reference Images (`images/`)
- [057_uiuxmanuel_DhJS3rnhj8L.jpg](images/057_uiuxmanuel_DhJS3rnhj8L.jpg)
- [132_deluxewebsite_DhF9maINQsY.jpg](images/132_deluxewebsite_DhF9maINQsY.jpg)
- [004_uiux.subash_DhC_rNftIgE.jpg](images/004_uiux.subash_DhC_rNftIgE.jpg)
- [092_bee_ui.ux_DhXvO9tEX6B.jpg](images/092_bee_ui.ux_DhXvO9tEX6B.jpg)
- [055_bee_ui.ux_DhFps5gjRD-.jpg](images/055_bee_ui.ux_DhFps5gjRD-.jpg)
- [108_uxdeepdesign_Dg4InTFzcoQ.jpg](images/108_uxdeepdesign_Dg4InTFzcoQ.jpg)
- [105_alexander.tiler_DgONpXoN_mR.jpg](images/105_alexander.tiler_DgONpXoN_mR.jpg)
- [010_uxmurad_DhcBOoQBLnm.jpg](images/010_uxmurad_DhcBOoQBLnm.jpg)
- [011_ali.builds.things_DhM5wJeTBda.jpg](images/011_ali.builds.things_DhM5wJeTBda.jpg)
- [instavault_148_sheet_3.jpg](images/instavault_148_sheet_3.jpg)
- [instavault_148_sheet_6.jpg](images/instavault_148_sheet_6.jpg)
