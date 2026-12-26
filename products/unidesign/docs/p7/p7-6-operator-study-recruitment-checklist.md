# P7.6 Human-Operator Study Recruitment & Scheduling Checklist (`P7.6-UX-01` Prep)

> **STATUS: SCHEDULING & PREPARATION CHECKLIST ONLY — STUDY NOT STARTED**  
> **GOVERNANCE BOUNDARY:** This checklist prepares `P7.6` (`P7.6-UX-01`) operator recruitment, counterbalanced scheduling, and pre-session environment verification **only**. It does **not** record completed human sessions, does **not** satisfy `P7.6-UX-01` or `P7.6-UX-02`, does **not** unblock `P7.6-01` external preview, and does **not** reopen closed `P6` scope.

**Protocol Reference:** [`human-operator-study-protocol.md`](../p6/human-operator-study-protocol.md) (`P6-FU-01-01`)  
**Report Template Reference:** [`human-operator-study-report.md`](../p6/human-operator-study-report.md) (`P7.6-UX-01` / `P7.6-UX-02`)  
**Gate References:** [`external-preview-readiness-spec.md`](external-preview-readiness-spec.md) · [`gate-execution-register.md`](gate-execution-register.md)  
**UX Review Owner:** `UX_RESEARCH_PRIME` (`UX_RESEARCH_INTERACTION_PRIME`)  
**Gate Sign-Off Owner:** `FOUNDER_SHOEB_AHMAD`

---

## 1. Target Sample & Crossover Balance

- **Minimum Sample:** `N >= 5` consented real human operators (formative usability, comprehension, and safety-verification evidence only; not statistically powered proof of `L2` superiority).
- **Recommended Target:** **`N = 6`** consented real human operators to achieve a balanced **`3:3`** `AB/BA` crossover (`3` operators in `L0 -> L2`, `3` operators in `L2 -> L0`).
- **Minimum Fallback (`N = 5`):** Permitted if scheduling constraints prevent a 6th session; yields a **`3:2`** split (`3` in `L0 -> L2`, `2` in `L2 -> L0`), which must be explicitly documented in [`human-operator-study-report.md`](../p6/human-operator-study-report.md) as an asymmetric crossover note.

---

## 2. Operator Eligibility & Exclusion Criteria

### Eligibility Criteria (All Required)
- [ ] **Real Human Operator:** Live human participant performing the triage workflow end-to-end (no automated scripts, synthetic agents, or simulated runs).
- [ ] **Non-Author Reviewer Preferred:** Prioritise operators who did **not** author the `L2` prioritization rules, `user_explanation` copy, or `Arrangement.Workbench` UI so comprehension and friction findings remain unbiased.
- [ ] **Role / Domain Familiarity:** Comfortable reading task-approval queues and operating standard compact (`360dp`) or expanded (`840dp+`) UI layouts.
- [ ] **Informed Consent Before Session:** Participant has reviewed the plain-language study briefing (purpose, voluntary participation, screen/note policy, right to stop or withdraw at any time without penalty) and provided explicit verbal or written consent logged against their opaque `OP-XX` ID prior to Condition 1.

### Exclusion Criteria (Disqualifies Participation)
- [ ] **Refused or Unverified Consent:** Any candidate who declines or has not completed pre-session consent verification.
- [ ] **Use of Live / Production Data:** Any session attempting to run on real customer names, phone numbers, store ledgers, credentials, or production records (strictly synthetic 12-item queues only).
- [ ] **Protocol Contamination:** Prior exposure to the exact synthetic Queue Alpha / Queue Beta answer key or urgent-item indices (`8, 10, 11` in Alpha; `7, 9, 11` in Beta) before the timed session.

---

## 3. Counterbalanced Scheduling Matrix (`OP-01` .. `OP-06`)

Per [`human-operator-study-protocol.md`](../p6/human-operator-study-protocol.md) Section 2, odd-numbered operators run `L0 -> L2` and even-numbered operators run `L2 -> L0`, with Queue Alpha always assigned to Condition 1 (`L0` for odd, `L2` for even) and Queue Beta to Condition 2 (`L2` for odd, `L0` for even). Target coverage across both `Compact (360dp)` and `Expanded (840dp+)` `windowClass` layouts.

