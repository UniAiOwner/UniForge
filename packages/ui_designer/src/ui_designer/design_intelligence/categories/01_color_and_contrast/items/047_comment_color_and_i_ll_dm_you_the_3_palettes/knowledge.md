# Comment COLOR and I'll DM you the 3 palettes + the AI prompt

- **Category**: `Color Science, Perceptual Contrast & Living Spectrum Tokens` (`01_color_and_contrast`)
- **Creator**: `@quanovaai`
- **Shortcode**: `DhDE3tvpMEI` | **Source**: https://www.instagram.com/p/DhDE3tvpMEI/
- **Reference Image**: `047_quanovaai_DhDE3tvpMEI.jpg`

![Comment COLOR and I'll DM you the 3 palettes + the AI prompt](047_quanovaai_DhDE3tvpMEI.jpg)

## Original Caption / Context
> Comment COLOR and I'll DM you the 3 palettes + the AI prompt that designs an eyewear website in them.
> 
> Three more brands. 60% main, 30% second, 10% loud. The lens color does the selling.
> 
> Brands are made up. The models and photos are AI-generated, no real people. Voice is AI-generated.
> 
> #webdesign #eyewear #colorpalette #uidesign #website

## Linked Evidence & Engineering Rules
- {'item': '[202]', 'shortcode': 'DhDE3tvpMEI', 'creator': '@quanovaai', 'insight': '60% Desert Linen + 30% Espresso Bark + 10% Coral Flame.'}

### Category Rules Applied
- **CLR-01-603010**: Allocate 60% of the viewport to neutral/tinted canvas, 30% to secondary structural surfaces, and <=10% to high-chroma primary CTAs and semantic status signals. Never size a third accent equally.
- **CLR-02-TINTED-NEUTRALS**: Neutral surfaces and hairline borders must carry a 4%-9% warm or brand undertone rather than dead achromatic gray.
- **CLR-03-MUDDY-GRADIENT**: Linear sRGB interpolation between complementary colors cuts through the chromaticity interior into olive-brown mud. Restrict sRGB gradient endpoints to |delta_h| <= 60 deg or interpolate in OKLCH polar coordinates.
- **GATE-APCA-BODY**: Under 600-1500 lux showroom veiling glare, body and ledger text (>=14sp, w400+) must achieve APCA |Lc| >= 75 and UI labels |Lc| >= 60. Pure extremes (#000000, #FFFFFF) are banned.
- **GATE-WCAG-BORDER**: Interactive component boundaries, toggles, sliders, and focus rings must achieve >= 3.0:1 WCAG contrast with 1dp-1.5dp strokes; shadow-only neumorphism and translucent alpha status pills (alpha=0.14f) are banned.

### Bans / Anti-Patterns
- Ban pure #000000 backgrounds and pure #FFFFFF full-screen canvases (causes OLED smear, glare, and astigmatism halation).
- Ban sRGB linear gradients across complementary hues (|delta_h| > 60 deg) that create muddy olive-brown midpoints.
- Ban translucent alpha status pills (alpha = 0.14f) on warm surfaces that fail WCAG 4.5:1 text contrast.
- Ban shadow-only neumorphism without >= 3.0:1 interactive border contrast (e.g. #D2DEF6 on #FFFFFF = 1.35:1, APCA Lc 17.3).
