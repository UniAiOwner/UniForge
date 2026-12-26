# `ui_designer.integrations`

P6 UniForge Ecosystem Integration layer: canonical cross-pillar contracts, normalized error taxonomy, adapter capability registry, and governed workflow orchestration with durable SQLite idempotency. See [`adapters`](adapters/README.md) for the 11 concrete pillar adapters.

## Modules & Key Symbols

- [`__init__.py`](__init__.py): `build_default_integration_registry(project_registry=None)` — instantiates and registers all 11 adapters (`UniGovAdapter`, `UniSkillAdapter`, `UniMemoryAdapter`, `UniVerifyAdapter`, `UniExecAdapter`, `UniBusAdapter`, `UniWatchAdapter`, `SovereignTriadAdapter`, `DeliberationAdapter`, `UniReviewAdapter`, `ScreenStudioAdapter`).
- [`contracts.py`](contracts.py): `PillarOperationalState` (`IMPLEMENTED`, `CONTRACT_TESTED`, `LIVE_OPERATIONAL`, `BLOCKED`, `UNAVAILABLE`), `IntegrationCapability`, `IntegrationRequest`, `IntegrationResponse`, `WorkflowStageStatus`, `WorkflowStageRecord`, `WorkflowExecutionReport`, and `PillarAdapter` protocol.
- [`errors.py`](errors.py): `IntegrationErrorCode` (`ADAPTER_UNAVAILABLE`, `CAPABILITY_UNSUPPORTED`, `AUTHORIZATION_DENIED`, `POLICY_REJECTED`, `CONTRACT_INVALID`, `TARGET_UNAVAILABLE`, `EXECUTION_FAILED`, `VERIFICATION_FAILED`, `APPROVAL_REQUIRED`, `APPROVAL_REJECTED`, `TIMEOUT`, `RATE_LIMITED`, `INTEGRITY_FAILURE`, `INTERNAL_ERROR`) and `is_retryable_error()`.
- [`registry.py`](registry.py): `IntegrationRegistry` — separates adapter implementation from live target operability.
- [`orchestrator.py`](orchestrator.py): `IntegrationOrchestrator` (with optional `idempotency_db_path` SQLite table `integration_idempotency`) and `EcosystemWorkflowOrchestrator`.

## Invariants & Limitations

- **Fail-Closed Non-Retryable Errors**: `is_retryable_error()` marks `AUTHORIZATION_DENIED`, `POLICY_REJECTED`, `CONTRACT_INVALID`, `CAPABILITY_UNSUPPORTED`, `APPROVAL_REQUIRED`, `APPROVAL_REJECTED`, and `INTEGRITY_FAILURE` as non-retryable.
- **Operability Honesty**: An adapter being `IMPLEMENTED` in `ui_designer` does not imply `LIVE_OPERATIONAL`; target pillars that are not installed/running in the host environment report `UNAVAILABLE` or `BLOCKED`.
