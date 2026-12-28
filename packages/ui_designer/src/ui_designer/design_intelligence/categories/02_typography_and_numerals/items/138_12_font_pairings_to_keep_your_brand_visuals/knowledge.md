# 12 font pairings to keep your brand visuals sharp, balanced

- **Category**: `Typography Scale, Font Pairing & Tabular Numeral Physics` (`02_typography_and_numerals`)
- **Creator**: `@brandingbybhawika`
- **Shortcode**: `Dg31KsOxw4p` | **Source**: https://www.instagram.com/p/Dg31KsOxw4p/
- **Reference Image**: `138_brandingbybhawika_Dg31KsOxw4p.jpg`

![12 font pairings to keep your brand visuals sharp, balanced](138_brandingbybhawika_Dg31KsOxw4p.jpg)

## Original Caption / Context
> 12 font pairings to keep your brand visuals sharp, balanced, and easy to read. Save this post for your next design project.
> 
> #fontpairing #typography #fontdesign #brandidentity #brandingtips graphicdesign visualidentity designinspiration typetips logodesign webdesign branddesign minimaldesign creativeprocess designersofinstagram

## Linked Evidence & Engineering Rules
- {'item': '[011]', 'shortcode': 'Dg31KsOxw4p', 'creator': '@brandingbybhawika', 'insight': '12 structured font pairings for sharp hierarchy and readability.'}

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
