# Repara onde fica a cor que pede o clique

- **Category**: `Color Science, Perceptual Contrast & Living Spectrum Tokens` (`01_color_and_contrast`)
- **Creator**: `@falandocomdaniel`
- **Shortcode**: `Dgiu5ACpHEQ` | **Source**: https://www.instagram.com/p/Dgiu5ACpHEQ/
- **Reference Image**: `080_falandocomdaniel_Dgiu5ACpHEQ.jpg`

![Repara onde fica a cor que pede o clique](080_falandocomdaniel_Dgiu5ACpHEQ.jpg)

## Original Caption / Context
> Repara onde fica a cor que pede o clique. 👀
> 
> Fundo neutro e cor de apoio organizam a tela. A cor de destaque aparece pouco: só no botão principal, no selo e no que pede ação. Regra 60-30-10 na prática.
> 
> 1. 🐋 cardume (observação de baleias, tema dark): Azul Casco #0E1A2B + Branco Vela #E9F1F5 + Amarelo Boia #FFC83D
> 2. 📐 croqui (escritório de arquitetura): Areia Croqui #EFE8DE + Verde Prancheta #2F5D50 + Laranja Carimbo #C2500F
> 3. 💊 bula (farmácia): Branco Receita #F4F7F6 + Verde Farmácia #0F5C4D + Violeta Lembrete #7C4DFF
> 
> Detalhe de UX que pouca gente nota: o texto do botão precisa de contraste com o destaque. Sobre o amarelo boia, use texto Azul Casco (11,31:1; branco fica em 1,55 e reprova), e nunca coloque o amarelo sobre o branco vela (1,35:1). Sobre o laranja carimbo, o branco passa (4,72:1), mas não encoste o laranja no verde prancheta (1,59:1). Sobre o violeta lembrete, o branco passa (4,81:1); violeta sobre verde farmácia fica em 1,64:1, não use.
> 
> 60% principal · 30% secundária · 10% impacto.
> Salva pra usar no próximo projeto e segue @falandocomdaniel pra mais.
> Qual você gostou mais? Comenta 1, 2 ou 3.
> 
> #design #uidesign #uxdesign #designgrafico #paletadecores #teoriadascores #appdesign #branding #dicasdedesign #reels

## Linked Evidence & Engineering Rules
- {'item': '[069]', 'shortcode': 'Dgiu5ACpHEQ', 'creator': '@falandocomdaniel', 'insight': '60-30-10 in practice: neutral base + support + 10% action accent.'}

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
