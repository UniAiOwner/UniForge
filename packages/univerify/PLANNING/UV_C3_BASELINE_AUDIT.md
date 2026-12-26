# UV-C3 Baseline Audit Report (`UV-C3.1`)

**Campaign:** `UV-C3 — UniGov Default Verification Activation`  
**Phase:** `Phase 1 — UniGov Forensic Integration Audit`  
**Date:** `2026-12-09`  
**Branch / HEAD:** `feature/univerify-2.0` (`b0c6880c5ee291ebe4d780863a3635d4d6a6a7c2`)  

## 1. Current Call Graph & Reachability (`VERIFIED`)
1. **CLI / Executor Entry (`packages/unigov/src/unigov/executor.py`):**
   - `unigov verify` (`cli.py:510`) -> `verify_and_unlock(..., use_univerify=None)` (`executor.py:1058`).
   - Currently `use_univerify` defaults to `None` -> `False` unless `UNIGOV_USE_UNIVERIFY=1` or `--use-univerify` is passed.
   - Therefore, **by default**, `verify_and_unlock` calls legacy `_run_verify_in_sandbox` (`executor.py:866`) instead of `UniGovVerificationAdapter`.
2. **MCP Lifecycle Entry (`packages/unigov/src/unigov/mcp_lifecycle.py`):**
   - `submit_evidence_and_verify(..., verify_fn=None)` (`mcp_lifecycle.py:938`) checks `if verify_fn is not None:` (`1038`), and when `verify_fn is None` falls back to legacy `_run_verify_in_sandbox` (`1045`).
3. **Adapter & Integrations (`packages/univerify/src/univerify/integrations/`):**
   - `UniGovVerificationAdapter` (`unigov_adapter.py:19`) exposes `verify_task_workspace` and `as_verify_fn`, wrapping `TestRunner.run_command` / `Gatekeeper`.
   - `UniBusLifecyclePublisher` (`unibus_publisher.py:15`) publishes `univerify.gate.started`, `univerify.gate.completed`, and `univerify.gate.{passed,failed,incomplete}` with optional HMAC signing (`unibus.uds.sign_ipc_payload`).
   - `UniWatchReverificationAdapter` (`uniwatch_adapter.py:15`) tracks verified artifact SHA-256 digests and seen nonces, invalidating stale evidence on digest change.

## 2. Identified Gaps
1. **Default Route Gap:** Neither `verify_and_unlock` nor `submit_evidence_and_verify` routes through `UniGovVerificationAdapter` by default.
2. **Contract & Authority Gap:** No formal `VerificationRequest` / `VerificationResponse` binding `request_id`, `artifact_digest`, `verifier="univerify"`, `decision` (`PASS|FAIL|INCOMPLETE|INVALID`), and `governance_action` (`ALLOW|DENY|HOLD|ESCALATE`) exists in the default executor path.
3. **Lifecycle & Invalidation Gap:** `UniBusLifecyclePublisher` and `UniWatchReverificationAdapter` are not wired into `UniGovVerificationAdapter`'s default governance flow.
4. **Legacy Test Coupling:** `test_ug002_verification_evidence.py`, `test_ug003_sandbox_verification.py`, and `test_u4_domains_d_e_f_g.py` patch `unigov.executor._run_verify_in_sandbox`.
