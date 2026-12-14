# `UF-MA-01` — Governance Approval Integrity: Forensic Implementation & Verification Report

- **Campaign:** `UF-MOTE-ADAPT-01` (Phase 1 — Core Trust & Learning Infrastructure)
- **Workstream:** `UF-MA-01` (`P0` — Governance Approval Integrity)
- **Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`
- **Feature Branch:** `feat/uf-mote-adapt-01-phase1` (branched cleanly from `master @ e28efcb`)
- **Final Status:** **`VERIFIED`**
- **UniGov Task Registry:** `UF-MA-01` -> `COMPLETED` | `UF-MA-04` -> `READY` (next gated workstream)

---

## 1. Pre-Implementation Forensic Review

### 1.1 Confirmed Defect in Baseline (`master @ e28efcb`)
1. **`src/uniforge/skill_runtime.py:21-57` (`LiveUniGovPort`):**
   - `__init__` defaulted `approver_id: str = "unigov-policy-engine"`.
   - `request_skill_approval()` only checked whether `.unigov/state.db` existed (`lines 36-43`) and whether `evidence_ids` was non-empty (`lines 44-50`), then unconditionally returned:
     ```python
     GovernanceApprovalDecision(
         approved=True,
         decision_id=f"gov-allow-{uuid.uuid4().hex[:10]}",
         approver_id=self.approver_id,  # "unigov-policy-engine"
         human_approved=True,           # SYNTHETIC HUMAN APPROVAL
         reason=f"Authorized {skill_id}@{version} -> {target_state.value}",
     )
     ```
   - **Trust Boundary Violation:** A machine policy adapter fabricated `human_approved=True` with `approver_id="unigov-policy-engine"`, bypassing genuine human authorization.
2. **`packages/uniskill/src/uniskill/contracts/lifecycle.py:64-85` (`GovernanceApprovalDecision`):**
   - Lacked distinct fields for policy authorization status vs. human approval status, approval request ID, operation binding, approver role, decision timestamp, scope, and correlation ID.
   - `is_valid()` only checked `self.approved` and `self.expires_at`; it did not reject `PENDING_APPROVAL`, `HUMAN_REJECTED`, `APPROVAL_REVOKED`, or `POLICY_REQUIRES_HUMAN_APPROVAL` with `human_approved=False`.
3. **Caller Mapping:**
   - `rg` across `src/`, `packages/`, and `tests/` confirmed `LiveUniGovPort` / `build_live_skill_lifecycle_ports` were invoked by `tests/test_skill_runtime.py` (`lines 96, 123`), while `packages/unigov/src/unigov/mcp_lifecycle.py:188-198,694-794` already implemented single-use scoped `mcp_human_approvals` for MCP task execution.
   - No persistent human approval mechanism existed for `LiveUniGovPort` / `SkillLifecycleMachine` / `SkillEvolutionEngine`.

---

## 2. Architecture & Contract Specification

### 2.1 Explicit Separation: Policy Authorization vs. Human Approval
In `packages/uniskill/src/uniskill/contracts/lifecycle.py`:
- **`PolicyAuthorizationStatus` (`StrEnum`):**
  - `POLICY_ALLOWED` — Machine policy allows the operation (when human approval is not required).
  - `POLICY_DENIED` — Machine policy denies the operation (e.g., missing DB or missing evidence).
  - `POLICY_REQUIRES_HUMAN_APPROVAL` — Machine policy requires an explicit, authentic human approval before execution/promotion.
- **`HumanApprovalStatus` (`StrEnum`):**
  - `NOT_REQUIRED` — Machine-authorized operation; `human_approved` remains strictly `False`.
  - `PENDING_APPROVAL` — Human decision requested, not yet received (fail-closed).
  - `HUMAN_APPROVED` — Authentic human decision recorded with valid actor, role, timestamp, and scope.
  - `HUMAN_REJECTED` — Explicitly rejected by human or failed actor validation.
  - `APPROVAL_EXPIRED` — Approval exceeded `expires_at`.
  - `APPROVAL_REVOKED` — Explicitly revoked via `revoke_approval()`.

### 2.2 `GovernanceApprovalDecision` Contract & Invariants
Extended backward-compatibly with:
- `policy_status`, `human_approval_status`, `approval_request_id`, `operation_id`, `approver_role`, `decision_timestamp`, `approval_scope`, `evidence_refs`, `correlation_id`, `policy_context`.
- **`is_valid(now)`:** Returns `False` if `not approved`, if `policy_status == POLICY_DENIED`, if `human_approval_status in {PENDING_APPROVAL, HUMAN_REJECTED, APPROVAL_EXPIRED, APPROVAL_REVOKED}`, if `policy_status == POLICY_REQUIRES_HUMAN_APPROVAL` without `human_approved and human_approval_status == HUMAN_APPROVED`, or if `now >= expires_at`.
- **`is_human_approval_authentic(now)`:** Requires `is_valid(now)`, `human_approved is True`, `human_approval_status == HUMAN_APPROVED`, non-empty `approver_id` not in `_MACHINE_APPROVER_IDS` (`unigov-policy-engine`, `policy-engine`, `system`, `auto`, `bot`, `agent`), non-null `decision_timestamp`, and `approval_request_id` or `decision_id`.

### 2.3 Persistent UniGov Approval Store (`packages/unigov/src/unigov/governance_approvals.py`)
- **`AUTHORIZED_HUMAN_APPROVER_ROLES`:** `{"founder", "human-operator", "security-reviewer", "release-approver", "maintainer"}`.
- **`FORBIDDEN_MACHINE_APPROVERS`:** `{"unigov-policy-engine", "policy-engine", "system", "auto", "bot", "agent", "pending-human-decision"}`.
- **Operation & Scope Binding:** Every request computes `scope_hash = sha256(f"{operation_id}|{canonical_json(scope)}")` and binds `approval_request_id` to `(operation_id, scope_json)`.
- **Fail-Closed Evaluation:** `evaluate_governance_approval()` checks `.unigov/state.db` existence, non-empty `evidence_ids`, and SQLite integrity. If `require_human_approval=True` and no decision exists, it idempotently creates a `PENDING_APPROVAL` request and returns `approved=False, human_approved=False`.

---

## 3. Implementation Report

1. **`packages/uniskill/src/uniskill/contracts/lifecycle.py`:**
   - Added `PolicyAuthorizationStatus`, `HumanApprovalStatus`, `_MACHINE_APPROVER_IDS`, extended `GovernanceApprovalDecision`, hardened `is_valid()`, and added `is_human_approval_authentic()`.
2. **`packages/unigov/src/unigov/governance_approvals.py`:**
   - Implemented `ensure_governance_approval_schema()`, `create_approval_request()`, `record_human_decision()`, `revoke_approval()`, and `evaluate_governance_approval()` backed by `.unigov/state.db` and `audit_logs`.
3. **`src/uniforge/skill_runtime.py`:**
   - Refactored `LiveUniGovPort` (`require_human_approval: bool = True`, `build_operation_id()`, `build_scope()`) to delegate to `evaluate_governance_approval()`.
   - Updated `build_live_skill_lifecycle_ports()` to pass `require_human_approval` and `policy_context`.
   - Eliminated synthetic `human_approved=True` from `unigov-policy-engine`.

---

## 4. File-Level Change Inventory

| File | Action | Purpose |
| :--- | :---: | :--- |
| `packages/uniskill/src/uniskill/contracts/lifecycle.py` | Modified | Policy vs. human status enums, extended `GovernanceApprovalDecision`, fail-closed `is_valid()`, `is_human_approval_authentic()` |
| `packages/unigov/src/unigov/governance_approvals.py` | Created | Persistent `governance_human_approvals` store, role/actor validation, scope/operation binding, audit logging |
| `src/uniforge/skill_runtime.py` | Modified | Wired `LiveUniGovPort` to `evaluate_governance_approval()`; removed synthetic `human_approved=True` |
| `tests/test_skill_runtime.py` | Modified | Added `PENDING_APPROVAL` fail-closed check, machine-policy check (`require_human_approval=False`), and genuine `record_human_decision()` live test |
| `tests/test_uf_ma_01_governance_approval.py` | Created | 10 positive, negative, and boundary tests for `UF-MA-01` |
| `PLANNING/UF_MOTE_ADAPT_01/PHASE_1_IMPLEMENTATION_PLAN.md` | Created | Phase 1 master plan (`UF-MA-01..04`) |
| `PLANNING/UF_MOTE_ADAPT_01/UF_MA_01_GOVERNANCE_APPROVAL_REPORT.md` | Created | This forensic report |

---

## 5. Schema / Migration Report

- **Table Added (`.unigov/state.db`):** `governance_human_approvals` + index `idx_gov_approvals_op_scope(operation_id, scope_hash)`.
- **Columns:** `approval_request_id TEXT PRIMARY KEY`, `operation_id TEXT NOT NULL`, `operation_type TEXT NOT NULL`, `scope_hash TEXT NOT NULL`, `scope_json TEXT NOT NULL`, `policy_status TEXT NOT NULL`, `human_status TEXT NOT NULL`, `approver_id TEXT`, `approver_role TEXT`, `reason TEXT NOT NULL DEFAULT ''`, `evidence_refs_json TEXT NOT NULL DEFAULT '[]'`, `policy_context_json TEXT NOT NULL DEFAULT '{}'`, `correlation_id TEXT NOT NULL`, `created_at TEXT NOT NULL`, `decided_at TEXT`, `expires_at TEXT`, `revoked_at TEXT`.
- **Migration Safety:** Strictly additive (`CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`); zero modifications or drops on existing `.unigov/state.db` tables; `audit_logs` uses existing table schema (`task_id`, `check_type`, `passed`, `output_snippet`, `timestamp`).

---

## 6. Unit & Integration Test Evidence

- **Command Executed:**
  ```bash
  /home/uniai/.local/venv314/bin/pytest \
    tests/test_uf_ma_01_governance_approval.py \
    tests/test_skill_runtime.py \
    packages/uniskill/tests/contracts/test_phase2_contracts.py \
    packages/uniskill/tests/contracts/test_phase6_to_8_lifecycle.py \
    packages/unigov/tests/test_u3_antigravity_mcp_lifecycle.py \
    packages/unigov/tests/test_u4_domains_a_b_c.py -v
  ```
- **Environment:** Python `3.14.10`, pytest `9.2.0`, `/home/uniai/.local/venv314/bin/python`
- **Exit Status:** `0`
- **Counts:** **`59 passed, 0 failed, 0 skipped`** in `8.84s`
- **Key Positive & Integration Cases Verified:**
  1. `test_genuine_human_approval_succeeds_and_records_audit_evidence`: Verifies `PENDING_APPROVAL` -> `record_human_decision(approver_id="shoeb-ahmad", approver_role="founder")` -> `HUMAN_APPROVED` with `is_human_approval_authentic() == True` and `GOV_HUMAN_APPROVED` persisted in `audit_logs`.
  2. `test_machine_policy_authorization_never_sets_human_approved`: Verifies `require_human_approval=False` returns `approved=True`, `policy_status=POLICY_ALLOWED`, `human_approval_status=NOT_REQUIRED`, and `human_approved=False`.
  3. `test_live_bwrap_fails_closed_and_full_ecosystem_ports_pass_with_backend` (`tests/test_skill_runtime.py`): Verifies end-to-end 4-pillar `execute_governed_skill_lifecycle()` fails closed when human approval is missing (`PENDING_APPROVAL`), fails closed on unconfigured `bwrap` for machine-only execution, and succeeds end-to-end when genuine human approval + `_VerifiedTestBackend` are present.

---

## 7. Negative-Path Test Evidence

All 8 negative-path invariants verified in `tests/test_uf_ma_01_governance_approval.py`:
1. `test_missing_human_approval_fails_closed_as_pending`: Missing approval creates `PENDING_APPROVAL`, returns `approved=False, human_approved=False`.
2. `test_machine_actor_cannot_issue_human_approval`: Rejects `unigov-policy-engine`, `system`, `auto`, and `""` with `GovernanceApprovalError`.
3. `test_unauthorized_role_rejected`: Rejects role `"guest"` with `GovernanceApprovalError`.
4. `test_approval_for_other_operation_or_scope_rejected`: Rejects mismatched `operation_id` and tampered `expected_scope`.
5. `test_human_rejection_blocks_lifecycle_promotion`: `approved=False` records `HUMAN_REJECTED`, and `SkillLifecycleMachine.transition(GOVERNANCE_APPROVED)` raises `ValueError`.
6. `test_expired_and_revoked_approvals_are_rejected`: Past `expires_at` returns `APPROVAL_EXPIRED`; `revoke_approval()` returns `APPROVAL_REVOKED`.
7. `test_synthetic_policy_decision_cannot_pass_human_required_invariant`: `POLICY_REQUIRES_HUMAN_APPROVAL` with `PENDING_APPROVAL` fails `is_valid()` even if `approved=True` is forced on the model.
8. `test_backend_unavailable_fails_closed`: Missing `.unigov/state.db` returns `approved=False, human_approved=False, is_valid() == False`.

---

## 8. Security & Governance Review

| Invariant (Directive §3.4) | Enforcement Mechanism | Verified |
| :--- | :--- | :---: |
| 1. Policy auth cannot set `human_approved=True` | `evaluate_governance_approval(..., require_human_approval=False)` hardcodes `human_approved=False` | Yes |
| 2. Missing human approval stays pending | `evaluate_governance_approval(..., require_human_approval=True)` creates/returns `PENDING_APPROVAL` | Yes |
| 3. Denied decision cannot become approved | `is_valid()` & `evaluate_governance_approval()` fail closed on `HUMAN_REJECTED` / `POLICY_DENIED` | Yes |
| 4. Bound to requested operation & scope | `scope_hash = sha256(operation_id + canonical_json(scope))` + `operation_id` check | Yes |
| 5. Cross-operation approval rejected | `record_human_decision()` raises `GovernanceApprovalError` on `operation_id` mismatch | Yes |
| 6. Expired/revoked cannot authorize | Explicit `expires_at` & `APPROVAL_REVOKED` checks in both store and `is_valid()` | Yes |
| 7. Unauthorized actors rejected | `FORBIDDEN_MACHINE_APPROVERS` + `AUTHORIZED_HUMAN_APPROVER_ROLES` enforcement | Yes |
| 8. Auditable evidence | Every request, approval, rejection, and revocation writes to `audit_logs` | Yes |
| 9. Infrastructure failure fails closed | `sqlite3.Error` / missing `state.db` returns `approved=False` | Yes |
| 10. Non-human machine ops preserved | `require_human_approval=False` preserves `POLICY_ALLOWED` (`human_approved=False`) | Yes |

---

## 9. Backward-Compatibility Report

- Existing `uniskill` contract suites (`test_phase2_contracts.py` — 5 tests, `test_phase6_to_8_lifecycle.py` — 3 tests) and existing `unigov` MCP suites (`test_u3_antigravity_mcp_lifecycle.py` — 3 tests, `test_u4_domains_a_b_c.py` — 37 tests) all passed **unmodified**.
- `GovernanceApprovalDecision` preserves all original field names and types; new fields have backward-compatible defaults.
- `build_live_skill_lifecycle_ports(project_root, ...)` preserves its existing signature while adding optional `require_human_approval` and `policy_context` kwargs.

---

## 10. Rollback & Recovery Instructions

If `UF-MA-01` must be reverted:
1. Restore modified tracked files on the feature branch:
   ```bash
   git checkout master -- packages/uniskill/src/uniskill/contracts/lifecycle.py src/uniforge/skill_runtime.py tests/test_skill_runtime.py
   ```
2. Remove `packages/unigov/src/unigov/governance_approvals.py` and `tests/test_uf_ma_01_governance_approval.py`.
3. Optionally drop `governance_human_approvals` in `.unigov/state.db` (non-destructive to core `tasks` / `audit_logs` tables).

---

## 11. Known Limitations

- **`UF-MA-01` Scope Boundary:** `LiveUniGovPort` is now trustworthy, and `SkillLifecycleMachine` / `execute_governed_skill_lifecycle()` honor it, **but** the live `unigov/executor.py:1505` (`verify_and_unlock`) and `uniskill/cli.py:277` (`uniskill learn`) paths still call `distill_lesson_into_skill()` directly, and `LiveUniVerifyPort` still checks stdout only. Those remain scheduled for `UF-MA-04` (Gate B) and `UF-MA-02` (Gate C).

---

## 12. Final Verification Verdict

- **Verdict:** **`VERIFIED`**
- **Basis:** Synthetic `human_approved=True` removed from `LiveUniGovPort`, genuine `.unigov/state.db`-backed human approval store implemented and audit-logged, and `59/59` unit, negative-path, contract, and live integration tests passed (`exit 0`, `0` skipped).
- **Gate Decision:** **Gate A PASSED** — `UF-MA-04` (`Artifact-Bound Verification`) is `READY` upon Founder go-ahead.
