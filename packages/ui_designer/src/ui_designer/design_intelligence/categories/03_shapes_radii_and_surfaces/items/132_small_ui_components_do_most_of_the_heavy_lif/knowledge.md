# Small UI components do most of the heavy lifting in a produc

- **Category**: `Concentric Radii, G2 Squircles, 15 Card Archetypes & Surface Polarity` (`03_shapes_radii_and_surfaces`)
- **Creator**: `@deluxewebsite`
- **Shortcode**: `DhF9maINQsY` | **Source**: https://www.instagram.com/p/DhF9maINQsY/
- **Reference Image**: `132_deluxewebsite_DhF9maINQsY.jpg`

![Small UI components do most of the heavy lifting in a produc](132_deluxewebsite_DhF9maINQsY.jpg)

## Original Caption / Context
> Small UI components do most of the heavy lifting in a product 15 card patterns to keep in your Figma library when you need hierarchy, contrast, or a subtle focal point without rebuilding from scratch.
> 
> By @uiux.subash 
> 
> ​#uiux #uidesign #uxdesign #designsystem #figmadesign

## Linked Evidence & Engineering Rules
- {'item': '[017]', 'shortcode': 'DhF9maINQsY', 'creator': '@deluxewebsite', 'insight': '15 card patterns taxonomy by @uiux.subash for hierarchy, contrast, and focal points.'}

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
