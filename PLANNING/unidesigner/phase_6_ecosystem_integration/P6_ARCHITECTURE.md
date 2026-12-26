# P6 Architecture & Adapter Contracts

## 1. Three-Layer Integration Model
- **Layer A (UniUiDesigner Domain):** Owns UDC v1.0, Plane-A intelligence, P2 14-layer audit, P4 Android Compose compiler, P5 visual/runtime verification.
- **Layer B (Integration Adapters — `src/uniforge/ui_designer/integrations/`):** Typed request/response translation (`contracts.py`), normalized error taxonomy (`errors.py`), capability registry (`registry.py`), idempotent dispatcher & workflow orchestrator (`orchestrator.py`), and 11 pillar adapters (`adapters/`).
- **Layer C (UniForge Ecosystem Pillars):** Existing governance, routing, memory, verification, execution, bus, monitoring, Triad, deliberation, review, and Screen Studio packages.

## 2. Canonical Contracts (`contracts.py`) & Error Taxonomy (`errors.py`)
- `IntegrationCapability` separates `available`, `operational`, and `operational_state` (`IMPLEMENTED`, `CONTRACT_TESTED`, `LIVE_OPERATIONAL`, `BLOCKED`, `UNAVAILABLE`).
- `IntegrationRequest` enforces `request_id`, `correlation_id`, optional `idempotency_key`, `contract_version`, `payload`, `provenance`, and `policy_context`.
- `IntegrationResponse` returns typed `success`, `error_code`, `retryable`, `evidence_refs`, `limitations`, and `provenance`.
- Non-retryable errors (`AUTHORIZATION_DENIED`, `POLICY_REJECTED`, `CONTRACT_INVALID`, `CAPABILITY_UNSUPPORTED`, `APPROVAL_REQUIRED`, `APPROVAL_REJECTED`, `INTEGRITY_FAILURE`) never auto-retry.
