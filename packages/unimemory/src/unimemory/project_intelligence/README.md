# `unimemory.project_intelligence` (UM-PIE & UPIS)

Project-scoped knowledge lifecycle (`UM-PIE`) and governed knowledge evolution (`UPIS`) for UniMemory.

## Core Capabilities & Modules

### Engine, Registry & Ingestion
- [`__init__.py`](__init__.py) — Public UM-PIE & UPIS exports.
- [`engine.py`](engine.py) & [`engine_queries.py`](engine_queries.py) — `ProjectIntelligenceEngine` orchestrating source ingestion, query APIs, recovery of incomplete runs, and project isolation.
- [`registry.py`](registry.py) — `ProjectRegistry` and `validate_project_id` managing isolated per-project SQLite databases.
- [`extractor.py`](extractor.py) & [`sync_pipeline.py`](sync_pipeline.py) — `ExtractedKnowledge`, `ExtractedRelation`, `parse_frontmatter`, and incremental content-hashed ingestion of plans, ADRs, reports, and code.
- [`authority.py`](authority.py) & [`reconciler.py`](reconciler.py) — `classify_source_category`, `determine_allowed_statuses`, and `KnowledgeReconciler` for authority-aware conflict detection and supersession.
- [`resolution.py`](resolution.py) — `EntityResolver` surfacing candidate entity merges without silent automatic merging.

### Context, Comparison, Impact & Traceability
- [`context_graph.py`](context_graph.py), [`context_history.py`](context_history.py), [`context_retriever.py`](context_retriever.py) — `ProjectContextAssembler` for source-grounded project context and historical decision recall.
- [`comparison.py`](comparison.py) & [`comparison_builders.py`](comparison_builders.py) — `PlanComparator` for comparing plan revisions.
- [`impact.py`](impact.py), [`impact_models.py`](impact_models.py), [`impact_simulation.py`](impact_simulation.py) — `ChangeImpactEngine`, `CANONICAL_10_DIMENSIONS`, `SUPPORTED_INPUT_TYPES`, and `SimulationCycleFinding` cycle detection.
- [`traceability.py`](traceability.py) & [`traceability_helpers.py`](traceability_helpers.py) — `RequirementTraceabilityEngine` and `CANONICAL_TRACEABILITY_STATES` for requirement-to-code/test mapping.

### UPIS Governance, Signed Events & Global Sharing
- [`proposals.py`](proposals.py), [`proposal_staging.py`](proposal_staging.py), [`proposal_governance.py`](proposal_governance.py), [`proposal_integration.py`](proposal_integration.py) — `KnowledgeProposalManager`, `ALLOWED_PROPOSAL_TRANSITIONS`, `ApprovalGovernanceError`, `InvalidProposalTransitionError`, `ProposalIntegrationError`.
- [`event_security.py`](event_security.py), [`event_key_providers.py`](event_key_providers.py), [`event_signing.py`](event_signing.py), [`event_verification.py`](event_verification.py) — `EventSecurityProcessor`, `sign_event_envelope`, `EventKeyProvider` (`InMemoryKeyProvider`, `LocalFileKeyProvider`, `ExternalKmsKeyProvider`), key lifecycle (`KEY_LIFECYCLE_STATES`, `ALLOWED_KEY_TRANSITIONS`), and replay/sequence protection.
- [`global_intelligence.py`](global_intelligence.py), [`global_approvals.py`](global_approvals.py), [`global_provenance.py`](global_provenance.py), [`global_schema.py`](global_schema.py), [`global_sharing.py`](global_sharing.py) — `GlobalIntelligenceLayer`, `GlobalGovernanceError`, `PERMITTED_GLOBAL_CATEGORIES` for consent-gated cross-project pattern sharing.
- [`adapters.py`](adapters.py) & [`unigov_adapter.py`](unigov_adapter.py) — `UniWatchAdapter`, `UniVerifyAdapter`, `UniExecAdapter`, `UniBusAdapter`, and `UniGovReadOnlyAdapter`.
- [`cli.py`](cli.py), [`cli_common.py`](cli_common.py), [`cli_doctor.py`](cli_doctor.py), [`cli_proposals.py`](cli_proposals.py) — `unimemory upis` / project-intelligence CLI subcommands.
