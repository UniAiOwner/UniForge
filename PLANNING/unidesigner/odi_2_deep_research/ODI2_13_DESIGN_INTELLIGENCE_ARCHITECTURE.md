# ODI-2 — Design Intelligence Architecture & Implementation (`ODI2_13`, `ODI2_16`)

`src/uniforge/ui_designer/design_intelligence/` extends UniUiDesigner cleanly without duplicating `TokenEngine`, `color_engine`, or `VisualIntelligence`:
- `models.py`: 16 Pydantic v2 contracts (`DesignSource`, `DesignObservation`, `VisualLanguage`, `ColorPalette`, `TypographyScale`, `LayoutPattern`, `ComponentPattern`, `InteractionPattern`, `MotionPattern`, `FormFactorProfile`, `DesignSystemProfile`, `DesignRecommendation`, `DesignQualityRule`, `DesignEvidence`, `DesignDirectionProfile`).
- `color_intelligence.py`: Deterministic OKLCH-to-sRGB (`oklch_to_hex`) generating 33 WCAG-AA-compliant palettes.
- `knowledge_corpus.py`: 10 verified sources, 12 visual languages, 4 typography scales, 6 layout patterns, 4 component patterns, 3 interaction patterns, 3 motion tokens, 7 form-factor profiles, 4 UX patterns, 5 quality rules.
- `industry_profiles.py`: 15 industry profiles + 40 materially distinct design directions (`build_40_design_directions()`).
- `decision_engine.py`: Context-aware `DesignDecisionEngine.recommend_directions(...)` wired onto `UniUiDesigner`.
