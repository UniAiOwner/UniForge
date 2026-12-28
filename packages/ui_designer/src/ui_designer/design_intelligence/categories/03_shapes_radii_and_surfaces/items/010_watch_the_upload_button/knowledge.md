# Watch the Upload button

- **Category**: `Concentric Radii, G2 Squircles, 15 Card Archetypes & Surface Polarity` (`03_shapes_radii_and_surfaces`)
- **Creator**: `@uxmurad`
- **Shortcode**: `DhcBOoQBLnm` | **Source**: https://www.instagram.com/p/DhcBOoQBLnm/
- **Reference Image**: `010_uxmurad_DhcBOoQBLnm.jpg`

![Watch the Upload button](010_uxmurad_DhcBOoQBLnm.jpg)

## Original Caption / Context
> Watch the Upload button 👀
> 
> It doesn't change colour. It slides across and fills the whole tray, like a real switch.
> 
> One matte ivory material, soft shadows, zero accent colour.
> 
> Keep it plain or add one colour? Tell me which one 👇
> 
> #uidesign #motiondesign #softui #skeuomorphism #neumorphism #uianimation #microinteractions #productdesign #uiux #minimaldesign

## Linked Evidence & Engineering Rules
- {'item': '[139]', 'shortcode': 'DhcBOoQBLnm', 'creator': '@uxmurad', 'insight': 'Matte ivory surface with soft shadows and zero accent clutter.'}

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
