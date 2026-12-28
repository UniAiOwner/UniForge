# 9 notifications. 4 need you

- **Category**: `Data Visualization & Financial Ledgers (Cleveland-McGill, Okabe-Ito & Compose Canvas)` (`09_data_viz_and_financial_ledgers`)
- **Creator**: `@ui.iliasmiah000`
- **Shortcode**: `Dff4xY7hbYx` | **Source**: https://www.instagram.com/p/Dff4xY7hbYx/
- **Reference Image**: `099_ui.iliasmiah000_Dff4xY7hbYx.jpg`

![9 notifications. 4 need you](099_ui.iliasmiah000_Dff4xY7hbYx.jpg)

## Original Caption / Context
> 9 notifications. 4 need you.
> 
> MiseFlow separates what needs a person from what the AI already handled. One tap on Needs action and the list filters to the walk-in alert, today's decisions, a missing checklist reading and an expiring payroll sign-in.
> 
> Fewer pings. Clearer priorities.
> 
> Operators: how many alerts do you ignore every day?
> 
> Design the product. Build the site that sells it. Ship both. 
> Building a SaaS product? Let's talk. 
> Now booking new projects. 
> Email: hello@beconfidency.agency 
> Book a call: link in bio 
> Get the kit: iliasconfidency.gumroad.com
> 
> #saasdesign #uxdesign #aiux #restauranttech #b2bsaas

## Linked Evidence & Engineering Rules
- {'corpus_index': '150', 'shortcode': 'Dff4xY7hbYx', 'creator': '@ui.iliasmiah000', 'pattern': "Exception-First Triage ('9 notifications. 4 need you.') — filters noise to actionable Stock & Attention items"}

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
