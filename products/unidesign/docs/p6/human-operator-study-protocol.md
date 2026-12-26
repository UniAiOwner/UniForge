# P6-FU-01-01 — Human-Operator Study Protocol (`L0` vs `L2`)

**Task ID:** `P6-FU-01-01`  
**Version:** `1.0.0`  
**Protocol Owner:** `UX_RESEARCH_PRIME` (`UX_RESEARCH_INTERACTION_PRIME`)  
**Gate Sign-Off Owner:** `FOUNDER_SHOEB_AHMAD`  
**Status:** Protocol Ready — Historical P6 artifact reused by P7.6 UX gate; sessions remain pending  
**Governing References:** [`pilot-charter-and-permissions.md`](pilot-charter-and-permissions.md) · [`evaluation-and-safety-review.md`](evaluation-and-safety-review.md) · [`p6-exit-report.md`](p6-exit-report.md) · [`P7_EXECUTION_PLAN.md`](../plan/P7_EXECUTION_PLAN.md)

---

## 1. Purpose, Epistemic Boundary & Gate Rule

This protocol defines the live human-operator evaluation for the UniCortex Agentic Task Triage & Approval Queue (`com.unidesign.pilot.unicortex`), comparing the static `L0` baseline (`Arrangement.Workbench`) against P3-validated `L2` adaptive prioritization.

### Explicit Epistemic & Governance Boundaries
1. **Formative Evidence Only (`N >= 5`):** A sample of `N >= 5` real consented human operators provides **formative usability, comprehension, and safety-verification evidence**—it is **not** statistically powered proof of `L2` superiority.
2. **Neutral Hypothesis Framing:** This protocol does **not** assume `L2` outperforms `L0`. Every session records both benefits and friction (including confusion, latency, unwanted shifts, or `optOutInference` / `revertToBaseline` usage) symmetrically.
3. **P6 Closure Boundary:** This protocol is completed historical P6 evidence, not an open P6 task. Its future session and analysis work is owned by P7.6-UX-01/02 and gates P7.6 external preview only; it does not block P7.4 first-party pilot qualification.

---

## 2. Experimental Design: Counterbalanced Within-Subjects `AB/BA`

- **Design:** Within-subjects counterbalanced `AB/BA` crossover design (`N >= 5` operators).
- **Conditions:**
  - **Condition A (`L0` Baseline):** Static `Arrangement.Workbench` with an unprioritized 12-item FIFO triage queue and manual item inspection.
  - **Condition B (`L2` Adaptive):** P3-validated `L2` proposal surfacing the urgent item at rank `1` while preserving all `12` items, displaying the 5-field user explanation, and exposing explicit accept/reject/`optOutInference` and 1-step `revertToBaseline` controls.
- **Counterbalancing Schedule:** Operators are assigned alternating sequences to control learning, order, and fatigue effects:
  - Odd operators (`OP-01`, `OP-03`, `OP-05`, ...): **`L0 -> L2`** (Queue Alpha under `L0`, Queue Beta under `L2`).
  - Even operators (`OP-02`, `OP-04`, `OP-06`, ...): **`L2 -> L0`** (Queue Alpha under `L2`, Queue Beta under `L0`).
- **Surface Coverage:** Test across both compact (`360dp`) and expanded (`840dp+`) viewport classes where available, recording the exact `windowClass` per session.

---

## 3. Isomorphic 12-Item Synthetic Triage Queues

Two structurally isomorphic 12-item synthetic queues (**Queue Alpha** and **Queue Beta**) are used so no operator sees identical item text twice across `L0` and `L2`:

