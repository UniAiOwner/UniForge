# Your size picker hides which sizes are left

- **Category**: `Forms, Inputs & Checkout (Hick-Hyman Tender Cap, Poka-Yoke & Zero-Loss Recovery)` (`08_forms_inputs_and_checkout`)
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
- {'corpus_index': '067', 'shortcode': 'DhKiO8Elcwd', 'creator': '@appbrainy', 'pattern': 'Stock-Aware Variant Picker — replaces hidden 9px sold-out text with inline stock counts and disabled states on each chip'}

### Category Rules Applied
- **CHK-01**: {'id': 'CHK-01', 'name': 'Hick-Hyman 3-4 Primary Tender Cap', 'spec': "Cap primary checkout tender buttons at 3-4 options (Cash, UPI QR, Card, Khata) to keep decision latency at ~464-606ms. Secondary methods (Split Payment, Cheque, Gift Card) collapse into a single 'More' sheet.", 'severity': 'CRITICAL'}
- **CHK-02**: {'id': 'CHK-02', 'name': 'Bottom-Anchored 3x4 OTP & PIN Pads', 'spec': 'All OTP, staff PIN, and numeric quantity/amount keypads MUST use a 3x4 grid anchored in the bottom Natural Thumb Zone with >=48x48dp keys, 6-step visual progress or slot feedback, and inline shake on mismatch without clearing valid context.', 'severity': 'HIGH'}
- **CHK-03**: {'id': 'CHK-03', 'name': 'Stock-Aware Poka-Yoke Variant Pickers', 'spec': "Variant/RAM/Storage/Color pickers MUST embed live stock availability directly inside each >=48dp chip: out-of-stock variants are greyed out with strikethrough and disabled; low-stock variants show '2 left' in C4 Amber (#D97706) at >=11sp.", 'severity': 'HIGH'}
- **CHK-04**: {'id': 'CHK-04', 'name': 'Zero-Loss Inline Recovery (POS, IMEI & Khata)', 'spec': "1) POS UPI/network failure preserves the Long paise cart and renders inline [Retry UPI] [Switch to Cash] [Save Pending]. 2) Duplicate IMEI scan triggers a 150ms horizontal shake + inline chip 'IMEI already in Bill #1042 — [View] [Scan Next]' without closing the camera, plus a 48dp 'Type last 4 digits' thumb fallback. 3) Khata settlement previews live balance delta before commit and offers a 4s [Undo] toast.", 'severity': 'CRITICAL'}
- **CHK-05**: {'id': 'CHK-05', 'name': 'Law ACC-001 Integer Paise Currency Input', 'spec': 'All currency inputs MUST pass through sanitizeCurrencyInput() to produce deterministic integer paise (Long). Zero Float/Double arithmetic is permitted in cart totals, tax, discounts, or Khata balances.', 'severity': 'CRITICAL'}

### Bans / Anti-Patterns
- Presenting >4 primary tender buttons on the main checkout surface.
- Floating-point (Float/Double) currency math or un-sanitized decimal text fields.
- Hiding stock availability in 9px grey captions below identical variant boxes.
- Wiping the POS cart or closing the IMEI camera on network/duplicate error.
