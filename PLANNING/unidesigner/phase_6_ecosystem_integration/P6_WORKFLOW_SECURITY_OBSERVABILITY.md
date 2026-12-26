# P6 Workflow Orchestration, Security & Observability

- **Orchestrator (`src/uniforge/ui_designer/integrations/orchestrator.py`):**
  - `IntegrationOrchestrator.dispatch()` enforces idempotency caching on `idempotency_key` and never retries non-retryable errors.
  - `EcosystemWorkflowOrchestrator.execute_workflow()` enforces UniGov approval gates when `governed=True` (blocking before generation if not `APPROVED`), executes P4 compilation + P2 static audit, and runs optional ecosystem stages (`univerify`, `unibus`, `uniwatch`) while preserving generated artifacts if an optional stage fails.
  - Persists traceable JSON reports with `workflow_id`, `correlation_id`, `artifact_manifest_hash`, `approval_status`, and per-stage `WorkflowStageRecord` to `.unigov/ui_workflows/<id>.json` (or `--state-dir`).
- **CLI (`src/uniforge/ui_designer/cli.py`):**
  - `uniforge ui integrations list | inspect <pillar> | health | verify`
  - `uniforge ui workflow plan | execute | status | report`
