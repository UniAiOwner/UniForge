# 56 micro-animations. Light & dark. One seamless loop

- **Category**: `Icons, Optical Alignment & Visual Assets` (`04_icons_and_visual_assets`)
- **Creator**: `@fahimfaysal09`
- **Shortcode**: `Dhc4nBUJ1ny` | **Source**: https://www.instagram.com/p/Dhc4nBUJ1ny/
- **Reference Image**: `026_fahimfaysal09_Dhc4nBUJ1ny.jpg`

![56 micro-animations. Light & dark. One seamless loop](026_fahimfaysal09_Dhc4nBUJ1ny.jpg)

## Original Caption / Context
> 56 micro-animations. Light & dark. One seamless loop. ✨
> 
> Toggles, progress, feedback, weather, media, shapes and gestures, every tiny detail in motion.
> 
> Can you find where the loop starts? 👀
> 
> Save it for your next project 📌
> 
> Design & motion: @fahimfaysal09
> 
> #uidesign #uxdesign #uiux #microinteractions #motiondesign #uianimation #darkmode #iconanimation #interactiondesign #productdesign #appdesign #figma #designinspiration #uidesigner #motiongraphics #designcommunity

## Linked Evidence & Engineering Rules
- {'caption_id': '123', 'creator': '@fahimfaysal09', 'source': '56 Micro-Animations (Light & Dark Icon Systems)', 'insight': 'Demonstrates crisp icon state transitions across light and dark surfaces with single semantic accent highlights.'}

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
