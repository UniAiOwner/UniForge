# Let this dashboard cook

- **Category**: `Icons, Optical Alignment & Visual Assets` (`04_icons_and_visual_assets`)
- **Creator**: `@ux_surgery`
- **Shortcode**: `DhajmeyPt38` | **Source**: https://www.instagram.com/p/DhajmeyPt38/
- **Reference Image**: `043_ux_surgery_DhajmeyPt38.jpg`

![Let this dashboard cook](043_ux_surgery_DhajmeyPt38.jpg)

## Original Caption / Context
> Let this dashboard cook 🧑‍🍳 
> 
> Soft shadows, thin numbers and just one orange that only glows when something’s actually happening. 
> 
> And the best part? You don’t dig through filters, you just ask and it fixes itself ✨ 
> 
> Would you trust a dashboard you can talk to? 
> 
> #uxdesign #uidesign #productdesign #dashboarddesign #uxfixes

## Linked Evidence & Engineering Rules
- {'caption_id': '106', 'creator': '@ux_surgery', 'source': 'Monochrome Surface + Single Active Accent', 'insight': 'Soft monochrome surfaces with a single semantic accent that lights up only when an item is active or needs attention.'}

### Category Rules Applied
- **ICON-01**: Every interactive icon button MUST declare a minimum 48x48dp physical touch target envelope while rendering the visual glyph at 20dp (dense rows/badges) or 24dp (primary toolbar/nav) centered inside the hit box.
- **ICON-02**: Inline leading/trailing icons paired with text MUST align to the optical cap-height midline of the adjacent text line rather than raw bounding-box top/bottom, compensating for asymmetric glyph visual weight (e.g., play triangles shifted +1.5dp along tip axis, circular badges aligned to x-height/cap-height center).
- **ICON-03**: Device and OEM brand thumbnails (vivo, realme, iPhone, Samsung, Xiaomi) MUST render inside continuous superellipse/squircle containers (RoundedCornerShape(12.dp) for 48dp thumbs, 16.dp for 64dp product cards) satisfying concentric radius math against parent padding, with a 1dp hairline border (>=10% alpha dark / subtle outline light) so white/silver phone silhouettes never bleed into the card surface.
- **ICON-04**: Navigation rails, toolbars, and dense POS action strips MUST keep inactive icons on monochrome neutral ink (muted slate/charcoal) and reserve semantic color accents strictly for the single active, selected, or alert-bearing icon state.
- **ICON-05**: Every actionable or standalone informational icon MUST provide a concise, action-oriented TalkBack contentDescription (e.g., 'Scan IMEI barcode', 'Print tax receipt'). Purely decorative icons paired with visible text labels MUST set contentDescription = null to prevent redundant screen-reader announcements.

### Bans / Anti-Patterns
- Interactive icon buttons smaller than 48x48dp physical touch target.
- Multi-color rainbow icon sets on neutral dashboards (violates monochrome surface + single active-only semantic accent).
- Mixing 1dp hairline icons with 2dp bold filled icons in the same navigation bar or action row.
- Missing contentDescription on standalone IconButtons or duplicate contentDescription on decorative icons next to text.
