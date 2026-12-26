# UniUiDesigner P11 — Master Architecture (`P11.0`)

**Mission:** `UD-P11-01` — Visual Intelligence & Design Refinement Engine  

---

## 1. Architectural Principle

P11 adds a deterministic, local, contract-governed **Visual Intelligence & Design Refinement Engine** under `src/uniforge/ui_designer/visual_intelligence/` without duplicating P0–P10 systems (`ApplicationContract`, `ScreenGraphEngine`, `TokenEngine`, `ComponentRegistry`, `AdaptiveLayoutDecisionEngine`, `VisualBaselineManager`, `VisualComparisonEngine`).

```
VisualInput (PNG/JPG/SVG/Preview + optional UI XML / AppContract / DTCG Tokens)
    │
    ▼
VisualIngestionEngine (Magic-byte + size/pixel guard + SHA-256 + normalization)
    │
    ▼
VisualStructureExtractor (Connected-component/contour regions + hierarchy + element classification)
    │
    ▼
VisualDesignMapper (Color clustering, spacing/radius/typography estimation -> TokenEngine matching)
    │
    ├──► VisualQualityEvaluator (Hierarchy, alignment, clipping, density, multi-screen consistency)
    ├──► VisualAccessibilityAnalyzer (WCAG contrast via color_engine, touch target bounds + explicit limitations)
    └──► VisualRegressionEngine (Viewport check + masked pixel/structural/region/geometry diff)
            │
            ▼
RefinementEngine (Architecture-aware RefinementProposal -> Dry-run / Approved Apply / Rollback)
```

---

## 2. Package Layout (`src/uniforge/ui_designer/visual_intelligence/`)

1. `models.py` — Strictly typed Pydantic v2 contracts (`VisualInput`, `VisualAssetMetadata`, `VisualAnalysisRequest`, `VisualDocument`, `VisualRegion`, `VisualElement`, `RecognitionEvidence`, `DesignTokenMapping`, `VisualFinding`, `VisualQualityReport`, `RefinementProposal`, `RefinementExecutionResult`, `VisualComparisonRequest`, `VisualComparisonReport`, `VisualCertificationRecord`).
2. `ingestion.py` — `VisualIngestionEngine`: safe local file ingestion, path traversal/symlink guard, magic-byte validation, decompression-bomb/pixel-limit checks (`<= 4096x4096`, `<= 10 MiB`), SVG DOCTYPE/ENTITY/script/external-href rejection, SHA-256 provenance, and normalized `RGB` matrix metadata.
3. `structure.py` — `VisualStructureExtractor`: deterministic NumPy/Pillow connected-component & edge-based UI region/element segmentation, containment hierarchy, region role classification (`TOP_BAR`, `NAVIGATION`, `CARD`, `LIST_ITEM`, `BUTTON`, `INPUT`, `ICON`, `TEXT_BLOCK`, `SURFACE`, `MEDIA`, `UNKNOWN`), optional `uiautomator` XML hierarchy enrichment, and optional `tesseract` OCR hook (never fabricated).
4. `design_mapping.py` — `VisualDesignMapper`: deterministic quantized color extraction, foreground/background estimation, spacing rhythm & corner-radius/typography scale inference, and delta-E/Euclidean matching against `TokenEngine` DTCG tokens with explicit `MeasurementMethod` provenance.
5. `evaluation.py` — `VisualQualityEvaluator`: single-screen and multi-screen visual quality scoring (`0..100`), visual hierarchy, alignment/grid regularity, crowding/overlap/edge-clipping detection, and cross-screen consistency (palette/header/nav/rhythm drift).
6. `accessibility.py` — `VisualAccessibilityAnalyzer`: visual WCAG 2.2 contrast estimation via `color_engine.contrast_ratio`, minimum interactive touch-target bounding checks (`48dp`-equivalent pixel mapping using DPI/density), density/crowding heuristics, with explicit non-substitution disclaimers (`TalkBack`, focus order, screen-reader traversal remain `UNVERIFIED` by screenshots alone).
7. `refinement.py` — `RefinementEngine`: converts `VisualFinding` items into bounded, reversible `RefinementProposal` objects targeting `ApplicationContract` / `TokenSet` overrides, supports `dry_run`, requires explicit `approved_by` + `proposal_id` for `apply`, snapshots pre-change state for deterministic `rollback`, and blocks unapproved/cross-scope/token-breaking changes.
8. `regression.py` — `VisualRegressionEngine`: extends `VisualComparisonEngine` with viewport/DPI validation, `ignored_regions` mask handling, region-count/bounding-box/geometry drift metrics, and structured `VisualComparisonReport`.
9. `__init__.py` — Clean exports, wired into `UniUiDesigner` (`analyze_visual`, `evaluate_visual_suite`, `propose_visual_refinements`, `apply_visual_refinement`, `rollback_visual_refinement`, `compare_visual_intelligence`).
