# UF-MA-02 WP-3 P5 — Adversarial & Security Testing Report

**Directive:** `UF-MA-02-WP3-P4-P8-MASTER-EXEC-01`  
**Campaign:** `UF-MOTE-ADAPT-01`  
**Test Suite:** `tests/test_uf_ma_02_wp3_p5_adversarial_closure.py`  
**Phase Status:** `PASS` (`11 passed in 1.69s`, 0 failed, 0 skipped)

---

## 1. Adversarial Test Matrix & Observed Results

| Attack Scenario | Entry Point | Expected Outcome | Actual Observed Result |
| :--- | :--- | :--- | :--- |
| `../`, `/abs/path`, `a/../../b`, `bad\slash`, `null\x00byte` traversal | `request_environment_sync()`, `synthesize_new_skill()` | Reject (`PATH_CONFINEMENT_VIOLATION`), canonical untouched | **PASS** (5 parametrized cases) |
| Symlink pointing outside `canonical_root` | `DurablePromotionEngine._confine_skill_dir()` | Raise `LearningLifecycleError("SYMLINK_ESCAPE")` | **PASS** |
| Missing canonical `SKILL.md` | `request_environment_sync()` | Fail closed with missing-file error | **PASS** |
| `require_human_approval=True` on promotion & sync | `DurablePromotionEngine.promote_proposal()`, `request_environment_sync()` | Remain `AUTHORIZATION_PENDING` | **PASS** |
| Forged `governance_decision_id` | `promote_proposal()`, `request_environment_sync()` | Reject (`promoted=False`, `status="REJECTED"`) | **PASS** |
| Wrong `operation_id` / `skill_id` scope | `promote_proposal()` | Reject (`promoted=False`) | **PASS** |
| Revoked `governance_policy_decisions` row | `request_environment_sync()` | Reject (`status="REJECTED"`) | **PASS** |
| Forged `verification_id` in bundle | `promote_proposal()` | Reject (`EVIDENCE_BINDING_MISMATCH`) | **PASS** |
| Candidate tampered after UniVerify (TOCTOU) | `promote_proposal()` | Reject (`promoted=False`), canonical `LESSONS_LEARNED.md` unchanged | **PASS** |
| Concurrent `request_environment_sync()` via `threading.Barrier` | `request_environment_sync()` | Deterministic completion, parity intact | **PASS** |
| Canonical `SKILL.md` mutated before sync | `request_environment_sync()` | Reject (`CANONICAL_DIGEST_MISMATCH`) | **PASS** |

## 2. Carried Residual Risks (Unchanged)

- **RISK-01 (Human Principal Authentication):** Human-gated promotion and sync remain fail-closed (`AUTHORIZATION_PENDING`) until a dedicated cryptographic human-principal authentication workstream is built.
- **RISK-02 (Raw SQLite Filesystem Access):** In-process callers with direct filesystem write access to `.unigov/state.db` are outside SQLite per-table ACL enforcement.
