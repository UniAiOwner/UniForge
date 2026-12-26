# E05 Design Composition & UDC Bundle Specification

- **Module:** `src/uniforge/ui_designer/intelligence/composition.py` (`DesignCompositionEngine`)
- **Outputs:** `UDCBundle` (`NavigationTopology`, `ScreenComposition[]`, `UniDesignContract[]`).
- **Invariants:** Validates unique routes and edge connectivity; enforces mandatory baseline states (`loading`, `content`, `empty`, `error`, plus `offline` if `offline_first=True`); validates every composed contract with P1 `validate_udc()`.
