# Two colors that match. Then a third one shows up at the same

- **Category**: `Color Science, Perceptual Contrast & Living Spectrum Tokens` (`01_color_and_contrast`)
- **Creator**: `@designmotionhq`
- **Shortcode**: `Df9fWE8hcgI` | **Source**: https://www.instagram.com/p/Df9fWE8hcgI/
- **Reference Image**: `084_designmotionhq_Df9fWE8hcgI.jpg`

![Two colors that match. Then a third one shows up at the same](084_designmotionhq_Df9fWE8hcgI.jpg)

## Original Caption / Context
> Two colors that match. Then a third one shows up at the same size, and the whole screen looks cheap.
> 
> The fix is a ratio, a count and a blur test. Save it for your next screen.
> 
> UX Engine, link in bio.
> 
> #uidesign #uxdesign #colortheory #frontend #saas claudecode

## Linked Evidence & Engineering Rules
- {'item': '[165]', 'shortcode': 'Df9fWE8hcgI', 'creator': '@designmotionhq', 'insight': 'Tint your grays (4%-9% undertone) and never size a third accent equally.'}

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
