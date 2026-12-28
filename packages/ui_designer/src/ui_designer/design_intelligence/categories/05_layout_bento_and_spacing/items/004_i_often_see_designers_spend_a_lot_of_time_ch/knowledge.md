# I often see designers spend a lot of time choosing colors an

- **Category**: `Layout, Bento Grid Algebra & Spatial Spacing` (`05_layout_bento_and_spacing`)
- **Creator**: `@uiux.subash`
- **Shortcode**: `DhC_rNftIgE` | **Source**: https://www.instagram.com/p/DhC_rNftIgE/
- **Reference Image**: `004_uiux.subash_DhC_rNftIgE.jpg`

![I often see designers spend a lot of time choosing colors an](004_uiux.subash_DhC_rNftIgE.jpg)

## Original Caption / Context
> I often see designers spend a lot of time choosing colors and typography, but overlook one small detail that can completely change how a UI feels: 𝐭𝐡𝐞 𝐰𝐚𝐲 𝐜𝐨𝐧𝐭𝐞𝐧𝐭 𝐢𝐬 𝐩𝐫𝐞𝐬𝐞𝐧𝐭𝐞𝐝 𝐢𝐧𝐬𝐢𝐝𝐞 𝐜𝐚𝐫𝐝𝐬.
> 
> A card isn't just a container. Its shape, depth, spacing, borders, and visual treatment all influence how visitors read and navigate an interface.
> 
> When I'm working on product interfaces, I don't look at card styles as decoration. I look at what the content needs to communicate.
> 
> Does it need more visual weight? Clearer grouping? A stronger hierarchy? Or should it stay simple?
> 
> That's why I've collected 15 card styles worth experimenting with.
> 
> Not every style belongs in every interface. Knowing which one to use, and when, is part of developing a good design eye.
> 
> Save this for your next UI exploration.
> 
> #UIDesign #ProductDesign #UXDesign #InterfaceDesign #UIDesignInspiration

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
