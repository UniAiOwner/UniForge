# P3 Determinism & Reproducibility

- Identical inputs (`description`, `project_name`, `archetype`, offline seed patterns) produce identical `input_hash`, `bundle_id`, `dtcg_tokens`, and sorted JSON serialization (`test_offline_e2e_pipeline_context_dtcg_compose_and_p2_audit`, `test_e01_product_context_domains_ambiguity_and_determinism`).
- Only explicit timestamps (`created_at`, `retrieved_at`, `decided_at`) vary across runs.
