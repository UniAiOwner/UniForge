# Your size picker hides which sizes are left

- **Category**: `Typography Scale, Font Pairing & Tabular Numeral Physics` (`02_typography_and_numerals`)
- **Creator**: `@appbrainy`
- **Shortcode**: `DhKiO8Elcwd` | **Source**: https://www.instagram.com/p/DhKiO8Elcwd/
- **Reference Image**: `082_appbrainy_DhKiO8Elcwd.jpg`

![Your size picker hides which sizes are left](082_appbrainy_DhKiO8Elcwd.jpg)

## Original Caption / Context
> Your size picker hides which sizes are left.
> 
> Fashion app product page redesign, before and after. This is a junior's size picker and the same page fixed. When you shop for a coat, the first thing you need to know is whether your size is still there. The first draft knows: XS and XXL are sold out, M has 2 left, XL has 1. But it says so in a 9 px grey line under six size boxes that all look the same.
> 
> Four changes made the difference. Put the stock on each size: sold out sizes greyed with "Sold out", low ones with "Only 2 left" in orange, the picked size in a dark ring. Make the name and the price one clean line, with the fabric and care under it. Show the color by name and ring the picked swatch. And end the page with one bar: a heart and Add to Bag.
> 
> Comment COAT and I'll send you the Figma file, both screens with every part as a component.
> 
> Save it for your next redesign.
> 
> Want this for your own app? Brainy is the design studio behind this page, and our team redesigns apps like this one. Send us a DM and tell us about yours.
> 
> #ecommerce #appdesign #uidesign #uxdesign #redesign

## Linked Evidence & Engineering Rules
- {'item': '[067]', 'shortcode': 'DhKiO8Elcwd', 'creator': '@appbrainy', 'insight': '9px grey text under size chips hides critical stock; move legible status onto the chip.'}

### Category Rules Applied
- **DQR-HIERARCHY-SCALE**: Display and headline text must be >= 1.5x the body font size so eye-scan order is obvious within 500ms (Squint Test).
- **GATE-TYPO-FLOOR**: Body text must be >= 12sp (15sp-16sp recommended for POS/ledger) and micro/badge text >= 11sp (banning 9px micro labels). All KPI, currency, countdown, and odometer digits must declare fontFeatureSettings = 'tnum, lnum'.
- **TYP-01-ODOMETER-CLIP**: Animated KPI counters, currency totals, and billing/pricing switches must roll individual digit columns vertically inside Modifier.clipToBounds() with 'tnum, lnum' so horizontal width never jitters during transitions.
- **TYP-02-UNIT-DECOUPLING**: Decouple currency glyphs (e.g. INR) and units (pcs, GB, %) from the primary numeric value in scale/weight/opacity so the figure scans first. In horizontal rows, flexible labels must use Modifier.weight(1f, fill = false) with maxLines = 1 and TextOverflow.Ellipsis so right-aligned tnum figures never clip.
- **TYP-03-INCLUDE-FONT-PADDING**: Set PlatformTextStyle(includeFontPadding = false) across all Compose TextStyle tokens so vertical centering inside pills, badges, KPI cards, and buttons aligns optically to cap-height and baseline.

### Bans / Anti-Patterns
- Ban sub-11sp micro labels (e.g. 9px grey stock/price hints as seen in [067] before-state).
- Ban proportional numerals (pnum) in currency columns, KPI cards, timers, or odometer counters (causes horizontal jitter).
- Ban unconstrained odometer digit animations without clipToBounds() (causes vertical overflow bleed).
- Ban includeFontPadding = true in Compose TextStyle (breaks optical vertical centering in badges and buttons).
