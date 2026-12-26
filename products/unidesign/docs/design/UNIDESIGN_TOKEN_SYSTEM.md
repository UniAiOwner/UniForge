# UniDesign Token System v0.2.0

**Status:** P2.1 implementation complete; validator execution reported PASS on 2026-12-21. Runtime/device qualification remains pending.  
**Canonical registry:** `design/tokens/unidesign.tokens.json`

## Source of truth and Android mapping

The JSON registry is canonical. Android Compose currently mirrors it in `UniDesignTheme.kt` through:
- `UniColors`: light/dark semantic color roles and supporting brand/status colors.
- `UniDimensions`: spacing and shape radii.
- `UniElevation`: elevation levels.
- `UniMotion`: semantic motion durations.
- `UniTypography`: explicit Material 3 typography roles, size and line-height.

Run the parity and contrast validator from the repository root:

```bash
python3 tools/validate_design_tokens.py
```

The validator fails closed for missing color-role mappings, JSON/Compose drift, missing dimension/motion/typography mappings, inaccurate recorded contrast ratios, and contrast pairs below their declared target. It uses only Python's standard library.

The validator is authored but has not yet been executed in the deferred laptop verification environment. A source-level parity check against the current branch was performed during implementation; that is not a substitute for running the committed script.

## Visual specimen previews

Android Studio previews are provided by `UniDesignLightTokenPreview` and `UniDesignDarkTokenPreview` in `UniDesignTokenPreview.kt`. They display the semantic palette, typography hierarchy, radius and elevation without introducing a production navigation destination.

## Token families

| Family | Current scope |
|---|---|
| Color | Light/dark foundations, brand, supporting accents and semantic states |
| Shape | Five semantic radii from xs to xl |
| Spacing | 4dp base unit and seven named non-zero spacing values |
| Elevation | none, low, raised, overlay |
| Typography | Ten Material 3 roles with explicit size and line height |
| Motion | Four duration tokens, standard easing guidance and reduced-motion policy |

Typography currently uses system fonts. Script coverage and font licensing review remain adoption gates.

## Contrast matrix scope

The registry records 28 declared Material 3 text foreground/background contrast pairs across light and dark schemes. Each ratio is calculated using the WCAG relative-luminance formula and compared with a 4.5:1 normal-text target.

This is not a blanket WCAG certification. Translucent status badges, custom tint combinations, disabled/pressed/focused states, chart palettes, non-text component boundaries and actual rendered compositing require component-level testing and visual inspection.

## Change policy

1. Change the JSON registry first.
2. Update the Compose semantic mapping in the same change.
3. Run `python3 tools/validate_design_tokens.py`.
4. Add or update contrast pairs whenever a foreground/background semantic pairing changes.
5. Record visual and accessibility evidence separately; a passing token validator is not a substitute for UI testing.
