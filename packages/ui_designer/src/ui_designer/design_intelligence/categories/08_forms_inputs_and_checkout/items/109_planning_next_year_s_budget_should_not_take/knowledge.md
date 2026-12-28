# Planning next year's budget should not take ten spreadsheets

- **Category**: `Forms, Inputs & Checkout (Hick-Hyman Tender Cap, Poka-Yoke & Zero-Loss Recovery)` (`08_forms_inputs_and_checkout`)
- **Creator**: `@hridoycraft`
- **Shortcode**: `DhXVV4WPM9g` | **Source**: https://www.instagram.com/p/DhXVV4WPM9g/
- **Reference Image**: `109_hridoycraft_DhXVV4WPM9g.jpg`

![Planning next year's budget should not take ten spreadsheets](109_hridoycraft_DhXVV4WPM9g.jpg)

## Original Caption / Context
> Planning next year's budget should not take ten spreadsheets.
> 
> Change one number in a sheet and it's hard to see what else moves. Here you pull one slider. Marketing goes up to $2,500 a month, and you see the yearly cost and the profit you'd keep right away.
> 
> How do you plan your yearly budget?
> 
> Designed by Hridoy
> More work: hridoy.pro
> 
> #uidesign #dashboarddesign #budgeting #fintech #businessfinance #uiuxdesign #uxdesign #productdesign #saasdesign #datavisualization #budgetplanning #designinspiration

## Linked Evidence & Engineering Rules
- {'corpus_index': '040', 'shortcode': 'DhXVV4WPM9g', 'creator': '@hridoycraft', 'pattern': 'Live Financial Delta Preview — instant downstream profit/balance recalculation as input changes'}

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
