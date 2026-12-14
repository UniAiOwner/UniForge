# ODI-2: UX and Accessibility Research

**Campaign:** UDS-ODI-2-2026-01  
**Date:** 2026-12-10 IST  
**Provenance:** `ODI2_SOURCE_REGISTER.json`, `ODI2_SOURCE_OBSERVATIONS.json`, `ODI2_RESEARCH_COVERAGE.json`

---

## 1. Inspected Accessibility & UX Standards

All `11` `accessibility_standard` sources and `17` `ux_research` sources were HTTP-inspected (`200 OK`), including:

| Source ID | Standard / Article | URL | Key Requirement |
| :--- | :--- | :--- | :--- |
| `odi2-src-018` | WCAG 2.2 Specification | `https://www.w3.org/TR/WCAG22/` | Perceivable, Operable, Understandable, Robust |
| `odi2-src-044` | SC 1.4.3 Contrast (Minimum) | `https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html` | Normal text `>= 4.5:1`, large text `>= 3.0:1` |
| `odi2-src-085` | SC 1.4.11 Non-text Contrast | `https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html` | UI components & focus indicators `>= 3.0:1` |
| `odi2-src-084` | SC 1.4.10 Reflow | `https://www.w3.org/WAI/WCAG22/Understanding/reflow.html` | Clean reflow without two-dimensional scrolling loss |
| `odi2-src-043` | SC 2.5.8 Target Size (Minimum) | `https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html` | Accessible minimum tap bounds (`>= 48dp` in Material/Android) |
| `odi2-src-021` | web.dev Accessible Tap Targets | `https://web.dev/articles/accessible-tap-targets` | Adequate spacing + `>= 48dp` touch area |
| `odi2-src-019` | NN/G Visual Hierarchy | `https://www.nngroup.com/articles/visual-hierarchy-ux-definition/` | Scale, contrast, and grouping drive scan order |
| `odi2-src-049` | NN/G 10 Usability Heuristics | `https://www.nngroup.com/articles/ten-usability-heuristics/` | Visibility of system status, error prevention, recognition over recall |

---

## 2. Accessibility Enforcement Across ODI-2

1. **OKLCH Contrast Gate (`color_intelligence.py`):**
   - Every generated palette across all `15` industries and `40` directions computes exact WCAG contrast ratios against `surface` and `surfaceContainer` pairs before acceptance (`>= 4.5:1` AA default, `>= 7.0:1` AAA for high-glare POS / clinical medicine alerts).
2. **Non-Color Error & Status Encoding:**
   - Status badges (Out of Stock, Expiry Soon, Payment Due) pair color tokens with explicit text labels and semantic icons so color-vision deficiency never hides critical state.
3. **2.0x Font Scaling & Android 15 Edge-to-Edge Insets:**
   - Adaptive rules avoid fixed-height text containers (`heightIn(min = ...)` instead of rigid `height(...)`) and enforce `Modifier.weight(1f)` on horizontal row text to prevent truncation/starvation.
