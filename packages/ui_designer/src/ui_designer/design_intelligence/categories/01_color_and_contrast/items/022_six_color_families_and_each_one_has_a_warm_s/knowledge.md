# Six color families, and each one has a warm side and a cool

- **Category**: `Color Science, Perceptual Contrast & Living Spectrum Tokens` (`01_color_and_contrast`)
- **Creator**: `@colorhexcom`
- **Shortcode**: `DgpphOVziHk` | **Source**: https://www.instagram.com/p/DgpphOVziHk/
- **Reference Image**: `022_colorhexcom_DgpphOVziHk.jpg`

![Six color families, and each one has a warm side and a cool](022_colorhexcom_DgpphOVziHk.jpg)

## Original Caption / Context
> Six color families, and each one has a warm side and a cool side.
> 
> The warmest spot on the wheel is red-orange (#EE4E26). The coolest is blue-green (#0F9A93). Inside any family, the shade that leans toward red-orange reads warmer. Golden yellow #F8B22B is warm, lemon #BCC83B is cool.
> 
> Complements work the same way. Draw a line straight across the wheel and a warm shade lands on a cool one: #F8B22B meets #4A489E, #E8442C meets #1B9C82.
> 
> Which family do you always reach for, the warm side or the cool side?
> 
> #colortheory #colorwheel #colorpalette #designeducation #colorhex

## Linked Evidence & Engineering Rules
- {'item': '[006]', 'shortcode': 'DgAcxI0v7gL', 'creator': '@colorhexcom', 'insight': '5 color rules: Complementary, Analogous, Triadic, Split complementary, and 60/30/10.'}
- {'item': '[027]', 'shortcode': 'Dg7rGaGhKUg', 'creator': '@colorhexcom', 'insight': 'Mute bright tube colors with gray or opposite hue (#DA9F98, #8899B0, #8BA284, #AA9872).'}
- {'item': '[036]', 'shortcode': 'DhS2KvnhCdz', 'creator': '@colorhexcom', 'insight': 'Tint, Tone, and Shade derivation matrix from #1F5AD6.'}
- {'item': '[127]', 'shortcode': 'DgpphOVziHk', 'creator': '@colorhexcom', 'insight': 'Warmest wheel pole #EE4E26 vs coolest pole #0F9A93 and cross-wheel warm-cool complements.'}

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
