# I often see designers spend a lot of time choosing colors an

- **Category**: `Concentric Radii, G2 Squircles, 15 Card Archetypes & Surface Polarity` (`03_shapes_radii_and_surfaces`)
- **Creator**: `@uiux.subash`
- **Shortcode**: `DhC_rNftIgE` | **Source**: https://www.instagram.com/p/DhC_rNftIgE/
- **Reference Image**: `004_uiux.subash_DhC_rNftIgE.jpg`

![I often see designers spend a lot of time choosing colors an](004_uiux.subash_DhC_rNftIgE.jpg)

## Original Caption / Context
> I often see designers spend a lot of time choosing colors and typography, but overlook one small detail that can completely change how a UI feels: 𝐭𝐡𝐞 𝐰𝐚𝐲 𝐜𝐨𝐧𝐭𝐞𝐧𝐭 𝐢𝐬 𝐩𝐫𝐞𝐬𝐞𝐧𝐭𝐞𝐝 𝐢𝐧𝐬𝐢𝐝𝐞 𝐜𝐚𝐫𝐝𝐬.
> 
> A card isn't just a container. Its shape, depth, spacing, borders, and visual treatment all influence how visitors read and navigate an interface.
> 
> When I'm working on product interfaces, I don't look at card styles as decoration. I look at what the content needs to communicate.
> 
> Does it need more visual weight? Clearer grouping? A stronger hierarchy? Or should it stay simple?
> 
> That's why I've collected 15 card styles worth experimenting with.
> 
> Not every style belongs in every interface. Knowing which one to use, and when, is part of developing a good design eye.
> 
> Save this for your next UI exploration.
> 
> #UIDesign #ProductDesign #UXDesign #InterfaceDesign #UIDesignInspiration

## Linked Evidence & Engineering Rules
- {'item': '[017]', 'shortcode': 'DhF9maINQsY', 'creator': '@deluxewebsite', 'insight': '15 card patterns taxonomy by @uiux.subash for hierarchy, contrast, and focal points.'}
- {'item': '[145]', 'shortcode': 'DhC_rNftIgE', 'creator': '@uiux.subash', 'insight': 'Card shape, depth, spacing, and borders govern scanning speed.'}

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
