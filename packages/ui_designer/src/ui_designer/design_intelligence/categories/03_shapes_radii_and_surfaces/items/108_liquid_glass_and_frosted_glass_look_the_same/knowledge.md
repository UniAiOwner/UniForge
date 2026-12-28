# Liquid Glass and frosted glass look the same but in design

- **Category**: `Concentric Radii, G2 Squircles, 15 Card Archetypes & Surface Polarity` (`03_shapes_radii_and_surfaces`)
- **Creator**: `@uxdeepdesign`
- **Shortcode**: `Dg4InTFzcoQ` | **Source**: https://www.instagram.com/p/Dg4InTFzcoQ/
- **Reference Image**: `108_uxdeepdesign_Dg4InTFzcoQ.jpg`

![Liquid Glass and frosted glass look the same but in design](108_uxdeepdesign_Dg4InTFzcoQ.jpg)

## Original Caption / Context
> Liquid Glass and frosted glass look the same… but in design they're completely different. 👀
> 
> Frosted glass = just blur. Soft background, white layer on top. In CSS it's ONE line: backdrop-filter: blur(20px)
> 
> Liquid Glass does 3 things frosted can't:
> 1️⃣ LENSING — it doesn't blur light, it BENDS it. Watch the edges.
> 2️⃣ ADAPTIVE — old materials were fixed light or dark. Liquid Glass keeps changing with what's behind it.
> 3️⃣ MOTION — tilt your phone and the highlights move. And it doesn't fade out, it "materialises" by reducing its lensing.
> 
> The rule most designers miss 🚩 In Apple's guidelines, Liquid Glass is for controls and navigation ONLY, never content.
> Regular glass → for text. Clear glass → only over photos and video.
> 
> The twist: people complained about readability, so iOS 26.1 added a "Tinted" option. More opacity, more contrast.
> 
> Lesson: the goal isn't to LOOK like glass. It's to be READ. Text contrast ≥ 4.5:1.
> 
> Clear or Tinted — which one are you using? 👇
> Follow @uxdeepdesign for more design teardowns
> 
> #liquidglass #ios26 #glassmorphism #uidesign #design

## Linked Evidence & Engineering Rules
- {'item': '[041]', 'shortcode': 'Dg4InTFzcoQ', 'creator': '@uxdeepdesign', 'insight': 'Liquid Glass (lensing, adaptive, motion) vs flat frosted CSS blur.'}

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
