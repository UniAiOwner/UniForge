# Insurance Portal V4

- **Category**: `Data Visualization & Financial Ledgers (Cleveland-McGill, Okabe-Ito & Compose Canvas)` (`09_data_viz_and_financial_ledgers`)
- **Creator**: `@nuvio.on`
- **Shortcode**: `Dhdhb9gvlb_` | **Source**: https://www.instagram.com/p/Dhdhb9gvlb_/
- **Reference Image**: `014_nuvio.on_Dhdhb9gvlb_.jpg`

![Insurance Portal V4](014_nuvio.on_Dhdhb9gvlb_.jpg)

## Original Caption / Context
> Insurance Portal V4 ⏳
> 
> Nine policies expire by December 31, and nobody has called yet. It's Sunday, December 27 at Vale Seguro Corretora. Renata opens the portal and sees R$ 14.300 in premiums up for renewal this week. Any client she doesn't call before December 31 is already getting a quote somewhere else. The S8 bar is the tallest on the chart, so she knows which week to clear first.
> 
> ⚡ HTML + CSS + JS, runs in the browser, ready to edit
> 📅 Policies due this week counted, with a 9 badge on Renewals
> 💰 Premiums to renew and the renewal goal shown in R$ and %
> 
> 💬 Comment BROKER and I'll DM you the live demo.
> 🇧🇷 Comenta BROKER que eu te mando a demo ao vivo.
> 
> 📤 Tag someone who needs to see this.
> 
> 🛒 The code for this screen is in the store: link in bio.
> 
> #insurance #insurancebroker #insuranceagent #renewals #nuvio

## Linked Evidence & Engineering Rules
- {'corpus_index': '135', 'shortcode': 'Dhdhb9gvlb_', 'creator': '@nuvio.on', 'pattern': 'Rank-1 Common-Scale Bar Chart — tallest bar (S8) immediately surfaces urgent weekly renewals'}
- {'corpus_index': '212', 'shortcode': 'DhNbeHnz6u-', 'creator': '@nuvio.on', 'pattern': 'Risk-Sorted Financial Ledger — overdue payroll/accounts sorted by deadline and rupee exposure'}
- {'corpus_index': '224', 'shortcode': 'DhVJ2rICz41', 'creator': '@nuvio.on', 'pattern': 'Deadline & Exposure Badge — single-glance pending count + financial total'}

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
