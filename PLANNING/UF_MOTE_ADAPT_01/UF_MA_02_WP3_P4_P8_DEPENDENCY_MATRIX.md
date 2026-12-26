# UF-MA-02 WP-3 P4–P8 — Dependency Matrix

**Directive:** `UF-MA-02-WP3-P4-P8-PREAUTH-01`  
**Status:** `PARTIALLY_READY` (Pending Founder confirmation of `Batch 3` -> `P4–P8` mapping)

---

## 1. Phase Dependency & Execution Order

| Phase | Depends On | Can Run in Parallel With | Blocks | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **P4** (Compatibility) | `WP-3 P3` (`P3_VERIFIED_WITH_CARRIED_CONDITIONS`) | `P6` (read-only static audit) | `P7`, `P8` | Compatibility shims/fixes (if any) must land before final regression (`P7`) and certification (`P8`). |
| **P5** (Adversarial Tests) | `WP-3 P3`, `P4` | `P6` | `P7`, `P8` | Adversarial tests validate the final P4-compatible interfaces. |
| **P6** (Static Bypass Audit) | `WP-3 P3` | `P4`, `P5` (must re-verify after any P4/P5 fix) | `P8` | Static scan is read-only, but final scan must run after last code edit. |
| **P7** (Full Regression) | `P4`, `P5`, `P6` | None | `P8` | Final regression must execute after all P4–P6 changes and static audit pass. |
| **P8** (WP-3 Certification) | `P4`, `P5`, `P6`, `P7` | None | `WP-4` (`LOCKED`), `UF-MA-03` (`BLOCKED`) | WP-3 cannot certify until P4–P7 gates all pass with fresh evidence. |

## 2. Downstream Locking Invariant

- `WP-4` remains **LOCKED** until `P8` certifies `WP-3`.
- `UF-MA-03` remains **BLOCKED** until `WP-4` accepts `UF-MA-02`.
