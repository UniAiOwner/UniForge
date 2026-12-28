# Your size picker hides which sizes are left

- **Category**: `Icons, Optical Alignment & Visual Assets` (`04_icons_and_visual_assets`)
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
- {'caption_id': '067', 'creator': '@appbrainy', 'source': 'Explicit Variant & Stock Status Tiles', 'insight': 'Status cues on compact tiles must be explicit and high-contrast rather than hidden in tiny grey subtext.'}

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
