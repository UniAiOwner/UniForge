# Nobody notices them. Everybody feels them

- **Category**: `Forms, Inputs & Checkout (Hick-Hyman Tender Cap, Poka-Yoke & Zero-Loss Recovery)` (`08_forms_inputs_and_checkout`)
- **Creator**: `@uiximran`
- **Shortcode**: `DhZtdYbgEjF` | **Source**: https://www.instagram.com/p/DhZtdYbgEjF/
- **Reference Image**: `056_uiximran_DhZtdYbgEjF.jpg`

![Nobody notices them. Everybody feels them](056_uiximran_DhZtdYbgEjF.jpg)

## Original Caption / Context
> Nobody notices them. Everybody feels them.
> 
> Pull to refresh. Slide to unlock. Hold to confirm. That small tick when it is done.
> 
> 30 micro-interactions, one screen, all moving.
> 
> 🎧 Sound on: the taps follow the light.
> 🔖 Save it for your next app.
> Which one would you tap first? 👇
> 
> #uidesign #microinteractions #uxdesign #motiondesign #appdesign #uiux #uianimation #mobileui #interactiondesign #productdesign #userinterface #userexperience #uiinspiration #designinspiration #webdesign #lightmode #minimaldesign #cleandesign #designsystem #uicomponents #animation #motiongraphics #creativecoding #frontend #mobileapp #uxtips #designtips #figmadesign #seamlessloop #dailyui

## Linked Evidence & Engineering Rules
- {'corpus_index': '093', 'shortcode': 'DhZtdYbgEjF', 'creator': '@uiximran', 'pattern': 'Hold-to-Confirm & Slide Micro-Interactions — reserved strictly for destructive actions'}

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
