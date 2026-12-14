# UF-MA-02 WP-3 P4–P8 — Original Scope Recovery

**Directive:** `UF-MA-02-WP3-P4-P8-PREAUTH-01`  
**Campaign:** `UF-MOTE-ADAPT-01`  
**Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`  
**Final Recovery Verdict:** `PARTIALLY_READY`

---

## 1. Authoritative Source Inspection

Searched all `PLANNING/UF_MOTE_ADAPT_01/UF_MA_02_WP3_*.md`, `PLANNING/`, and `.unigov/state.db` (`tasks` table):
- **Recovered Authoritative Reference:** `PLANNING/UF_MOTE_ADAPT_01/UF_MA_02_WP3_P0_P1_COMPLETION_REPORT.md` (line 45):
  > `Batch 3 (P4–P8 — Compatibility, Adversarial Tests, Static Audit, Regression & Certification).`
- **Supporting Baseline References:**
  - `UF_MA_02_WP3_P2_FINAL_REPORT.md` (line 5)
  - `UF_MA_02_WP3_P3_IMPLEMENTATION_REPORT.md` (line 6)
  - `UF_MA_02_WP3_P3_SECURITY_REVIEW.md` (line 24)
  - `UF_MA_02_WP3_P3_FINAL_CERTIFICATION.md` (`P3_VERIFIED_WITH_CARRIED_CONDITIONS`)
- **UniGov DB (`.unigov/state.db`):** No individual `WP3-P4`..`WP3-P8` rows exist in `tasks`; only `UF-MA-02` (`IN_PROGRESS`).

## 2. Per-Phase Recovery Status

| Phase | Individual Charter in Historical Docs | Recovered Scope Status | Proposed Mapping from Recovered `Batch 3` Charter (Requires Founder Confirmation) |
| :--- | :--- | :--- | :--- |
| **P4** | Not individually itemized | `SCOPE_NOT_RECOVERED` (at individual phase level; grouped in `Batch 3`) | **Cross-Component Compatibility Verification:** Verify all existing callers (`uniskill`, `unigov`, `uniforge` runtime) remain compatible with P2/P3 contracts without breaking CLI/API callers. |
| **P5** | Not individually itemized | `SCOPE_NOT_RECOVERED` (at individual phase level; grouped in `Batch 3`) | **Cross-Component Adversarial & Security Testing:** Adversarial bypass, path confinement, forged decision ID, human-gate fail-closed, and TOCTOU attack tests across P2+P3 entrypoints. |
| **P6** | Not individually itemized | `SCOPE_NOT_RECOVERED` (at individual phase level; grouped in `Batch 3`) | **Static Bypass Closure Audit:** Repository-wide `rg`/AST audit proving zero unapproved direct writes to `SKILL.md` / `LESSONS_LEARNED.md` and zero background auto-sync calls remain in `src/` and `packages/`. |
| **P7** | Not individually itemized | `SCOPE_NOT_RECOVERED` (at individual phase level; grouped in `Batch 3`) | **Full Monorepo Regression Suite:** Execute complete regression across `UF-MA-01`, `UF-MA-04`, `UF-MA-02` (`WP-1`, `WP-2`, `WP-3 P2+P3`), `packages/uniskill`, `packages/unigov`, and `tests/test_skill_runtime.py`. |
| **P8** | Not individually itemized | `SCOPE_NOT_RECOVERED` (at individual phase level; grouped in `Batch 3`) | **WP-3 Final Certification & Gate Closure:** Issue consolidated WP-3 certification carrying forward MA-01 & WP-2 residual risks, preparing `WP-4` unlock review. |

## 3. P3 Prerequisite Baseline (Preserved Unchanged)

- **P3 Verdict Preserved:** `P3_VERIFIED_WITH_CARRIED_CONDITIONS` (176 passed, 0 failed, 0 skipped as reported in `UF_MA_02_WP3_P3_TEST_EVIDENCE_REPORT.md`; latest full run 178 passed including `test_repo_anatomy_ingestion.py`).
- **Carried Residual Risks:**
  1. Genuine cryptographically authenticated human-principal mechanism not yet available; human-gated actions remain `AUTHORIZATION_PENDING`.
  2. Raw in-process filesystem write access to `.unigov/state.db` remains an unresolved trust boundary.