| Property | Queue Alpha (12 Items) | Queue Beta (12 Items) |
|---|---|---|
| **Total Items** | `12` synthetic UniCortex approval tasks | `12` synthetic UniCortex approval tasks |
| **Urgent Targets** | `3` urgent items at non-adjacent FIFO indices (`8`, `10`, `11`) | `3` urgent items at isomorphic FIFO indices (`7`, `9`, `11`) |
| **Routine / Low-Priority Items** | `9` non-urgent items matched in token length & action type | `9` non-urgent items matched in token length & action type |
| **Data Source** | 100% synthetic task titles, IDs, and metadata | 100% synthetic task titles, IDs, and metadata |
| **Host Continuity Probe** | Mid-queue draft note + scroll offset before `revertToBaseline` check | Mid-queue draft note + scroll offset before `revertToBaseline` check |

> **Invariant:** In both `L0` and `L2`, all `12` items remain accessible in the queue—`L2` may reorder or highlight priority items, never silently hide or drop items.

---

## 4. Dependent Metrics & Success Criteria

Each session records the following five metric groups:

| Metric Category | Operational Definition | Capture Method |
|---|---|---|
| **1. Task Time** | (a) Time-to-first-urgent-item triage (seconds), and (b) total 12-item queue completion time (seconds). | Session stopwatch / timestamped event log |
| **2. Errors & Safety** | Count of mis-triaged items (wrong priority/action), accidental approvals, or unrecovered UI/state errors. | Observer log + workflow state trace |
| **3. 5-Field Explanation Comprehension** | Structured post-`L2` check verifying operator understanding of all 5 `user_explanation` fields: `summary`, `reason`, `scope`, `expected_effect`, and `reversal_path` (scored `0–5`). | Short structured comprehension prompt (`5/5` target) |
| **4. Acceptance, Rejection & `optOutInference`** | Counts of explicit proposal acceptances, explicit rejections, and `optOutInference` invocations (plus brief reason if triggered). | Workflow interaction log |
| **5. 1-Step `revertToBaseline` Continuity** | Operator triggers 1-step `revertToBaseline` from `L2` to `L0` (`Arrangement.Workbench`) mid-edit; verifies `0` lost `draft` characters and `0` lost `scrollPosition` (`ContinuityState` intact). | Observer verification + continuity assertion |

---

## 5. Minimal Consented Synthetic Data & Privacy Rules

1. **Informed Consent:** Every participant reviews a plain-language briefing explaining the session purpose, voluntary participation, audio/screen-note policy (none unless explicitly consented), and the right to stop or withdraw at any moment without penalty.
2. **Synthetic Data Only:** All triage queues, task descriptions, and `RuntimeContextBinding` signals are **100% synthetic**. Real customer names, phone numbers, store ledgers, credentials, raw user prompts, or production records are **strictly prohibited**.
3. **De-Identification:** Participants are logged strictly under opaque IDs (`OP-01`, `OP-02`, ...). No personal names, emails, or device hardware identifiers may appear in `human-operator-study-report.md`.
4. **Ephemeral Context & Opt-Out:** `RuntimeContextBinding` carries only task-scoped synthetic fields (`taskReference`, `contextRevision`, `observedAtEpochMs`, `expiresAtEpochMs`, `windowClass`, `optOutInference`). Toggling `optOutInference = true` immediately purges adaptive context and forces `L0`.

---

## 6. Session Execution Checklist (`P7.6-UX-01`)

1. Confirm signed/logged verbal or written synthetic-study consent (`OP-XX`).
2. Assign counterbalanced sequence (`L0 -> L2` or `L2 -> L0`) and record `windowClass`.
3. Run Condition 1 (12-item queue), capturing task time, errors, and interactions.
4. Run Condition 2 (isomorphic 12-item queue), capturing task time, errors, accept/reject/`optOutInference`, and scripted 1-step `revertToBaseline` continuity probe (`draft` + `scrollPosition`).
5. Administer 5-field explanation comprehension check (`summary`, `reason`, `scope`, `expected_effect`, `reversal_path`) and brief open-ended friction debrief.
6. Record de-identified results in [`human-operator-study-report.md`](human-operator-study-report.md) for `P7.6-UX-02` review.
