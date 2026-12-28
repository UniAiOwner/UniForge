# Your size picker hides which sizes are left

- **Category**: `Visual Territories, Hybrid DNA, Breakpoints & Deterministic Style Gates` (`12_ui_design_territories_and_systems`)
- **Creator**: `@appbrainy`
- **Shortcode**: `DhKiO8Elcwd` | **Source**: https://www.instagram.com/p/DhKiO8Elcwd/
- **Reference Image**: `082_appbrainy_DhKiO8Elcwd.jpg`

![Your size picker hides which sizes are left](082_appbrainy_DhKiO8Elcwd.jpg)

## Original Caption / Context
> Your size picker hides which sizes are left.
> 
> Fashion app product page redesign, before and after. This is a junior's size picker and the same page fixed. When you shop for a coat, the first thing you need to know is whether your size is still there. The first draft knows: XS and XXL are sold out, M has 2 left, XL has 1. But it says so in a 9 px grey line under six size boxes that all look the same.
> 
> Four changes made the difference. Put the stock on each size: sold out sizes greyed with "Sold out", low ones with "Only 2 left" in orange, the picked size in a dark ring. Make the name and the price one clean line, with the fabric and care under it. Show the color by name and ring the picked swatch. And end the page with one bar: a heart and Add to Bag.
> 
> Comment COAT and I'll send you the Figma file, both screens with every part as a component.
> 
> Save it for your next redesign.
> 
> Want this for your own app? Brainy is the design studio behind this page, and our team redesigns apps like this one. Send us a DM and tell us about yours.
> 
> #ecommerce #appdesign #uidesign #uxdesign #redesign

## Linked Evidence & Engineering Rules
- {'id': '067', 'creator': '@appbrainy', 'shortcode': 'DhKiO8Elcwd', 'type': 'image', 'contribution': 'Proof of 9px grey micro-text failure motivating GATE-TYPO-FLOOR (>=11sp micro, >=12sp body).'}

### Category Rules Applied
- **SYS-01**: Every product surface selects from 4 governed territories: T1 Warm Editorial (warm porcelain #F5F0E9 canvas, #FFFCF8 surface, #B96545/#D9531E terracotta accent, #26312F evergreen-charcoal ink — primary UniRetail north star, weighted hypothesis 4.40/5), T2 Natural Enterprise (mineral white/warm grey, crisp 1dp borders, high density — weighted 4.25/5, borrowed for ledger/inventory tables), T3 Soft Modern (porcelain/mist blue, lightweight consumer/onboarding — weighted 3.75/5), and T4 Precision Contrast (high-signal approval/POS contrast — weighted 4.05/5).
- **SYS-02**: UniUI 2.0 synthesizes 4 structural lineages: 35% Intent-Driven Adaptive UI (contextual quick actions, UniCortexIntentDock, exception-first triage), 30% TE/Braun Tactile Hardware Precision (clear numeric readouts, physical-feeling switches, 1dp hairlines, zero decorative clutter), 20% Deep Space / Obsidian Dark Mode Physics (#0E1116-#232A36 stepped luminance avoiding pure #000000 halation), and 15% NeoPOP Crisp Elevation & Contrast (sharp active borders, unmistakable CTA affordance).
- **SYS-03**: Enforce 3 deterministic layout tiers: Compact (360-599dp: 4-col grid, 1 pane, bottom nav bar + floating UniCortex capsule, single-column KPI pair), Medium (600-1199dp: 8-col grid, 2 panes 45/55 split, navigation rail, 16dp foldable hinge gap), and Expanded/Desktop (1200dp+: 12-col grid, persistent left rail + center Bento workspace + right UniCortex assistant panel).
- **SYS-04**: All generated UI tokens and Compose/React layouts MUST pass 6 machine-checkable gates: GATE-APCA-BODY (|Lc| >= 75 body, >= 60 UI label, ban #000000/#FFFFFF), GATE-WCAG-BORDER (>= 3.0:1 non-text contrast on 1.0-1.5dp strokes), GATE-RADIUS-MATH (|R_outer - (R_inner + P)| <= 0.5dp), GATE-BENTO-SPAN (S_k = k*u + (k-1)*g, 4dp gutter mod, 4-9 modules/viewport), GATE-TYPO-FLOOR ('tnum, lnum' on KPIs/currency, >=12sp body, >=11sp micro), and GATE-GLASS-BUDGET (<=2 API 33+, <=1 API 31-32, 0 <=API 30).
- **SYS-05**: In dark mode, pure #000000 + #FFFFFF triggers astigmatism halation and OLED smear. Use stepped obsidian surfaces (S0 #0E1116, S1 #14181F, S2 #1B212B, S3 #232A36, +0.03-0.05 OKLCH L per Z-tier) with primary ink #E6EDF3 and 1px rgba(255,255,255,0.10) hairline borders.

### Bans / Anti-Patterns
- Ban pure #000000 background paired with pure #FFFFFF text (astigmatism halation).
- Ban shadow-only neumorphism without >=3.0:1 1dp-1.5dp borders (GATE-WCAG-BORDER).
- Ban equal corner radii on nested padded containers (45-degree corner swelling).
- Ban >9 Bento modules per viewport or non-4dp-aligned grid gutters.
