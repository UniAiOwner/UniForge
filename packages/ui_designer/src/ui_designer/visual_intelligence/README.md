# `ui_designer.visual_intelligence`

P11 Visual Intelligence & Design Refinement Engine (`UD-P11-01`): safe visual artifact ingestion, deterministic structural extraction, DTCG token mapping, quality evaluation, visual accessibility analysis, controlled refinement, regression comparison, and OmniParser v2 DPI-aware grounding.

## Modules & Key Symbols

- [`models.py`](models.py): Typed Pydantic v2 contracts (`VisualSourceKind`, `VisualElementRole`, `VisualFindingCategory`, `VerificationScope`, `BoundingBox`, `VisualInput`, `VisualAssetMetadata`, `VisualAnalysisRequest`, `VisualElement`, `VisualRegion`, `DesignTokenMapping`, `VisualFinding`, `VisualDocument`, `VisualQualityReport`, `RefinementProposal`, `RefinementExecutionResult`, `VisualComparisonRequest`, `VisualComparisonReport`, `VisualCertificationRecord`).
- [`ingestion.py`](ingestion.py): `VisualIngestionEngine`, `VisualIngestionError` — safe, deterministic ingestion and normalization of visual artifacts.
- [`structure.py`](structure.py): `VisualStructureExtractor`, `rgb_to_hex()` — deterministic foreground box extraction, region color sampling, `uiautomator` XML parsing (`_parse_uiautomator_xml`), and optional OCR crop inspection.
- [`design_mapping.py`](design_mapping.py): `VisualDesignMapper` — maps extracted visual colors/regions to DTCG design tokens.
- [`evaluation.py`](evaluation.py): `VisualQualityEvaluator` — single-screen and multi-screen visual quality scoring and overlap detection.
- [`accessibility.py`](accessibility.py): `VisualAccessibilityAnalyzer` — pixel/geometry visual accessibility checks (honest, non-substitutive for screen-reader runtime tests).
- [`refinement.py`](refinement.py): `RefinementEngine` — architecture-aware controlled refinement proposals.
- [`regression.py`](regression.py): `VisualRegressionEngine` — viewport-checked, masked, and structural visual regression comparison.
- [`omniparser_adapter.py`](omniparser_adapter.py): `OmniParserState`, `OmniParserProbe`, `ParsedUIElement`, `OmniParserScreenMap`, `probe_omniparser()`, `parse_omniparser_detections()` — DPI-aware `48dp` touch-target grounding adapter.

## Invariants & Honest Limitations

- **Honest OmniParser Probing**: `probe_omniparser()` reports `OmniParserState.UNAVAILABLE` if the `omniparser` package or model weights are not installed locally.
- **Non-Substitutive Accessibility**: `VisualAccessibilityAnalyzer` explicitly marks visual/pixel checks as complementary—never a substitute for TalkBack / accessibility-service runtime verification.
