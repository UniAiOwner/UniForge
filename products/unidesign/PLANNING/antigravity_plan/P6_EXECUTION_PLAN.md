# UniDesign P6 — UniCortex Flagship Pilot Execution Plan

**Plan version:** 1.0.0  
**Phase:** P6 — UniCortex Flagship Pilot  
**Governing references:** [Master Execution Blueprint](../../docs/plan/UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md), [Master DAG](../unidesign_master_dag.json), [P5 Exit Report](../../docs/p5/p5-exit-report.md).

## 1. Pilot Scope
Evaluate UniDesign (`P2`–`P5`) on one concrete, bounded **UniCortex** consumer workflow — **Agentic Task Triage & Approval Queue** — inside `UniDesign`'s isolated `com.unidesign.pilot.unicortex` package. UniCortex acts strictly as a consumer; it does not own or redefine UniDesign.

## 2. Sub-Phases (`P6.0`–`P6.6`)
- **P6.0:** Pilot charter, counterfactual `L0` baseline, and single workflow selection.
- **P6.1:** Data/context signals and host permission boundaries (`task_scoped`, `public_ui`, zero PII).
- **P6.2:** End-to-end integration (`Intent -> Proposal -> Validation -> Host Confirmation -> RenderPlan -> Outcome`).
- **P6.3:** `L0`–`L3` experience trials (`L0` baseline, `L1` hint, `L2` focus, `L3` ineligible composition fail-closed to `L0`).
- **P6.4:** Outcome and human-factors evaluation measured against `L0` baseline.
- **P6.5:** Safety, privacy, and operational rollback review.
- **P6.6:** Pilot decision and **P7 — Ecosystem Expansion** handoff.
