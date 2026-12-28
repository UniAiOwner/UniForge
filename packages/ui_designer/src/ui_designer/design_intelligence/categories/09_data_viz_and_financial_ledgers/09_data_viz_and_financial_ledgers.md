# Category 09 — Data Visualization & Financial Ledgers

> **Source Corpus**: `248`-item InstaVault (`UI Designing`) + `UniUI 2.0` Financial & Canvas Rules  
> **Core Standards**: Cleveland & McGill (1984) Bar-First Hierarchy, Okabe-Ito 8-Color Palette (`C1`–`C8`), Cubic-Bezier Sparklines (`#14161B` Pill), Exception-First KPIs, `@Immutable Long` Paise Compose Canvas.

---

## 1. Cleveland & McGill (1984) Perceptual Hierarchy
* **Rank 1 (Gold Standard — Common Zeroed Baseline)**: Use vertical/horizontal bar charts and aligned sparklines (`[065]`, `[135]`, `[247]`) for revenue, Cash vs UPI splits, and stock aging.
* **Ban Multi-Category Donuts (`> 3` slices)**: Angle/area encodings (`[131]`, `[214]`) inflate estimation error by **`2.5x–3x`**. Restrict rings strictly to single-metric targets (`<= 3` slices, `[230]`).
* **Ban Alpha-Fading Gradient Bars**: Vertical alpha fades obscure the top endpoint (`[224]`, `[233]`). Use solid bars with a single pre-attentive accent spotlight (`[065]`).

## 2. Okabe-Ito / OKLCH-Spaced 8-Color Showroom Palette
Colorblind-safe (`Protanopia / Deuteranopia / Tritanopia`) and `600–1500 lux` showroom glare-safe:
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

## 3. Cubic-Bezier Sparklines & Exception-First KPIs (`Stock & Attention`)
* **Cubic-Bezier Area Sparklines (`[056]`, `[140]`)**: Smooth Bezier curves with tonal area fill and interactive **`#14161B` floating callout pills** showing exact `Long` paise figures in `tnum, lnum`.
* **Exception-First KPIs (`[150]`, `[242]`, `[163]`, `[212]`)**: Screen 1 leads with **Stock & Attention** (overdue Khata, low-stock SKUs, pending sync) using `1 metric + 1 delta badge + 1 micro-context` (`StatBlock`). Healthy rows stay muted (`C8`); exceptions get `C4`/`C5`/`C6` dots.

## 4. `@Immutable Long` Paise Compose Canvas Rules
1. **Immutable Integer Models**: All chart data classes MUST be `@Immutable` and store currency strictly as `Long` paise (Law ACC-001).
2. **Zero OnDraw Allocations**: Pre-allocate `Paint`, `Path`, and `Brush` via `remember` outside `Canvas { ... }`.
3. **Tabular Figures & Row Budgeting**: All rupee totals use `fontFeatureSettings = "tnum, lnum"` inside `clipToBounds` columns; flexible ledger labels MUST use `Modifier.weight(1f, fill = false)` + `maxLines = 1` + `TextOverflow.Ellipsis`.

## Per-Image Knowledge Folders (`items/`)
- [002_not_one_flat_image_this_dashboard_is_49_real](items/002_not_one_flat_image_this_dashboard_is_49_real/knowledge.md)
- [007_1_284_signals_in_3_out](items/007_1_284_signals_in_3_out/knowledge.md)
- [008_rayva_sales_crm_and_invoicing_template_take](items/008_rayva_sales_crm_and_invoicing_template_take/knowledge.md)
- [009_finexy_finance_saas_dashboard_design](items/009_finexy_finance_saas_dashboard_design/knowledge.md)
- [014_insurance_portal_v4](items/014_insurance_portal_v4/knowledge.md)
- [018_nine_rings_one_glance](items/018_nine_rings_one_glance/knowledge.md)
- [019_healthcare_dashboard_medical_saas_platform](items/019_healthcare_dashboard_medical_saas_platform/knowledge.md)
- [025_rental_portal_v2](items/025_rental_portal_v2/knowledge.md)
- [035_at_noon_the_chart_shows_a_stress_spike_at_76](items/035_at_noon_the_chart_shows_a_stress_spike_at_76/knowledge.md)
- [037_hr_portal_v4](items/037_hr_portal_v4/knowledge.md)
- [042_your_numbers_don_t_have_to_be_boring](items/042_your_numbers_don_t_have_to_be_boring/knowledge.md)
- [050_coral_cobalt_or_emerald_which_color_theme_wi](items/050_coral_cobalt_or_emerald_which_color_theme_wi/knowledge.md)
- [084_before_after](items/084_before_after/knowledge.md)
- [086_this_week_i_went_through_50_real_saas_dashbo](items/086_this_week_i_went_through_50_real_saas_dashbo/knowledge.md)
- [093_dashboard_but_liquid](items/093_dashboard_but_liquid/knowledge.md)
- [099_9_notifications_4_need_you](items/099_9_notifications_4_need_you/knowledge.md)
- [148_12_charts_one_soft_loop](items/148_12_charts_one_soft_loop/knowledge.md)
- [instavault_older_sheet_1](items/instavault_older_sheet_1/knowledge.md)
