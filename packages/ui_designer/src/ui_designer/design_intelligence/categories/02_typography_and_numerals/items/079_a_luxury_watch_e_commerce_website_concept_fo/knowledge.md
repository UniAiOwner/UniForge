# A luxury watch e-commerce website concept for a timepiece re

- **Category**: `Typography Scale, Font Pairing & Tabular Numeral Physics` (`02_typography_and_numerals`)
- **Creator**: `@webdesignssphere`
- **Shortcode**: `DhYpDSaj8Ib` | **Source**: https://www.instagram.com/p/DhYpDSaj8Ib/
- **Reference Image**: `079_webdesignssphere_DhYpDSaj8Ib.jpg`

![A luxury watch e-commerce website concept for a timepiece re](079_webdesignssphere_DhYpDSaj8Ib.jpg)

## Original Caption / Context
> A luxury watch e-commerce website concept for a timepiece retailer in Houston, USA. ⌚️🧡
> 
> Luxury shoppers buy with their eyes first, so this concept uses huge, confident type and macro photography. A headline that spans the whole page (“Elegance Meets Precision”) sets the tone, and a close-up of a watch face in warm orange fills the hero. White space keeps the page feeling expensive.
> 
> What makes it work:
> → An oversized headline with a light grey word in the middle, which adds depth and rhythm to the first screen
> → A large close-up hero image with a small “Get Discount Up to 50%” card that adds an offer without crowding the photo
> → A craftsmanship section with a lifestyle photo of the watch on the wrist
> → A “Signature Collection” carousel with clean product cards, prices and short descriptions
> → A “Why Choose Us” block (exclusive materials, lifetime warranty, 101k+ customers) plus a testimonial and a closing call to action
> 
> A layout like this suits US luxury watch and jewellery retailers, premium fashion and accessory brands, high-end e-commerce stores and any brand that sells craftsmanship. We design websites for American luxury and lifestyle brands.
> 
> Planning a high-end online store or a redesign? Send us a DM and we’ll talk through a concept.

## Linked Evidence & Engineering Rules
- {'item': '[070]', 'shortcode': 'DhYpDSaj8Ib', 'creator': '@webdesignssphere', 'insight': 'Oversized editorial display typography with tonal word contrast.'}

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
