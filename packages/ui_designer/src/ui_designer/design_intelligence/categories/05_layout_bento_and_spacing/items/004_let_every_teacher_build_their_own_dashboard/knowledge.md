# Let every teacher build their own dashboard. In Quizvio, you

- **Category**: `Layout, Bento Grid Algebra & Spatial Spacing` (`05_layout_bento_and_spacing`)
- **Creator**: `@asib469632`
- **Shortcode**: `DhSthj3zn-3` | **Source**: https://www.instagram.com/p/DhSthj3zn-3/
- **Reference Image**: `004_asib469632_DhSthj3zn-3.jpg`

![Let every teacher build their own dashboard. In Quizvio, you](004_asib469632_DhSthj3zn-3.jpg)

## Original Caption / Context
> Let every teacher build their own dashboard. In Quizvio, you drag a widget, the others spring out of the way, and everything snaps to the grid.
> 
> Then AI writes the exam, and the teacher approves it.
> 
> Like it? Comment WANT and I'll DM you the code for free ✨
> Follow me and DM me CODE to get them all.
> 
> #uidesign #uxdesign #webdesign #frontend #coding

## Linked Evidence & Engineering Rules
- {'caption_id': '245', 'creator': '@asib469632', 'source': 'Quizvio Drag-and-Snap Bento Grid', 'insight': 'Demonstrates deterministic Bento cell snapping on a strict 4dp/8dp grid with consistent gutters.'}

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
