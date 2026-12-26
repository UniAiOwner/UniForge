# ODI-2: Motion and Physics Research

**Campaign:** UDS-ODI-2-2026-01  
**Date:** 2026-12-10 IST  
**Provenance:** `ODI2_SOURCE_REGISTER.json`, `ODI2_SOURCE_OBSERVATIONS.json`

---

## 1. Inspected Motion References

- **Material Design 3 Motion (`odi2-src-004`, `https://m3.material.io/styles/motion/overview/how-it-works`):** Easing and duration pairs matched to spatial distance (`emphasized` decelerate/accelerate curves for container transforms, crisp short durations for micro-state changes).
- **Apple HIG (`odi2-src-005`):** Physics-based continuity and interruptible transitions so user gestures never lock behind uncancelable animations.
- **WCAG 2.2 Motion / Reduced-Motion Alignment (`odi2-src-018`):** Respecting system `PREFERS_REDUCED_MOTION` / animator duration scale (`0x`) by degrading spatial slides to instant or subtle opacity crossfades.

---

## 2. Motion Archetype Rules in `design_intelligence`

| Archetype Profile | Transition Character | Duration Window | Reduced-Motion Fallback |
| :--- | :--- | :--- | :--- |
| **Tactile POS / Field Ops** | Snappy, zero-lag confirmation feedback | `120ms`–`200ms` | Instant state swap |
| **Clinical / Pharmacy** | Deterministic, calm state transition, zero bounce distraction | `180ms`–`250ms` | Crossfade `<= 100ms` |
| **Editorial / Luxury** | Smooth emphasized deceleration | `250ms`–`380ms` | Crossfade `<= 150ms` |
| **Developer / High-Density Admin** | Near-instant focus & list updates | `90ms`–`150ms` | Instant |

---

## 3. Verification Boundary (Honest Reporting)

Motion token specs (`duration_ms`, `easing`, `reduced_motion_safe`) are modeled and unit-tested deterministically in Python (`design_intelligence`). Live 60/120fps frame-timing / Macrobenchmark jank measurement on physical Android hardware remains an explicit runtime-device scope (not claimed from static specs).
