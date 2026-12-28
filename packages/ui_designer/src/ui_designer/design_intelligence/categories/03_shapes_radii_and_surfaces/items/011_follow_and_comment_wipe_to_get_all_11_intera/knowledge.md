# Follow and comment WIPE to get all 11 interactive Liquid Gla

- **Category**: `Concentric Radii, G2 Squircles, 15 Card Archetypes & Surface Polarity` (`03_shapes_radii_and_surfaces`)
- **Creator**: `@ali.builds.things`
- **Shortcode**: `DhM5wJeTBda` | **Source**: https://www.instagram.com/p/DhM5wJeTBda/
- **Reference Image**: `011_ali.builds.things_DhM5wJeTBda.jpg`

![Follow and comment WIPE to get all 11 interactive Liquid Gla](011_ali.builds.things_DhM5wJeTBda.jpg)

## Original Caption / Context
> Follow and comment WIPE to get all 11 interactive Liquid Glass widgets + the live CSS Blur comparison (make sure you follow first so the link sends automatically).
> 
> Still using CSS blur for glass UI?
> 
> Watch the line wipe across 11 everyday app screens — Ride Booking, FX Converter, Sports Scoreboard, Send Cash, Flight Seats, Split Bill, Stay Booking, Stock Trade, Plan Switcher, Size Picker, and Two-Factor Auth.
> 
> Left: real refractive Liquid Glass.
> Right: flat CSS blur.
> 
> Send this to a dev still shipping milky blur.
> 
> #webdesign #uidesign #frontend #webgl #liquidglass

## Linked Evidence & Engineering Rules
- {'item': '[238]', 'shortcode': 'DhM5wJeTBda', 'creator': '@ali.builds.things', 'insight': '11 screen comparisons of refractive Liquid Glass vs flat CSS blur.'}

### Category Rules Applied
- **GATE-RADIUS-MATH**: Nested rounded containers MUST satisfy |R_outer - (R_inner + P)| <= 0.5dp (e.g., 24dp outer = 16dp inner + 8dp padding) to keep the 45-degree diagonal gap strictly equal to P and prevent 1.414*P optical corner swelling.
- **SHP-01-G2-SQUIRCLES**: Prefer G2 continuous-curvature squircle corners (smooth second-derivative curvature ramp, OriginOS 7 / Apple HIG style) over abrupt circular arcs on primary cards, hero tiles, and tactile buttons.
- **SHP-02-15-CARD-ARCHETYPES**: Select card archetypes strictly by communication role, not decoration: Containment (Simple, Outline, Split, Dashed), Depth (Stacked, Floating, Offset, Inset), Semantic (Accent, Ticket, Glow), and Decorative (Fold, Glass, Gradient, Cut Corner).
- **SHP-03-POS-ALLOWLIST**: On narrow <360dp mobile POS viewports, ban decorative/high-overhead cards (Fold, Offset, Ticket, Glow) and restrict strictly to Simple, Outline (1dp hairline), Accent, Split, and Dashed (empty state only).
- **SHP-04-SURFACE-POLARITY**: In Light mode, separate surfaces via 1dp warm-tinted hairlines or soft low-alpha elevation shadows. In Dark mode (#0E1116-#232A36), drop shadows are invisible — use stepped OKLCH luminance (+0.03 to +0.05) paired with 1dp specular hairline borders rgba(255,255,255,0.10).

### Bans / Anti-Patterns
- Ban equal corner radii on nested containers (e.g. 24dp outer + 24dp inner with 8dp padding causes optical corner pinching).
- Ban Fold, Offset, Ticket, and Glow card archetypes on <360dp mobile POS screens.
- Ban dark-mode drop shadows without stepped luminance + 1dp specular hairline borders.
- Ban glass-on-glass stacking and live CSS/RenderEffect blur on API <= 30 or core POS billing/ledger rows.
