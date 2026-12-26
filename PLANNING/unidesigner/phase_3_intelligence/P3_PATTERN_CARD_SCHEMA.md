# DesignPatternCard Schema & Offline Seed Library

- **Model (`core/intelligence_models.py`):** `DesignPatternCard` with `pattern_id`, `pattern_version`, `source_provenance` (`SourceProvenance`), `trust_tier`, `license`, `deduplication_key` (SHA-256), and `known_limitations`.
- **Offline Seed (`build_offline_seed_patterns`):** Ships 3 deterministic baselines (`Material 3 Expressive Baseline`, `Liquid Glass / NeuGlass Surface Guard`, `Tactile Shop POS & Tabular Ledger`) tagged `source_type="offline_seed"`, `T2_CURATED`.
