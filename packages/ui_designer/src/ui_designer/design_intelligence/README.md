# `ui_designer.design_intelligence`

Research-backed UI/UX knowledge corpus, OKLCH perceptual color palette generation, 15 industry profiles, 40 distinct design directions, OriginOS 7 visual/interaction foundations, and contextual intent-to-action modeling (`UDS-OVERNIGHT-2026-01`, `ODI-2`, `O7`, `UOD-02`).

## Modules & Key Symbols

- [`models.py`](models.py): Pydantic v2 contracts (`DesignDirectionProfile`, `DesignSource`, `DesignObservation`, `VisualLanguage`, `ColorPalette`, `TypographyScale`, `LayoutPattern`, `ComponentPattern`, `InteractionPattern`, `MotionPattern`, `FormFactorProfile`, `DesignPattern`, `DesignQualityRule`, `DesignEvidence`, `DesignSystemProfile`, `DesignRecommendation`).
- [`color_intelligence.py`](color_intelligence.py): `oklch_to_hex()`, `build_palette_family()`, `generate_all_palettes()`, `palette_map_by_id()` — OKLCH-inspired perceptual palette builder with WCAG 2.2 checks.
- [`decision_engine.py`](decision_engine.py): `DesignDecisionEngine` — recommends genuinely distinct `DesignSystemProfile` directions (`PREMIUM_MINIMAL`, `EXPRESSIVE_MODERN`, `ENTERPRISE_PRO`, `SOFT_DEPTH`, `GLASS_MODERN`, `EDITORIAL`, `DATA_DENSE`, `ORGANIC_MODERN`, `COMMERCE_PREMIUM`, `ACCESSIBILITY_FIRST`, `NEO_BRUTALIST`, `DARK_PROFESSIONAL`).
- [`industry_profiles.py`](industry_profiles.py): `IndustryDesignProfile`, `DistinctDesignDirection`, `get_15_industry_profiles()`, `build_40_design_directions()`.
- [`knowledge_corpus.py`](knowledge_corpus.py): `get_research_sources()`, `get_visual_languages()`, `get_typography_scales()`, `get_layout_patterns()`, `get_component_patterns()`, `get_interaction_patterns()`, `get_motion_patterns()`, `get_form_factor_profiles()`, `get_design_patterns()`, `get_design_quality_rules()`.
- [`originos7_foundation.py`](originos7_foundation.py): `OriginOS7ModuleSpec`, `OriginOS7VisualFoundation`, `ComponentStateToken`, `ComponentMatrixEntry`, `get_originos7_component_state_matrix()`, `build_originos7_palettes()`, `get_originos7_visual_foundation()`.
- [`originos7_interactions.py`](originos7_interactions.py): `OriginIslandSpec`, `ThumbZoneErgonomicsSpec`, `MorphTransitionSpec`, `ControlledBlurPolicy`, `WorkbenchLayoutSpec`, `evaluate_thumb_zone_ergonomics()`, `get_originos7_morph_and_blur_specs()`, `get_originos7_workbench_profiles()`.
- [`contextual_intent.py`](contextual_intent.py): `ContextualTrigger`, `IntentClassification`, `ContextualActionRecommendation`, `ContextualIntentEngine`.

## Invariants & Limitations

- **Deterministic & Offline**: All 15 industry profiles, 40 design directions, and knowledge corpus entries are self-contained in Python without external network calls.
- **Provenance**: `DesignDecisionEngine` binds every recommendation to `DesignEvidence` and named typography/layout/motion IDs.
