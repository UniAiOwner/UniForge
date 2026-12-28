# Raise the limit, see the impact

- **Category**: `Forms, Inputs & Checkout (Hick-Hyman Tender Cap, Poka-Yoke & Zero-Loss Recovery)` (`08_forms_inputs_and_checkout`)
- **Creator**: `@ui.iliasmiah000`
- **Shortcode**: `DhM_8_6hkIn` | **Source**: https://www.instagram.com/p/DhM_8_6hkIn/
- **Reference Image**: `013_ui.iliasmiah000_DhM_8_6hkIn.jpg`

![Raise the limit, see the impact](013_ui.iliasmiah000_DhM_8_6hkIn.jpg)

## Original Caption / Context
> Raise the limit, see the impact.
> 
> Owner policies in Atrium, an AI property management app I designed. From the portfolio to Robert Hale's approval policy: what agents do on their own, what he approves by text and what needs two approvals. Dana moves his auto approve limit from $500 to $750 and sees the last 90 days replayed: 16 of 19 requests would clear on their own, with 31 hours less waiting on Robert. The new limit only applies once he replies YES.
> 
> Every policy change shows its impact before anyone agrees to it.
> 
> Design the product. Build the site that sells it. Ship both.
> 
> Building a SaaS product? Let's talk.
> Now booking new projects from $1,000.
> Email: hello@beconfidency.agency
> WhatsApp: +880 1794 106516
> 
> #productdesign #uxdesign #saasdesign #proptech #uidesign

## Linked Evidence & Engineering Rules
- {'corpus_index': '136', 'shortcode': 'DhM_8_6hkIn', 'creator': '@ui.iliasmiah000', 'pattern': 'Policy/Limit Impact Replay — previewing exact financial impact before committing'}
- {'corpus_index': '161', 'shortcode': 'Df8Nh5iBFPO', 'creator': '@ui.iliasmiah000', 'pattern': 'Calm Retry & Short Confirmation Toasts — non-blocking 4s [Undo] / retry feedback'}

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
