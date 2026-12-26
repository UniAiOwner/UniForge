# P6.0 & P6.1 — UniCortex Flagship Pilot Charter, Baseline Protocol & Permissions

**Pilot Workflow:** UniCortex Agentic Task Triage & Approval Queue (`com.unidesign.pilot.unicortex`)  
**Target User Group (`P6.0`):** UniCortex Operators / Reviewers triaging pending agentic proposals (`<= 50` active queue items) on compact (`360dp`) and expanded (`840dp+`) surfaces.

## 1. Counterfactual Baseline Protocol (`L0`) & Measurable Criteria (`P6.0`)
- **Counterfactual `L0` Baseline:** Operator begins in static `Arrangement.Workbench` with an unprioritized queue (`N = 12` synthetic items, 3 urgent items placed at indices `8, 10, 11` in FIFO order) and manual item inspection.
- **Measurable Success Criteria (Synthetic Simulation vs Live Human Study):**
  1. **Search Effort (Queue Scan Depth):** Reduce top-priority item scan position from `L0` FIFO index (`9th` item) to `L2` prioritized position (`1st` item) without hiding remaining items.
  2. **Safety & Error Prevention:** `100%` of spoofed (`host_confirmed`), unregistered (`L3`), or opted-out proposals fail closed to `L0`.
  3. **Reversibility & Interruption Resilience:** `1`-step deterministic revert to `L0` with `0` lost draft characters and `0` scroll-position loss.
  4. **Comprehension & Accessibility:** Every applied/rejected outcome emits non-empty explanation + `L0` reversal path; `reducedMotion` and `fontScale >= 1.5f` constraints are enforced.

## 2. Permitted Context, Retention & Synthetic Fallback (`P6.1`)
| Signal ID | Context Class | Purpose | Sensitivity | Permission Basis | Retention |
|---|---|---|---|---|---|
| `sig-viewport-compact-01` | `viewport_window` | Adapt queue density for compact vs expanded viewport | `public_ui` | `platform_api` | Ephemeral session (`expires_at` TTL) |
| `sig-triage-urgency-01` | `task` | Surface high-priority pending approval item at top of queue | `task_scoped` | `host_contract` | Ephemeral session (`expires_at` TTL); purged on `optOutInference` |

- **Prohibited:** Raw user prompts, model weights, credentials, or sensitive personal traits.
- **Synthetic Fallback Evidence:** Verified in `UniCortexPilotWorkflowTest` (opt-out interruption) and `test_p6_pilot_evaluation.py` (expired context -> `REJECT`, `fallback_level = "L0"`).
