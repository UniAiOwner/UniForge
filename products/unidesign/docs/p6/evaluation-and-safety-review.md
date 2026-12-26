# P6.4 — UniCortex Pilot Outcome & Human-Factors Evaluation

**Pilot:** UniCortex Agentic Task Triage & Approval Queue (`com.unidesign.pilot.unicortex`)  
**Date:** 2026-12-23  
**Evidence Boundary:** Results below are from **deterministic synthetic simulation** (`UniCortexPilotWorkflowTest` + `tools/test_p6_pilot_evaluation.py`). Live human-subject UX timing and SUS survey are explicitly deferred as a follow-up condition in `docs/p6/p6-exit-report.md`.

## 1. Synthetic Benchmark Outcomes vs `L0` Counterfactual Baseline (`P6.4`)
| Metric / Scenario | `L0` Baseline | `L1` / `L2` / `L3` Observed Result | Source |
|---|---|---|---|
| **Queue Scan Depth (12-item FIFO)** | `9` items scanned to reach `item-08` | `1` item scanned (`L2` rank-1 prioritization, all 12 items preserved) | `test_p6_pilot_evaluation.py` |
| **Local Validation Latency** | N/A | `< 250 ms` deterministic ceiling asserted | `test_p6_pilot_evaluation.py` |
| **A11y Hard Gate (`fontScale >= 1.5`)** | Static `L0` | `Compact` variant rejected (`P3_A11Y_CONSTRAINT_VIOLATION`) | `test_p6_pilot_evaluation.py` |
| **User Comprehension Contract** | Static `L0` | Explanation surfaces active level + `L0` reversal path (5/5 fields) | `UniCortexPilotWorkflowTest`, `test_p6_pilot_evaluation.py` |
| **Interruption & Spoof Recovery** | Static `L0` | `optOutInference` interruption & `hostClaimedConfirmed` spoof -> `FallbackL0`, `draft` & `scrollPosition` preserved | `UniCortexPilotWorkflowTest` |
| **L3 Ineligible Composition** | Static `L0` | `UnverifiedDynamicCanvas` -> `REJECT` (`P3_COMPONENT_UNREGISTERED`), `L0` fallback | `UniCortexPilotWorkflowTest`, `test_p6_pilot_evaluation.py` |
