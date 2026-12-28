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
