# Finexy - Finance SaaS Dashboard Design

- **Category**: `Layout, Bento Grid Algebra & Spatial Spacing` (`05_layout_bento_and_spacing`)
- **Creator**: `@uiuxcenter`
- **Shortcode**: `Dhc4O-liCh_` | **Source**: https://www.instagram.com/p/Dhc4O-liCh_/
- **Reference Image**: `009_uiuxcenter_Dhc4O-liCh_.jpg`

![Finexy - Finance SaaS Dashboard Design](009_uiuxcenter_Dhc4O-liCh_.jpg)

## Original Caption / Context
> Finexy - Finance SaaS Dashboard Design | 
> UI Design By : Sujon Hossen 
> Instagram : @sujon.co 
> —> Follow @uiuxcenter for daily inspiration
> —> Tag us to get featured
> —> Share your thoughts in comments
> #uidesigner #webdesigner #websitedesign #website #uiuxcenter

## Linked Evidence & Engineering Rules
- {'caption_id': '242', 'creator': '@ignat.designer', 'source': 'Dichro Ops Hub (1,284 signals in, 3 out)', 'insight': "Strict module prioritization keeps the viewport within Miller's 4-9 module cap instead of dumping raw tables."}
- {'caption_id': '245', 'creator': '@asib469632', 'source': 'Quizvio Drag-and-Snap Bento Grid', 'insight': 'Demonstrates deterministic Bento cell snapping on a strict 4dp/8dp grid with consistent gutters.'}
- {'caption_id': '236', 'creator': '@davidm_ai', 'source': 'Responsive Bento Grid for Agentic UI', 'insight': '2x1 and 2x2 hero cells anchor primary workflows while 1x1 cells hold compact metrics.'}

### Category Rules Applied
- **LAY-01**: All padding, margins, gutters, and component heights MUST snap to 4dp micro-increments and 8dp macro-rhythms. Nested rounded containers MUST obey concentric corner radius math: |R_outer - (R_inner + P)| <= 0.5dp.
- **LAY-02**: Multi-column Bento cards spanning k columns MUST compute exact width S_k = k*u + (k-1)*g (including internal gutters), with width tolerance <= 1.0dp. On compact mobile POS (<360dp), card variants are restricted to Simple, Outline, Accent, Split, and Dashed.
- **LAY-03**: Any single dashboard or Bento viewport MUST contain strictly 4 to 9 distinct informational modules (Miller's 7 +/- 2 working memory ceiling) to prevent cognitive overload.
- **LAY-04**: High-frequency POS actions (Scan IMEI, Cart, Review Bill, Confirm & Print) MUST occupy 2x1 or 2x2 hero Bento spans in the lower 50% natural thumb zone to minimize D/W in Fitts's Law (T = a + b*log2(1 + D/W)).
- **LAY-05**: Spacing between unrelated card groups or sections MUST be >= 2x the internal padding/gap between related items within a group (e.g., 8dp intra-group item gap vs >= 16dp-24dp inter-group section gap).

### Bans / Anti-Patterns
- Viewports exceeding 9 primary Bento modules (violates Miller's Law working memory cap).
- Multi-column cards omitting (k-1)*g internal gutter math, causing misaligned grid edges.
- Unbounded horizontal Rows where long customer/product names push currency totals or badges off-screen (missing Modifier.weight(1f, fill=false)).
- Nested rounded cards that ignore R_outer = R_inner + P, causing 45-degree optical corner swelling.
