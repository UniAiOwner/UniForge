# Comment "SEND" and get the code free in your DM

- **Category**: `Forms, Inputs & Checkout (Hick-Hyman Tender Cap, Poka-Yoke & Zero-Loss Recovery)` (`08_forms_inputs_and_checkout`)
- **Creator**: `@starloom.in`
- **Shortcode**: `Dg2ZJLJJ-NK` | **Source**: https://www.instagram.com/p/Dg2ZJLJJ-NK/
- **Reference Image**: `032_starloom.in_Dg2ZJLJJ-NK.jpg`

![Comment "SEND" and get the code free in your DM](032_starloom.in_Dg2ZJLJJ-NK.jpg)

## Original Caption / Context
> Comment "SEND" and get the code free in your DM
> DM for paid projects 🔥
> 
> A premium file upload where every file visibly travels into a glossy cloud as its bytes go up.
> 
> 📂 Drag files in and the drop zone wakes up
> ☁️ Each file slides into the cloud by its real progress
> 💧 The cloud fills with colour, then turns green with a check
> 🔁 Lost connection? The cloud spits the file back, tap Retry
> ⚛️ Mobile card + full web page, React + Motion + GSAP
> 
> #reactjs #uidesign #webdevelopment #frontenddevelopment #microinteractions

## Linked Evidence & Engineering Rules
- {'corpus_index': '217', 'shortcode': 'Dg2ZJLJJ-NK', 'creator': '@starloom.in', 'pattern': 'Zero-Loss Inline Retry — preserves state on connection drop and surfaces instant inline Retry'}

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
