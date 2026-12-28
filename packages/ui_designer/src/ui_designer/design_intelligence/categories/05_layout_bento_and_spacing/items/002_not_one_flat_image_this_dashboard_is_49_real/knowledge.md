# Not one flat image. This dashboard is 49 real parts

- **Category**: `Layout, Bento Grid Algebra & Spatial Spacing` (`05_layout_bento_and_spacing`)
- **Creator**: `@ignat.designer`
- **Shortcode**: `DhSSk3TCoYU` | **Source**: https://www.instagram.com/p/DhSSk3TCoYU/
- **Reference Image**: `002_ignat.designer_DhSSk3TCoYU.jpg`

![Not one flat image. This dashboard is 49 real parts](002_ignat.designer_DhSSk3TCoYU.jpg)

## Original Caption / Context
> Not one flat image. This dashboard is 49 real parts.
> 
> Pull it apart and every part has a name:
> → navigation: NavItem, RailItem, SearchField, UserCard
> → lists: WorkflowRow, ApprovalCard, Tabs, TableHeader
> → data: StatBlock, RunsChart, InsightBar, Legend
> → controls: Button, SegmentedControl, LinkButton
> 
> Flip it to dark and the same parts snap back. 30 screens like this, 50+ components, in Figma and HTML, plus React from Commercial up.
> 
> Save this for your next dashboard. Your personal discount is waiting at the link in bio.
> 
> #designsystem #uikit #figma #dashboarddesign #uidesign

## Linked Evidence & Engineering Rules
- {'caption_id': '242', 'creator': '@ignat.designer', 'source': 'Dichro Ops Hub (1,284 signals in, 3 out)', 'insight': "Strict module prioritization keeps the viewport within Miller's 4-9 module cap instead of dumping raw tables."}
- {'caption_id': '247', 'creator': '@ignat.designer', 'source': '49 Modular Dashboard Parts', 'insight': 'Composes layouts from typed atomic blocks (StatBlock, WorkflowRow, SegmentedControl) with consistent spacing tokens.'}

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
