# P6 Test Matrix

| Suite / Command | Scope | Distinguishes |
| :--- | :--- | :--- |
| `tests/ui_designer/test_p6_contracts_and_registry.py` | 11-adapter registry, non-retryable error taxonomy, idempotency, UniGov fail-closed gates, UniSkill trust policy, UniMemory approval + provenance gate | Contract + isolated live DB (`UNICORTEX_BRAIN_MEMORY_DB`) |
| `tests/ui_designer/test_p6_adapters_and_workflows.py` | UniVerify Z3 bounds, UniExec sandbox policy rejection, UniBus secret-scrubbing & publish, UniWatch read-only drift, Triad, Deliberation, UniReview, Screen Studio, E2E workflows (standalone & governed), CLI `integrations` & `workflow` | Live local adapters + contract boundaries |
| `tests/ui_designer/` (`79` total tests) | P1–P6 full UI Designer regression | Unit, contract, and local integration |
| `tests/test_design_engine.py`, `tests/test_genesis.py`, `tests/test_cli_smoke.py` | Legacy `DesignEngine` facade, `VisionGenesisArchitect`, root CLI smoke | Backward compatibility (`91` combined) |
