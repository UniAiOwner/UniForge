# ODI-2: Real-World Product Studies

**Campaign:** UDS-ODI-2-2026-01  
**Date:** 2026-12-10 IST  
**Provenance:** Real HTTP-inspected sources in `ODI2_SOURCE_REGISTER.json` & `ODI2_SOURCE_OBSERVATIONS.json`

---

## 1. Inspected Product Archetypes & URLs

All product pattern URLs below were fetched with HTTP `200 OK` and recorded in `ODI2_SOURCE_REGISTER.json` (total `31` inspected `product_pattern` sources; representative observations extracted in `ODI2_SOURCE_OBSERVATIONS.json`):

| Source ID | Product / Reference | URL | Observed Architectural Pattern |
| :--- | :--- | :--- | :--- |
| `odi2-src-026` | Stripe | `https://stripe.com/in` | High-clarity financial hierarchy, tabular numeric emphasis, clean card spacing, restrained accent usage |
| `odi2-src-027` | Stripe Docs | `https://docs.stripe.com/` | Scannable developer-grade navigation, left rail + structured main content + code/action pane |
| `odi2-src-028` | Linear | `https://linear.app/` | High-contrast precision UI, tight typographic scale, keyboard-first command & list rhythm |
| `odi2-src-029` | Notion | `https://www.notion.com/product` | Modular content blocks, neutral canvas priority, low visual noise around primary workspace |
| `odi2-src-030` | Figma Design Systems | `https://www.figma.com/design-systems/` | Tokenized component governance, shared library consistency, multi-brand theme separation |

---

## 2. How Real-World Product Patterns Translate into UniUiDesigner Decisions

1. **Financial / Billing Discipline (Stripe pattern):**
   - Applied to UniRetail POS (`DIR-01`..`DIR-05`) and Fintech (`DIR-15`..`DIR-18`): tabular numerals, clear total-due prominence, unambiguous primary CTA (`Charge / Print`), and zero decorative clutter near payment actions.
2. **Dense Operational Speed (Linear pattern):**
   - Applied to Developer Tools (`DIR-29`, `DIR-30`) and B2B Admin (`DIR-25`, `DIR-26`): compact `112px` top navigation in landscape (`1600x1000`), structured 2-column content grids, and crisp hairline borders (`1dp`).
3. **Calm Modular Canvas (Notion / Figma pattern):**
   - Applied to Productivity (`DIR-19`, `DIR-20`) and Healthcare/Clinical (`DIR-06`..`DIR-09`): generous neutral surface hierarchy (`surface_low`, `surface`, `surface_high`) so critical alerts (e.g., expiry/batch warnings in UniMed) stand out immediately without visual fatigue.

---

## 3. Verified Industry Mapping

Cross-referenced against `ODI2_INDUSTRY_PROFILES.json` (`15` industries) and `ODI2_40_DIRECTIONS.json` (`40` directions), real-world product patterns prevent template collapse:
- Commerce/POS prioritizes thumb-zone reach and high-glare contrast (`>= 7:1` AAA for primary totals).
- Clinical/Pharmacy prioritizes error prevention, batch/expiry legibility, and clear confirm-action dialogs.
- SaaS/Admin prioritizes scannable multi-column density on expanded/landscape viewports.
