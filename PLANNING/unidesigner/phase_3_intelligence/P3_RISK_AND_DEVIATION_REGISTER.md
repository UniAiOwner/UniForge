# P3 Risk and Deviation Register

## 1. Deviations from P0/P3 Spec
- **Shared Models File (`core/intelligence_models.py`):** Placed Plane-A typed contracts in `core/intelligence_models.py` rather than inflating P1/P2 `core/models.py`, keeping modules cohesive and Ruff-clean.
- **Test Organization:** Consolidated P3 tests into 4 focused files (`test_intelligence_engines.py`, `test_dtcg_and_components.py`, `test_composition_evolution_sync.py`, `test_intelligence_cli.py`) using deterministic `tmp_path` fixtures instead of separate empty subdirectories.

## 2. Residual Limitations (Honest Boundary)
- **No VLM / OCR Executed:** `VisualReferenceEngine` uses Pillow (`13.0.0`) color/geometry + binary fallback; `VisualModelProvider` is an optional Protocol.
- **Partial `UniMemory` / `UniGov` Adapter:** `DesignKnowledgeSink` (`InMemoryKnowledgeSink`) and `GovernanceApprovalPort` enforce provenance & approval gates locally; full cross-package adapters belong to P6.
