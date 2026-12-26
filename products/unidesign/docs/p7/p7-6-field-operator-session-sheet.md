# P7.6 Field Operator Session Sheet (`L0` vs `L2`)

**Gate:** `P7.6-UX-01` (Session Execution) -> `P7.6-UX-02` (Sign-Off) | **Sample:** `N >= 5` (`OP-01`..`OP-05`, formative evidence only)  
**Aligned With:** [`docs/p6/human-operator-study-report.md`](../p6/human-operator-study-report.md) | **Status:** `READY FOR FIELD SESSIONS (NOT SIGNED OFF)`

---

## 1. Pre-Session Consent & Setup Reminder (Mandatory)
- **Verbal & Written Consent:** Confirm operator understands session is voluntary, de-identified (`OP-01`..`OP-05`), and may pause or withdraw at any time without penalty. Record consent before starting timer.
- **No-Coercion & L0 Baseline:** Remind operator that `L0` always works without AI/network, `L2` suggestions are optional, and `optOutInference` / `revertToBaseline` are always 1 tap away.
- **Device & Viewport:** Record `windowClass` (`Compact 360dp` or `Expanded 840dp+`) and queue order (`Alpha / Beta` across `C1 / C2`).

---

## 2. `AB/BA` Counterbalanced Session Checklist (`OP-01`..`OP-05`)

| Operator | Sequence (`AB/BA`) | Queues (`C1 / C2`) | Viewport (`windowClass`) | Consent (`Verbal + Written`) | `L0` Done | `L2` Done | Date |
|---|---|---|---|---|---|---|---|
| `OP-01` | `L0 -> L2` | `[Alpha / Beta]` | `[360dp / 840dp+]` | `[ ] Yes` | `[ ]` | `[ ]` | `____-__-__` |
| `OP-02` | `L2 -> L0` | `[Alpha / Beta]` | `[360dp / 840dp+]` | `[ ] Yes` | `[ ]` | `[ ]` | `____-__-__` |
| `OP-03` | `L0 -> L2` | `[Alpha / Beta]` | `[360dp / 840dp+]` | `[ ] Yes` | `[ ]` | `[ ]` | `____-__-__` |
| `OP-04` | `L2 -> L0` | `[Alpha / Beta]` | `[360dp / 840dp+]` | `[ ] Yes` | `[ ]` | `[ ]` | `____-__-__` |
| `OP-05` | `L0 -> L2` | `[Alpha / Beta]` | `[360dp / 840dp+]` | `[ ] Yes` | `[ ]` | `[ ]` | `____-__-__` |

---

## 3. Per-Session Timing, Errors & Control Actions

| Operator | `L0` 1st-Urgent (s) | `L0` Total (s) | `L0` Errors | `L2` 1st-Urgent (s) | `L2` Total (s) | `L2` Errors | `L2` Accept / Reject / `optOutInference` |
|---|---|---|---|---|---|---|---|
| `OP-01` | `____` | `____` | `__` | `____` | `____` | `__` | `__ / __ / __` |
| `OP-02` | `____` | `____` | `__` | `____` | `____` | `__` | `__ / __ / __` |
| `OP-03` | `____` | `____` | `__` | `____` | `____` | `__` | `__ / __ / __` |
| `OP-04` | `____` | `____` | `__` | `____` | `____` | `__` | `__ / __ / __` |
| `OP-05` | `____` | `____` | `__` | `____` | `____` | `__` | `__ / __ / __` |

---

## 4. 5-Field Explanation Comprehension & 1-Step `revertToBaseline` Check
Ask operator to paraphrase each of the 5 explanation fields in their own words (`1 = Clear`, `0 = Unclear`), then trigger 1-step `revertToBaseline` and verify state continuity:

| Operator | `summary` | `reason` | `scope` | `expected_effect` | `reversal_path` | Score (`/5`) | 1-Step `revertToBaseline` OK | `draft` & `scrollPosition` Preserved |
|---|---|---|---|---|---|---|---|---|
| `OP-01` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `__/5` | `[ ] Pass  [ ] Fail` | `[ ] Yes  [ ] No` |
| `OP-02` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `__/5` | `[ ] Pass  [ ] Fail` | `[ ] Yes  [ ] No` |
| `OP-03` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `__/5` | `[ ] Pass  [ ] Fail` | `[ ] Yes  [ ] No` |
| `OP-04` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `__/5` | `[ ] Pass  [ ] Fail` | `[ ] Yes  [ ] No` |
| `OP-05` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `[ ]` | `__/5` | `[ ] Pass  [ ] Fail` | `[ ] Yes  [ ] No` |

---

## 5. Quick Friction & Safety Notes (Per Session)
- **Confusion / Friction (`L0` vs `L2`):** `____________________________________________________`
- **`optOutInference` / Reversibility Notes:** `____________________________________________________`
- **Transfer Reminder:** Transcribe completed rows into [`docs/p6/human-operator-study-report.md`](../p6/human-operator-study-report.md) for `P7.6-UX-02` review (`UX_RESEARCH_PRIME` + `FOUNDER_SHOEB_AHMAD`).