| Participant ID | Sequence (`AB/BA`) | Condition 1 (Queue) | Condition 2 (Queue) | Target `windowClass` | Consent Verified | Scheduled Slot | Status |
|---|---|---|---|---|---|---|---|
| `OP-01` | `L0 -> L2` | `L0` (Queue Alpha, 12 items) | `L2` (Queue Beta, 12 items) | `Compact (360dp)` | `[ ]` | `[YYYY-MM-DD HH:MM]` | `PENDING` |
| `OP-02` | `L2 -> L0` | `L2` (Queue Alpha, 12 items) | `L0` (Queue Beta, 12 items) | `Expanded (840dp+)` | `[ ]` | `[YYYY-MM-DD HH:MM]` | `PENDING` |
| `OP-03` | `L0 -> L2` | `L0` (Queue Alpha, 12 items) | `L2` (Queue Beta, 12 items) | `Expanded (840dp+)` | `[ ]` | `[YYYY-MM-DD HH:MM]` | `PENDING` |
| `OP-04` | `L2 -> L0` | `L2` (Queue Alpha, 12 items) | `L0` (Queue Beta, 12 items) | `Compact (360dp)` | `[ ]` | `[YYYY-MM-DD HH:MM]` | `PENDING` |
| `OP-05` | `L0 -> L2` | `L0` (Queue Alpha, 12 items) | `L2` (Queue Beta, 12 items) | `Compact (360dp)` | `[ ]` | `[YYYY-MM-DD HH:MM]` | `PENDING` |
| `OP-06` *(Recommended)* | `L2 -> L0` | `L2` (Queue Alpha, 12 items) | `L0` (Queue Beta, 12 items) | `Expanded (840dp+)` | `[ ]` | `[YYYY-MM-DD HH:MM]` | `PENDING` |

- **Balance Check:**
  - `OP-01`..`OP-06` completed -> **`3:3`** (`L0 -> L2` : `L2 -> L0`), `3` Compact / `3` Expanded.
  - `OP-01`..`OP-05` completed (minimum threshold) -> **`3:2`** (`L0 -> L2` : `L2 -> L0`), document asymmetry in [`human-operator-study-report.md`](../p6/human-operator-study-report.md).

---

## 4. Pre-Session Setup Checklist

Complete every item before starting the stopwatch for any `OP-XX` session:

### A. Synthetic Data & Privacy Hygiene
- [ ] **Synthetic 12-Item Queues Loaded:** Verify Queue Alpha (`12` items, urgent targets at FIFO indices `8, 10, 11`) and Queue Beta (`12` items, urgent targets at FIFO indices `7, 9, 11`) are loaded with 100% synthetic titles, IDs, and `RuntimeContextBinding` metadata.
- [ ] **Zero PII Confirmation:** Confirm zero real customer names, phone numbers, emails, store ledgers, credentials, or raw production prompts exist anywhere in the test build or observer notes.
- [ ] **Opaque ID Mapping:** Assign and record only the opaque participant ID (`OP-01` .. `OP-06`); never write participant names, emails, or device hardware identifiers into [`human-operator-study-report.md`](../p6/human-operator-study-report.md).
- [ ] **All 12 Items Accessible Invariant:** Confirm `L2` surfaces the urgent item at rank `1` while keeping all `12` items accessible (zero silent hiding or dropping).

### B. Instrumentation & Capture Sheets
- [ ] **Stopwatch / Timing Sheet Ready:** Prepared to capture (a) time-to-first-urgent-item triage (seconds) and (b) total 12-item queue completion time (seconds) for both `L0` and `L2`.
- [ ] **Error & Interaction Log Ready:** Observer sheet ready to log mis-triaged items, accidental approvals, UI/state errors, and explicit `L2` `accept` / `reject` / `optOutInference` counts (plus brief reason if `optOutInference` is triggered).
- [ ] **Viewport (`windowClass`) Recorded:** Exact test viewport (`Compact 360dp` or `Expanded 840dp+`) verified and noted before Condition 1 begins.

### C. Post-`L2` Comprehension & Continuity Probes
- [ ] **5-Field Explanation Comprehension Prompt Prepared:** Structured post-`L2` check ready to score `0–5` (`5/5` target) across all five `user_explanation` fields:
  1. `summary`
  2. `reason`
  3. `scope`
  4. `expected_effect`
  5. `reversal_path`
- [ ] **1-Step `revertToBaseline` Continuity Probe Ready:** Mid-queue `draft` note + non-zero `scrollPosition` probe staged so the operator triggers 1-step `revertToBaseline` from `L2` back to `L0` (`Arrangement.Workbench`), and the observer can verify `0` lost `draft` characters and `0` lost `scrollPosition` (`ContinuityState` intact).
- [ ] **Neutral Debrief Script Ready:** Open-ended prompt prepared to record both benefits and friction symmetrically (confusion, latency, unwanted shifts, or `optOutInference` / `revertToBaseline` feedback).

---

## 5. Non-Completion & Gate Boundary Reminder

- **Scheduling Only:** Completing this recruitment and scheduling checklist prepares `P7.6-UX-01` execution **only**.
- **No Premature Sign-Off:** `P7.6-UX-01` remains incomplete until `N >= 5` real consented human-operator sessions are executed and logged in [`human-operator-study-report.md`](../p6/human-operator-study-report.md).
- **`P7.6` Remains Blocked:** `P7.6-01` external preview cannot be unblocked until `P7.6-UX-02` formative analysis receives explicit UX research reviewer (`UX_RESEARCH_PRIME`) and founder (`FOUNDER_SHOEB_AHMAD`) sign-off alongside all other gates in [`external-preview-readiness-spec.md`](external-preview-readiness-spec.md).
