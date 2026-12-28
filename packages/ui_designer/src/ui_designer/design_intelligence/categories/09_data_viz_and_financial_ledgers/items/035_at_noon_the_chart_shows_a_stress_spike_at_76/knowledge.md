# At noon, the chart shows a stress spike at 76%. By evening

- **Category**: `Data Visualization & Financial Ledgers (Cleveland-McGill, Okabe-Ito & Compose Canvas)` (`09_data_viz_and_financial_ledgers`)
- **Creator**: `@arounda.agency`
- **Shortcode**: `DhS5nyqBYgu` | **Source**: https://www.instagram.com/p/DhS5nyqBYgu/
- **Reference Image**: `035_arounda.agency_DhS5nyqBYgu.jpg`

![At noon, the chart shows a stress spike at 76%. By evening](035_arounda.agency_DhS5nyqBYgu.jpg)

## Original Caption / Context
> At noon, the chart shows a stress spike at 76%. By evening, you can see whether you recovered.
> 
> Aurea is a health dashboard for a smart ring. It turns daily body data into clear signals: heart rate, energy, saturation, hydration, activity and sleep.
> 
> We covered UI/UX and product design. The home screen greets you with your heart rate and an energy card. A Stress / Recovery Balance chart follows the day from 6 AM, the Activity card counts steps and calories, and the Sleep card splits the night into deep, REM and light sleep. AI insights, a daily log and guided practices sit in the side menu. Dark glass cards over deep blue waves keep a lot of health data calm and easy to read.
> 
> Which would you check first in the morning: sleep, stress or steps? 
> 
> Got a health product in the works? Let's talk in DMs.
> 
> #healthtech #wearables #dashboarddesign #uxdesign #productdesign

## Linked Evidence & Engineering Rules
- {'corpus_index': '214', 'shortcode': 'DhS5nyqBYgu', 'creator': '@arounda.agency', 'pattern': 'Time-Series Trend & Recovery Curve — continuous area chart + concentric ring audit'}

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
