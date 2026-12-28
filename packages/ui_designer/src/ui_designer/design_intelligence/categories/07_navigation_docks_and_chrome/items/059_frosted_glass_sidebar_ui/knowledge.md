# Frosted glass sidebar UI

- **Category**: `Navigation, Docks & Chrome (Hoober Thumb Zone, Adaptive Rails & POS Dock)` (`07_navigation_docks_and_chrome`)
- **Creator**: `@clevr_ai`
- **Shortcode**: `DgjWMe4BnN6` | **Source**: https://www.instagram.com/p/DgjWMe4BnN6/
- **Reference Image**: `059_clevr_ai_DgjWMe4BnN6.jpg`

![Frosted glass sidebar UI](059_clevr_ai_DgjWMe4BnN6.jpg)

## Original Caption / Context
> Frosted glass sidebar UI ✨
> 
> Click to expand, slide into messages, fold projects, switch to night mode. Every interaction glides. 🧊⚡
> 
> Would you use this in your next app? Tell me below 👇
> 
> 💾 Save for UI inspo.
> Follow @clevr_ai for more design and AI.
> 
> #uidesign #uxdesign #glassmorphism #webdesign #motiondesign

## Linked Evidence & Engineering Rules
- {'corpus_index': '190', 'shortcode': 'DgjWMe4BnN6', 'creator': '@clevr_ai', 'pattern': 'Frosted Glass Sidebar UI — collapsible desktop sidebar (210-240dp) with light/dark mode parity'}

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
