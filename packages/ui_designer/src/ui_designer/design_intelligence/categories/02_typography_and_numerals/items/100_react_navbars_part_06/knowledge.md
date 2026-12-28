# React Navbars Part 06

- **Category**: `Typography Scale, Font Pairing & Tabular Numeral Physics` (`02_typography_and_numerals`)
- **Creator**: `@frontendjoe`
- **Shortcode**: `DhBZzJPgPnp` | **Source**: https://www.instagram.com/p/DhBZzJPgPnp/
- **Reference Image**: `100_frontendjoe_DhBZzJPgPnp.jpg`

![React Navbars Part 06](100_frontendjoe_DhBZzJPgPnp.jpg)

## Original Caption / Context
> React Navbars Part 06 🔥⁣
> ⁣
> Comment “Navbar6” for the code 🔗⁣
> ⁣
> Font is Euclid Circular B / Poppins 🆎⁣
> ⁣
> Background from Vecteezy 🌋⁣
> ⁣
> Icons are Material 💜⁣
> ⁣
> Was it useful?⁣
> ⁣
> Let me know in the comments 👇🏽

## Linked Evidence & Engineering Rules
- {'item': '[049]', 'shortcode': 'DhBZzJPgPnp', 'creator': '@frontendjoe', 'insight': 'Geometric sans pairing (Euclid Circular B / Poppins) for clean navigation labels.'}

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
