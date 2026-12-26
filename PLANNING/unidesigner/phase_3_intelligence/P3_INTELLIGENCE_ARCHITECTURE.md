# P3 Plane-A Intelligence Architecture

- **Package:** `src/uniforge/ui_designer/intelligence/` + `src/uniforge/ui_designer/design_system/{token_engine,typography_engine,component_registry}.py`
- **Six Engines:** `ProductContextEngine` (E01), `DesignResearchEngine` + `DesignLearningEngine` (E02), `TokenEngine` + `TypographyEngine` + `ComponentRegistry` (E03), `VisualReferenceEngine` (E04), `DesignCompositionEngine` (E05), `DesignEvolutionEngine` (E06).
- **Offline-First Invariant:** Full pipeline (`E01 -> E02 seed -> E03 DTCG -> E05 UDCBundle -> P1 validation -> P2 static audit`) executes without cloud LLM, VLM, internet, UniMemory DB, or Android SDK.
