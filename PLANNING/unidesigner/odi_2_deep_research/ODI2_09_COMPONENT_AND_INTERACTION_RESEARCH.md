# ODI-2: Component and Interaction Research

**Campaign:** UDS-ODI-2-2026-01  
**Date:** 2026-12-10 IST  
**Provenance:** `ODI2_SOURCE_REGISTER.json`, `ODI2_SOURCE_OBSERVATIONS.json`, P11/ODI-2 Experiments

---

## 1. Inspected Component & Interaction Standards

- **Material Design 3 (`odi2-src-001`, `https://m3.material.io/`):** Token-driven container roles (`primaryContainer`, `surfaceContainerLow/High`), explicit state layers (hover/pressed/focused/dragged), and adaptive navigation rail vs bottom bar switching by Window Size Class.
- **Fluent 2 (`odi2-src-006`, `https://fluent2.microsoft.design/`):** Structured elevation + stroke combinations, compact desktop vs comfortable touch density modes, and explicit keyboard focus rings.
- **Apple Human Interface Guidelines (`odi2-src-005`, `https://developer.apple.com/design/human-interface-guidelines/`):** Clear visual hierarchy via size/weight before color alone, minimum interactive target sizing, and predictable modal/confirmation semantics.
- **NN/G Progressive Disclosure & 10 Heuristics (`odi2-src-020`, `odi2-src-049`):** Deferring secondary actions into bottom sheets/overflow menus keeps primary workflows fast and error-resistant.

---

## 2. Core Interaction Contracts Encoded in UniUiDesigner

1. **Interactive Target Floor (L10 / Touch Target Physics):**
   - Every primary CTA, icon button, and list-row action enforces minimum `48dp x 48dp` touch bounds (verified statically in P2/L10 and visually in P11 `VisualQualityEvaluator`).
2. **State Completeness (L06 MVI Contract):**
   - Every generated screen explicitly models `Loading`, `Content`, `Empty`, `Error`, and `Offline` states so interactive surfaces never silently hang or hide failure recovery.
3. **Destructive & High-Risk Confirmation:**
   - Sensitive actions (e.g., clinical/pharmacy overrides or irreversible stock adjustments) bind through `requires_confirm_dialog` -> `onEvent(event)` MVI handlers (verified in P8.2/P8.3 and preserved across ODI-2).
4. **Landscape & Multi-Pane Clearance (ODI-2 Empirical Finding):**
   - Across `DIR-25`, `DIR-26`, and `DIR-33`..`DIR-36` (`1600x1000`), moving primary CTAs into clear non-overlapping zones above bottom navigation bars resolved visual occlusion findings and lifted P11 visual quality scores from `85.75` to `94.0`–`97.0/100`.
