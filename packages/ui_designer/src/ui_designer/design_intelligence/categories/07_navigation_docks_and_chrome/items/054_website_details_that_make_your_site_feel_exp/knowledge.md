# Website details that make your site feel expensive

- **Category**: `Navigation, Docks & Chrome (Hoober Thumb Zone, Adaptive Rails & POS Dock)` (`07_navigation_docks_and_chrome`)
- **Creator**: `@commercefyofc`
- **Shortcode**: `DhGSxM9FcfV` | **Source**: https://www.instagram.com/p/DhGSxM9FcfV/
- **Reference Image**: `054_commercefyofc_DhGSxM9FcfV.jpg`

![Website details that make your site feel expensive](054_commercefyofc_DhGSxM9FcfV.jpg)

## Original Caption / Context
> Website details that make your site feel expensive 💎
> 
> A premium website isn't about more pages. It's the small moments people feel:
> 
> ✅ Buttons that squeeze when pressed
> ✅ Loading shimmer instead of a blank page
> ✅ Items that fly into the basket
> ✅ A sticky Book bar that follows you
> ✅ Forms that tick as you type
> ✅ Sliding tabs and count-up numbers
> ✅ Sections that rise as you scroll
> ✅ Send buttons that turn into a tick
> 
> Which one would you add first? Tell us in the comments 👇
> Comment or DM "WEBSITE" and we'll show you what we'd add to yours.
> 
> 📌 Save this for your next website and share it with someone building one.
> 
> #webdesign #websitedesign #uxdesign #smallbusinessuk #commercefy

## Linked Evidence & Engineering Rules
- {'corpus_index': '195', 'shortcode': 'DhGSxM9FcfV', 'creator': '@commercefyofc', 'pattern': 'Sticky Book/Checkout Bar & sliding tabs — keeps primary conversion CTA anchored in thumb reach'}

### Category Rules Applied
- **NAV-01**: {'id': 'NAV-01', 'name': 'Hoober 49% Natural Thumb Zone Lock', 'spec': 'Keep all high-frequency POS actions (Scan IMEI, Cart, Review Bill, Confirm & Print) inside the bottom 49% Natural Thumb Zone arc with minimum 48x48dp touch targets (Material/AAA floor, exceeding WCAG 2.2 SC 2.5.8 24px minimum).', 'severity': 'CRITICAL'}
- **NAV-02**: {'id': 'NAV-02', 'name': 'Top AppBar Hard-Zone Ban', 'spec': 'Strictly ban frequent POS triggers (Scan, Add Item, Pay, Print) from Top AppBar corners (Hard Zone). Reserve Top AppBar strictly for passive context (Store Title, Sync Status pill, Back/Drawer leading, overflow).', 'severity': 'CRITICAL'}
- **NAV-03**: {'id': 'NAV-03', 'name': 'Adaptive Navigation Chrome Breakpoints', 'spec': 'Compact Mobile (<600dp): Bottom Navigation Bar capped at <=5 top-level destinations with Floating Island Dock. Medium Tablet (600-840dp): Vertical Navigation Rail (72-80dp width). Expanded Desktop (>840dp): Persistent Sidebar (210-240dp width).', 'severity': 'HIGH'}
- **NAV-04**: {'id': 'NAV-04', 'name': 'Floating Island Dock & Scan Orb', 'spec': 'Use a pill-shaped Floating Island Dock suspended above bottom system insets with an elevated central/primary Scan Orb (>=56dp) and sliding active-tab indicator pill. Supports Quick Create morphing into <=6 actions max.', 'severity': 'HIGH'}
- **NAV-05**: {'id': 'NAV-05', 'name': 'Vertical Frosted Quick-Rail', 'spec': 'On landscape tablet/POS split-screen, pair workspace content with a Vertical Frosted Quick-Rail (72-80dp) obeying GATE-GLASS-BUDGET (<=2 glass surfaces on API 33+, 0 live blur on API <=30 with 92-96% tonal matte + 1dp hairline border >=3.0:1).', 'severity': 'MEDIUM'}

### Bans / Anti-Patterns
- Placing frequent POS triggers (Scan IMEI, New Sale, Pay, Print) in Top AppBar corners (Hard Zone).
- Mobile Bottom Navigation Bars with >5 top-level destinations.
- Touch targets <48dp on POS action buttons, steppers, or dock orbs.
- Multi-surface live backdrop blur (>2 glass nodes on API 33+, any live blur on API <=30).
