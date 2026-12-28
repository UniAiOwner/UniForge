# Button UI design: 5 rules for the perfect button

- **Category**: `Visual Territories, Hybrid DNA, Breakpoints & Deterministic Style Gates` (`12_ui_design_territories_and_systems`)
- **Creator**: `@ale.uiux`
- **Shortcode**: `DgMoCGnp12H` | **Source**: https://www.instagram.com/p/DgMoCGnp12H/
- **Reference Image**: `060_ale.uiux_DgMoCGnp12H.jpg`

![Button UI design: 5 rules for the perfect button](060_ale.uiux_DgMoCGnp12H.jpg)

## Original Caption / Context
> Button UI design: 5 rules for the perfect button 👇
> 
> 1 Height: at least 48 px tall, so it's easy to tap.
> 2 Padding: side padding double the top (16 / 32).
> 3 Label: say what it does. "Book trip", not "OK".
> 4 Contrast: at least 4.5:1 between the label and the fill (WCAG AA).
> 5 States: default, pressed, loading and done.
> 
> Use these as a quick checklist for your design system: tap targets for mobile accessibility, clear CTA copy for conversion, and button states so users always know what's happening.
> 
> 📌 Save this for your next button. Which rule do you break most?
> 
> #ButtonDesign #UIDesign #UXDesign #DesignSystem #Accessibility 
> 
> Music: "Night Voyage (Chill Mix)" by Screw-Jay (jamendo.com/track/1306035), licensed CC BY 3.0 (creativecommons.org/licenses/by/3.0)

## Linked Evidence & Engineering Rules
- {'id': 'UNIUI2-LAB', 'creator': '@unitech.mobile / UniDesign', 'shortcode': 'VISUAL_LAB_v1_1', 'type': 'spec', 'contribution': 'Defines T1 Warm Editorial, T2 Natural Enterprise, T3 Soft Modern, T4 Precision Contrast and T1 x T2 prototype direction.'}
- {'id': '092', 'creator': '@uiuxmanuel', 'shortcode': 'DhJS3rnhj8L', 'type': 'image', 'contribution': 'Concentric corner radius nesting geometry (GATE-RADIUS-MATH).'}
- {'id': '236', 'creator': '@davidm_ai', 'shortcode': 'Dg2fuYFg6xd', 'type': 'video', 'contribution': 'Responsive Bento grid spanning across desktop, tablet, and mobile breakpoints.'}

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
