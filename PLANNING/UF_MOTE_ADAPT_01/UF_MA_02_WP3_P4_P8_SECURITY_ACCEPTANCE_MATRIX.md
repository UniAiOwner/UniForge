# UF-MA-02 WP-3 P4–P8 — Security Acceptance Matrix

**Directive:** `UF-MA-02-WP3-P4-P8-PREAUTH-01`

---

## 1. Security Acceptance Criteria for P4–P8

| ID | Security Requirement | Verification Method | Target Phase |
| :--- | :--- | :--- | :--- |
| **SEC-P4-01** | Compatibility shims never re-introduce implicit write or auto-sync defaults | Code inspection + compatibility tests | P4 |
| **SEC-P5-01** | Human-gated promotions and syncs remain fail-closed (`AUTHORIZATION_PENDING`) | Adversarial test with `require_human_approval=True` | P5 |
| **SEC-P5-02** | Symlink/path traversal and forged `decision_id` / `verification_id` rejected | Adversarial test suite | P5 |
| **SEC-P6-01** | Zero unapproved direct writes to canonical `SKILL.md` / `LESSONS_LEARNED.md` | Static `rg` + AST scan across `src/` and `packages/` | P6 |
| **SEC-P6-02** | Zero background auto-sync calls in `sentinel.py` and `unigov/cli.py` | Static `rg` + runtime test | P6 |
| **SEC-P8-01** | Carried residual risks (MA-01 human auth, WP-2 raw SQLite access) explicitly disclosed | Certification report check | P8 |

## 2. Residual Risks Carried Forward (Do Not Mark Resolved)

1. **Human Principal Authentication:** Absent until a dedicated cryptographic human-principal authentication workstream is authorized.
2. **Raw In-Process SQLite Access:** In-process callers with direct filesystem write access to `.unigov/state.db` remain outside SQLite per-table ACLs.
