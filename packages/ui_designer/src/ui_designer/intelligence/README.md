# `ui_designer.intelligence`

Plane A — Design Intelligence Engines (`E01`–`E06`) for context classification, provenance-enforced research, offline knowledge learning, deterministic visual reference extraction, UDC bundle composition, and controlled design evolution.

## Modules & Key Symbols

- [`product_context.py`](product_context.py): `ProductContextEngine` (`E01_PRODUCT_CONTEXT`) — classifies product descriptions into domains (`PHARMACY`, `RETAIL_POS`, `FINTECH`, `CLI`, `WORKSPACE`), hardware peripherals (`barcode_scanner`, `receipt_printer`, `camera`), personas, workflows, and `L01`–`L14` applicability.
- [`research.py`](research.py): `DesignResearchEngine`, `ResearchSourceProvider`, `LocalOnlyResearchProvider`, `validate_research_source_url()`, `sanitize_retrieved_text()` — enforces URL validation and strips prompt-injection payloads from retrieved research text.
- [`design_learning.py`](design_learning.py): `DesignLearningEngine`, `DesignKnowledgeSink`, `InMemoryKnowledgeSink`, `build_offline_seed_patterns()`, `make_approval_decision()` — deduplicates patterns and gates knowledge promotion on provenance/trust tier.
- [`visual_reference.py`](visual_reference.py): `VisualReferenceEngine`, `VisualModelProvider` — deterministic PNG/JPEG/SVG palette and geometric region extraction.
- [`composition.py`](composition.py): `DesignCompositionEngine` — synthesizes multi-screen topology, state contracts, and P1-validated `UDCBundle` outputs.
- [`evolution.py`](evolution.py): `DesignEvolutionEngine`, `GovernanceApprovalPort` — manages controlled `EvolutionProposal` workflows bound to `DesignLearningEngine`.

## Invariants & Honest Limitations

- **Prompt-Injection Defense**: `DesignResearchEngine` runs `sanitize_retrieved_text()` and `validate_research_source_url()` before any retrieved content enters downstream synthesis.
- **No Built-in VLM/OCR in E04**: `VisualReferenceEngine` performs deterministic palette and geometric region extraction; neural UI grounding lives separately in [`visual_intelligence`](../visual_intelligence/README.md) (`omniparser_adapter.py`).
- **Governance Port**: `DesignEvolutionEngine` requires `GovernanceApprovalPort` / `DesignKnowledgeSink` for persistent external promotion; standalone mode uses `InMemoryKnowledgeSink`.
