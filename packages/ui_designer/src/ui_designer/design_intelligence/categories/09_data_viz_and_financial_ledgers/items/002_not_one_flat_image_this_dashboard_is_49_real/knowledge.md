# Not one flat image. This dashboard is 49 real parts

- **Category**: `Data Visualization & Financial Ledgers (Cleveland-McGill, Okabe-Ito & Compose Canvas)` (`09_data_viz_and_financial_ledgers`)
- **Creator**: `@ignat.designer`
- **Shortcode**: `DhSSk3TCoYU` | **Source**: https://www.instagram.com/p/DhSSk3TCoYU/
- **Reference Image**: `002_ignat.designer_DhSSk3TCoYU.jpg`

![Not one flat image. This dashboard is 49 real parts](002_ignat.designer_DhSSk3TCoYU.jpg)

## Original Caption / Context
> Not one flat image. This dashboard is 49 real parts.
> 
> Pull it apart and every part has a name:
> → navigation: NavItem, RailItem, SearchField, UserCard
> → lists: WorkflowRow, ApprovalCard, Tabs, TableHeader
> → data: StatBlock, RunsChart, InsightBar, Legend
> → controls: Button, SegmentedControl, LinkButton
> 
> Flip it to dark and the same parts snap back. 30 screens like this, 50+ components, in Figma and HTML, plus React from Commercial up.
> 
> Save this for your next dashboard. Your personal discount is waiting at the link in bio.
> 
> #designsystem #uikit #figma #dashboarddesign #uidesign

## Linked Evidence & Engineering Rules
- {'corpus_index': '242', 'shortcode': 'DhVVkxCiERk', 'creator': '@ignat.designer', 'pattern': "Signal Compression ('1,284 signals in. 3 out.') — surfaces only human-actionable exceptions"}
- {'corpus_index': '163', 'shortcode': 'Df6pH6MsJ13', 'creator': '@ignat.designer', 'pattern': 'Decision-First Dashboard — a dashboard is where someone decides what to do next, not a passive report'}
- {'corpus_index': '247', 'shortcode': 'DhSSk3TCoYU', 'creator': '@ignat.designer', 'pattern': 'Modular StatBlock & RunsChart Anatomy — 1 metric + 1 delta badge + 1 micro-context'}

### Category Rules Applied
- **VIZ-01**: {'id': 'VIZ-01', 'name': 'Cleveland & McGill (1984) Bar-First Hierarchy', 'spec': 'Prefer Rank-1 encodings (position along a common zeroed baseline: vertical/horizontal bar charts, aligned sparklines) for revenue, cash vs UPI splits, and stock comparisons. Never use Rank-3/4 angle/area encodings for >3 categories.', 'severity': 'CRITICAL'}
- **VIZ-02**: {'id': 'VIZ-02', 'name': 'Multi-Category Donut & Alpha-Fade Bar Ban', 'spec': 'Strictly BAN multi-category donut/pie charts with >3 slices (2.5x-3x perceptual error inflation) and vertical alpha-fading gradient bars (obscures bar top endpoint). Use solid bars with pre-attentive single-accent spotlighting.', 'severity': 'CRITICAL'}
- **VIZ-03**: {'id': 'VIZ-03', 'name': 'Okabe-Ito 8-Color Showroom Palette (C1-C8)', 'spec': 'All charts, KPI deltas, and ledger status dots MUST use the Okabe-Ito / OKLCH-spaced 8-color palette (C1 #0052CC Revenue, C2 #008793 UPI, C3 #007A4D Cash, C4 #D97706 Pending/Low Stock, C5 #D55E00 Khata Due, C6 #BE123C Returns/Overdue, C7 #7E22CE Accessories, C8 #64748B Dead Stock).', 'severity': 'CRITICAL'}
- **VIZ-04**: {'id': 'VIZ-04', 'name': 'Cubic-Bezier Area Sparklines & #14161B Callout Pills', 'spec': 'Trend sparklines use smooth Cubic-Bezier paths with subtle tonal area fill (no muddy sRGB complement stops) and interactive #14161B floating callout pills displaying exact Long paise values in tabular figures (tnum, lnum).', 'severity': 'HIGH'}
- **VIZ-05**: {'id': 'VIZ-05', 'name': 'Exception-First KPIs (Stock & Attention)', 'spec': "Screen 1 KPIs lead with actionable risk ('Stock & Attention': overdue Khata, low-stock SKUs, pending GST/e-Invoice sync) using 1 metric + 1 delta badge + 1 micro-context. Healthy rows remain muted (C8); only exceptions receive high-chroma C4/C5/C6 dots.", 'severity': 'HIGH'}

### Bans / Anti-Patterns
- Multi-category donut or pie charts with >3 slices.
- Vertical alpha-fading gradient bars that blur the top magnitude edge.
- Floating-point (Float/Double) currency values in chart models or financial ledgers.
- Allocating Paint, Path, or Brush objects inside Compose Canvas onDraw.
