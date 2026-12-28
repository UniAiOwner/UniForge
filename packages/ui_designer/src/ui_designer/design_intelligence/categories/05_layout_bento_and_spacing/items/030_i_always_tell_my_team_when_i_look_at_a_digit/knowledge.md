# I always tell my team: When I look at a digital product, I d

- **Category**: `Layout, Bento Grid Algebra & Spatial Spacing` (`05_layout_bento_and_spacing`)
- **Creator**: `@uiux.subash`
- **Shortcode**: `DhNWZBiuAxq` | **Source**: https://www.instagram.com/p/DhNWZBiuAxq/
- **Reference Image**: `030_uiux.subash_DhNWZBiuAxq.jpg`

![I always tell my team: When I look at a digital product, I d](030_uiux.subash_DhNWZBiuAxq.jpg)

## Original Caption / Context
> I always tell my team: When I look at a digital product, I don't judge it by how polished the interface looks. I look at whether everything underneath is doing its job. It's about making every part of a product work together.
> 
> Think of it like the human body. Strategy is the brain, UX is the heart, research keeps it breathing, information architecture gives it direction, and visual design brings it to life.
> 
> Every part has a purpose. Neglect one, and the entire experience can suffer.
> 
> 𝐓𝐡𝐞 𝐫𝐞𝐚𝐥 𝐜𝐫𝐚𝐟𝐭 𝐨𝐟 𝐩𝐫𝐨𝐝𝐮𝐜𝐭 𝐝𝐞𝐬𝐢𝐠𝐧 𝐢𝐬 𝐦𝐚𝐤𝐢𝐧𝐠 𝐚𝐥𝐥 𝐭𝐡𝐞𝐬𝐞 𝐩𝐚𝐫𝐭𝐬 𝐰𝐨𝐫𝐤 𝐢𝐧 𝐡𝐚𝐫𝐦𝐨𝐧𝐲.
> 
> Here's how I visualize the anatomy of UI/UX design.
> 
> Which part do you think gets overlooked most often?
> 
> #UIUXDesign #ProductDesign #UXStrategy #SeativeDigital

## Linked Evidence & Engineering Rules
- {'caption_id': '145', 'creator': '@uiux.subash', 'source': 'Card Shape, Depth, Spacing & Borders', 'insight': 'Card boundaries, internal padding, and Gestalt spacing communicate hierarchy more effectively than decorative gradients.'}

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
