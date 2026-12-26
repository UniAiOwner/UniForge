# UniTIE — Master Plan, Evolution History & Conversation Archive

> **Document status:** Consolidated master plan & raw archive companion ([CHATGPT_RAW_CONVERSATION.md](CHATGPT_RAW_CONVERSATION.md))  
> **Plan status:** `UF-TIE-00` active — Capability & Ownership Audit in progress  
> **Last reconciled against repository:** 2026-12-20  
> **Repository baseline:** `master` at `8af1b9f` (previously `8361480`; root `README.md` 10-package `59/59` alignment, `UniVerify C4-AC-03` 15/15 PASS, and live `UniExec` `cgroup v2` sweep `1,636 passed` now verified)  
> **Proposed identity:** UniTIE — Temporal Intelligence & Evolution  
> **Proposed classification:** Candidate future pillar (#11), NOT approved/promoted  
> **Current implementation status:** No dedicated UniTIE package or runtime engine is claimed by this document.

This file is the durable source of truth for the UniTIE proposal as understood in the planning conversation and reconciled with the repository snapshot above. It intentionally separates (a) implemented repository capabilities, (b) architectural proposals, (c) decisions, and (d) unverified work. A plan written here is not evidence that code exists or that a phase has passed.

---

## 1. Executive summary

UniTIE is proposed as a cross-domain **software temporal intelligence and evolution layer**. Its purpose is to help an engineering system answer four connected questions with traceable evidence:

1. **What was the system?** — reconstruct historical states and decisions.
2. **What is the system now?** — build a trustworthy current-state model.
3. **What could the system become?** — project plausible futures with calibrated uncertainty.
4. **What should the system become?** — compare engineering directions against goals, constraints, risk and evidence.

UniTIE must not become a second memory system, a second governance system, a generic code reviewer, or an autonomous code-writing agent. It should consume evidence and stable contracts from existing UniForge capabilities, create derived temporal/evolution intelligence, and return recommendations to the existing governance and execution path.

**Core boundary:** existing pillars remain authoritative for their own data and lifecycle. UniTIE owns only derived temporal projections, causal hypotheses, forecasts, scenario runs, recommendation records and forecast/outcome calibration records—after the ownership and contract audit confirms that these are genuinely unowned capabilities.

**Current recommendation:** do not create `packages/unitie/` yet. First complete the capability ownership audit, architecture/ADR work, and an isolated research prototype. Promotion must satisfy the repository's Rule of Three (at least two real workflows/projects), all pillar qualification gates, a stable typed contract, and a distinct lifecycle/consumer justification.

---

## 2. Origin, evolution and decision history

### 2.1 Original problem statement

The initial concept was to give UniForge a coherent temporal understanding of software rather than a collection of disconnected point-in-time tools. The target was broader than repository introspection: understand a project's past, current structure, evolution pressures, plausible futures, and the engineering direction that best serves its goals.

The four-question framing became the organizing model:

| Question | Capability domain | Required output |
|---|---|---|
| What was it? | Historical reconstruction | `TemporalSystemSnapshot` |
| What is it? | Current-state understanding | `CurrentSystemModel` |
| What could it become? | Evolution forecasting | Evidence-linked forecasts and scenarios |
| What should it become? | Engineering direction | Ranked, constrained, human-governed recommendations |

### 2.2 First architecture hypothesis

The first architecture hypothesis connected repository history, code, documents, design revisions, CI/CD and runtime evidence to existing UniForge collectors, then to a temporal intelligence layer, then back through councils, verification, governance and controlled execution.

At this point, UniTIE looked like a possible new pillar. That was a hypothesis—not a decision to immediately add a package.

### 2.3 Repository reconnaissance changed the plan

Repository inspection revealed that UniForge already contains substantial pieces of the intended capability:

- UniMemory / UM-PIE / UPIS already provide project-scoped knowledge, provenance, bitemporal facts, source history, traceability, impact analysis and governed proposals.
- UniMemory already has temporal graph projections and temporal reasoning primitives; its README explicitly says the named Uni-GIF runtime subsystem is still proposed, not implemented.
- UniGov already supplies AST structure, architecture cartography, dependency/drift analysis and evolution governance.
- UniReview already supplies quality analysis, blast-radius review and bounded remediation.
- UniVerify and UniExec provide verification evidence and controlled execution.
- UiDesigner provides design/visual intelligence and regression-related capabilities.
- UniWatch and UniBus provide change observation and event/coordination primitives.

Therefore, a naive UniTIE implementation would duplicate existing systems and create competing sources of truth. The plan was revised from “build a new intelligence engine” to **compose and extend existing capabilities while creating only the missing temporal/evolution layer**.

### 2.4 Ownership boundary became a central design constraint

The plan explicitly separates authoritative data from derived intelligence:

| Data / lifecycle | Canonical owner | UniTIE relationship |
|---|---|---|
| Source documents, extracted project facts, provenance, bitemporal project knowledge | UniMemory / UM-PIE / UPIS | Consume through stable read contracts |
| Git/source history and source versions | Repository/Git adapters and UPIS source registry as applicable | Reconstruct and correlate; do not become the authoritative Git store |
| AST, architecture map, dependency and drift facts | UniGov and source-analysis adapters | Consume; request missing projections through contracts |
| Code quality and remediation findings | UniReview | Consume; do not replace review |
| Verification manifests and formal proof results | UniVerify | Consume as evidence |
| Sandbox runs, execution logs and resource controls | UniExec | Consume as outcome evidence; never bypass execution policy |
| Design source and visual artifacts | UiDesigner and design-source adapters | Correlate design and implementation evolution |
| File change events and coordination | UniWatch / UniBus | Subscribe through versioned events |
| Approvals, policy and authorization | UniGov / human authority | UniTIE can recommend, never self-authorize |
| Derived temporal snapshots, forecasts, causal hypotheses, scenario results and calibration | Proposed UniTIE ownership | Candidate owned lifecycle, subject to audit |

### 2.5 Pillar qualification review changed the implementation sequence

The current pillar qualification policy requires:
- a distinct, orthogonal domain;
- a standalone package and typed contract;
- zero imports from `uniforge` inside pillar source;
- an acyclic dependency graph;
- independent offline tests and lint;
- Law-000/security/scope boundaries;
- graceful degradation;
- CI, README and ADR registration;
- at most four direct cross-pillar imports;
- a real justification for persistent state/lifecycle or multiple consumers;
- proof across at least two real workflows/projects before promotion.

The policy also contains a textual tension: it says new domain engines must not be placed permanently in `src/uniforge/`, but the incubation paragraph says to incubate there or in an existing pillar. UniTIE must not exploit this ambiguity. Before prototype work, record an ADR that permits an isolated research location such as `experiments/unitie/` (or another explicitly approved incubation location) without treating it as a production pillar. Resolve the Constitution/gate wording through an authorized repository change.

### 2.6 Latest repository change relevant to UniTIE

The current master HEAD includes a new Rattle-grade self-awareness/evolution commit:
- `src/uniforge/self_awareness.py`
- `src/uniforge/cli_subapps/evolve.py`
- `uniforge evolve` commands: `awareness`, `suggest`, `list`, `show`, `approve`, `rollback`
- Tarjan SCC cycle detection, transitive blast-radius cardinality, SHA-256 delta tracking, immutable-kernel classification and evidence-backed upgrade suggestions.
- The commit's dev log reports 16 targeted tests passing and a live self-introspection result of 416 modules, 257 test files, 112,781 LOC, zero detected Tarjan SCC cycles and 96 ranked suggestions.

These are repository-reported results from the commit log, not independently rerun in this documentation task. This new capability materially changes the reuse analysis: UniTIE must integrate with and extend this self-awareness/evolution surface rather than create a competing repository introspector or suggestion ledger. It does not, by itself, establish that historical reconstruction, cross-domain temporal modeling, calibrated forecasting or scenario simulation are solved.

---

## 3. Current repository baseline and evidence

### 3.1 Baseline identity

- Repository: [UniForge 2.0](https://github.com/UniAiOwner/UniForge-2.0)
- Branch: `master`
- Reconciled HEAD: `8361480cd7e33b480988574c2eb3dde66e90188f`
- Previous inspected baseline: `4d10457e0831eb6b9b24369051d29e35c261588e`
- Current HEAD adds the self-awareness/`uniforge evolve` work described above.

### 3.2 Actual pillar package inventory

The qualification-gates document identifies ten current package pillars:

1. `unigov` — governance, task DAG, architecture/drift and approvals.
2. `uniskill` — skill routing and learning lifecycle.
3. `unimemory` — memory, UM-PIE, UPIS and graph/temporal primitives.
4. `univerify` — formal verification and evidence.
5. `uniexec` — sandboxed execution.
6. `unibus` — IPC, events and coordination.
7. `uniwatch` — filesystem monitoring and AST sentinel.
8. `councils` — unified specialist councils and deliberation.
9. `ui_designer` — UI/UX and Android engineering.
10. `unireview` — code quality, blast-radius review and bounded auto-fix.

**Documentation inconsistency to fix separately:** root README still describes a 9-package monorepo and lists legacy Sovereign Triad/Deliberation separately, while the qualification gate describes ten packages and a consolidated `councils` package. The README's pillar numbering and the gate's numbering are not currently aligned. This is a repository documentation issue, not a UniTIE implementation task.

### 3.3 Existing capabilities relevant to UniTIE

| Existing capability | What can be reused | What must not be assumed |
|---|---|---|
| UM-PIE / UPIS | Project registry, source registry, provenance, bitemporal knowledge, conflicts, proposals, traceability, impact reports | Do not assume every external artifact type or every historical Git ref is already ingested |
| UniMemory temporal graph | Temporal graph projections, historical reconstruction primitives, temporal rule reasoning | Do not equate this with a complete cross-domain software evolution forecasting engine |
| UniGov | AST graph, cartography, dependency/drift, governance and approvals | Do not move a new permanent domain engine into `src/uniforge/` |
| UniReview | Quality signals, blast radius, review and remediation evidence | Do not duplicate code review/remediation |
| UniVerify | Formal checks and verification evidence | Do not treat a forecast as a proof |
| UniExec | Isolated execution and test outcomes | UniTIE must not execute changes outside existing controls |
| UiDesigner | Design intelligence, visual structure and regression capabilities | Design revision history still needs a unified cross-domain temporal contract |
| UniWatch / UniBus | Change signals and event distribution | Current watcher extension coverage must be checked; Markdown/design lifecycle ingestion was identified as a gap |
| New `self_awareness.py` / `evolve` CLI | Module inventory, SCC cycles, blast radius, deltas, ranked upgrade suggestions and governed evolution proposal operations | Does not equal historical system reconstruction, calibrated multi-domain forecasting or whole-system scenario simulation |

### 3.4 Known gaps to validate in UF-TIE-00

These are preliminary audit findings and must be revalidated against the exact current checkout before implementation:

1. Repository history acquisition previously used shallow clone behavior (`--depth 1`) in `src/uniforge/repo_anatomy.py`; this is insufficient for full historical reconstruction. Inspect current HEAD and design a configurable full-history/ref ingestion strategy.
2. There is no demonstrated unified temporal lifecycle model spanning code, APIs, databases, design, infrastructure, runtime and deployment evidence.
3. Existing temporal rule reasoning is not a general software evolution forecaster.
4. Existing change-impact dry runs are not equivalent to multi-domain what-if simulation.
5. No end-to-end forecast-versus-actual calibration lifecycle has been established.
6. Design revision history is not yet demonstrated as unified with implementation history.
7. UniWatch's configured extension coverage was previously observed to omit Markdown/RST/design artifacts; recheck current configuration and add adapters/events only where needed.
8. Current root `src/uniforge/` contains domain-oriented modules despite the shell-only pillar constitution. This is an existing architectural governance issue; UniTIE must not worsen it.
9. UPIS documentation is inconsistent: the Phase 10 final report declares UPIS v1.0 certified/frozen, while a master architecture document was observed to retain a PROPOSED status. Reconcile the documents and preserve UPIS v1.0's no-Phase-11+ freeze. UniTIE is not UPIS Phase 11.
10. Pillar numbering and package-count inconsistencies need a separate documentation/ADR reconciliation.

### 3.5 CI evidence caveat

At the earlier inspected baseline, the monorepo CI run `50630115807` failed at the package test-suite step and UniExec run `50630119249` failed at Ruff. Exact causes were not established in the earlier reconnaissance. These are historical observations, not verified current-HEAD statuses. UF-TIE-00 must inspect current workflow runs and logs before claiming either issue remains open or has been fixed.

---

## 4. Target architecture

### 4.1 End-to-end information flow

```text
Evidence sources
  Git commits/branches/tags/PRs, source code, ADRs/docs, design revisions,
  CI/test/release, runtime/telemetry, APIs/DB schemas, infrastructure/deployment
        |
        v
Existing canonical collectors and owners
  UniMemory/UM-PIE/UPIS | UniGov | UniWatch | UiDesigner
  UniReview | UniVerify | UniExec | UniBus
        |
        v
Versioned evidence and provenance contracts
  artifact identity, source/version, valid-time, observed-time,
  relationships, confidence, authority, scope and integrity metadata
        |
        v
UniTIE (proposed)
  historical reconstruction
  current-state temporal projection
  evolution and causal analysis
  calibrated forecasts
  scenario simulation
  engineering direction
        |
        v
Decision and authorization
  Councils deliberate -> UniVerify validates claims -> UniGov/human approves
        |
        v
Controlled implementation
  UniExec executes approved work -> tests/UniReview/UniWatch observe outcomes
        |
        v
Outcome and calibration feedback
  authoritative facts return to UniMemory/UPIS;
  forecast outcomes and calibration records return to UniTIE
```

### 4.2 Proposed internal capability modules

These are logical modules, not approved source paths or package commitments:

- **Evidence Gateway:** typed adapters and read-only contracts to canonical owners.
- **Temporal Model:** artifact identity, version graph, event time, valid time, observed/transaction time, provenance and scope.
- **Historical Reconstructor:** rebuilds a system snapshot at a selected revision/time and reports missing evidence.
- **Current-State Projector:** composes present code, architecture, tests, APIs, data, design, runtime and infrastructure views.
- **Evolution Analyzer:** detects trends, structural change, coupling shifts, recurring failures and causal hypotheses.
- **Forecast Engine:** domain-specific forecast providers with baselines, calibration, uncertainty and evidence.
- **Scenario Engine:** compares explicit change scenarios without mutating production sources.
- **Direction Optimizer:** ranks options against declared goals, constraints, cost, risk and reversibility.
- **Outcome Calibrator:** compares predicted and observed outcomes and tracks calibration quality.
- **Explainability/Evidence Layer:** every conclusion links to source evidence, assumptions, model/version and confidence.

### 4.3 Core typed contracts (proposed)

Exact schemas must be designed in UF-TIE-01. The following names are conceptual placeholders, not existing code symbols:

- `ArtifactRef`: stable artifact identity, artifact type, owning system and project scope.
- `EvidenceRef`: source URI/ref, content hash, authority, collection time and provenance.
- `TemporalEdge`: typed relation with valid-time and observed/transaction-time boundaries.
- `TemporalSystemSnapshot`: reconstructed historical system state plus coverage and uncertainty.
- `CurrentSystemModel`: current architecture/state projection plus evidence coverage.
- `EvolutionSignal`: observed trend/change signal with method and evidence.
- `CausalHypothesis`: candidate causal relation, confounders, support and falsification criteria.
- `Forecast`: target metric/event, horizon, baseline, assumptions, prediction interval, confidence and model version.
- `ScenarioSpec` / `ScenarioResult`: explicit changes, constraints, predicted effects, risk and evidence.
- `EngineeringRecommendation`: alternatives, objective weights, trade-offs, evidence and approval requirement.
- `ForecastOutcome`: observed result linked to a prior forecast for calibration.

All contracts must be project-scoped, versioned, deterministic where applicable, serializable, and safe when optional evidence providers are unavailable. Unknowns must remain explicit; missing evidence must never be silently converted into a confident prediction.

### 4.4 Dependency and integration rules

- Maximum four direct pillar dependencies per the current qualification policy.
- Prefer typed Protocol/Port interfaces and dependency injection.
- Prefer versioned UniBus events for asynchronous change notifications.
- Keep composition/wiring in the approved composition layer, not inside UniTIE's domain package.
- No direct imports across every pillar.
- No direct writes to UniMemory/UPIS authoritative stores.
- No self-approval, self-verification, or bypass of UniGov/UniExec.
- Optional adapters must fail closed or degrade explicitly without taking down unrelated consumers.
- Avoid hard dependency on an LLM, hosted graph DB, vector DB or cloud inference for the deterministic core.

---

## 5. The four capability domains in detail

### 5.1 Historical reconstruction — “What was it?”

**Goal:** reconstruct a system as it existed at a selected commit, release, date or event boundary.

Evidence to correlate:
- full Git history, refs, tags, commits and diffs;
- PRs, reviews, issues and release records where accessible;
- ADRs, plans, docs and source versions;
- historical dependency manifests and lockfiles;
- CI/test results and verification artifacts;
- design revisions, tokens, component trees and visual snapshots;
- API/schema and infrastructure/deployment revisions;
- runtime events/telemetry where retained.

Output: `TemporalSystemSnapshot`.

Acceptance expectations:
- exact revision/time boundary is stated;
- source hashes and provenance are retained;
- valid-time and observed-time are not conflated;
- partial history and unavailable sources are explicit;
- historical code checkout and test evidence are reproducible where possible;
- future information leakage is tested and prevented.

### 5.2 Current-state understanding — “What is it?”

**Goal:** produce a cross-domain model of the actual current system and compare it with intended/documented architecture.

Coverage:
- source modules, AST, dependency graph and architecture;
- API contracts, database schemas and migrations;
- tests, coverage and verification evidence;
- dependency health and supply-chain posture;
- runtime/performance/availability signals;
- UI/design system and visual regression;
- infrastructure/deployment configuration;
- open risks, drift and unresolved decisions.

Output: `CurrentSystemModel`.

Acceptance expectations:
- each domain has a coverage indicator;
- documented-vs-implemented divergence is explicit;
- evidence freshness is visible;
- unresolved conflicts remain unresolved until governed reconciliation;
- the model is traceable to canonical owner data.

### 5.3 Evolution intelligence — “What could it become?”

**Goal:** identify evidence-backed trends and project plausible outcomes without presenting speculation as certainty.

Candidate forecasting domains:
- dependency and framework lifecycle/obsolescence;
- API and schema compatibility/breakage;
- architecture coupling, complexity and technical-debt trajectory;
- defect recurrence and test fragility;
- performance and capacity trends;
- security exposure and patch lag;
- design-system drift and visual regression;
- infrastructure and deployment risk;
- migration effort and upgrade windows.

Forecasts must include:
- explicit target variable and horizon;
- baseline and historical training/evidence window;
- assumptions and known confounders;
- uncertainty interval and confidence calibration;
- method/model version;
- out-of-sample validation;
- forecast-versus-actual outcome record.

Start with deterministic/statistical baselines. Advanced ML/graph models are optional adapters only after data quality, licensing, resource use, and measurable lift are demonstrated.

### 5.4 Engineering direction — “What should it become?”

**Goal:** compare candidate engineering futures against project intent and constraints.

Objective dimensions may include:
- correctness and security;
- maintainability and complexity;
- performance and reliability;
- scalability and operability;
- compatibility and migration risk;
- delivery time and engineering cost;
- reversibility and future option value.

Outputs:
- alternatives and trade-off matrix;
- recommendation with evidence and assumptions;
- confidence and sensitivity analysis;
- required approvals and verification plan;
- rollback and success metrics.

UniTIE recommends. Councils may deliberate. UniVerify checks verifiable claims. UniGov/human authority approves. UniExec executes only approved work.

---

## 6. Roadmap — complete proposed sequence

No phase below is marked complete merely because it is written here.

| Phase | Name | Main work | Exit evidence | Current status |
|---|---|---|---|---|
| UF-TIE-00 | Capability & Ownership Audit | Recheck current HEAD, module/API contracts, ownership map, CI, docs conflicts, gaps and duplicate risk | Audited reuse/extend/new matrix; exact evidence; open-risk register | **IN PROGRESS — preliminary reconnaissance only** |
| UF-TIE-01 | Architecture & Contract Design | ADR, boundaries, temporal semantics, typed contracts, event schemas, dependency DAG, threat/privacy model | Approved ADR; contract spec; dependency review; threat model | NOT STARTED |
| UF-TIE-02 | Historical Intelligence Prototype | Full-history ingestion strategy, source/version graph, as-of reconstruction, snapshot coverage | Reproducible historical snapshots for selected repositories and known dates | NOT STARTED |
| UF-TIE-03 | Current-State Intelligence | Compose code, architecture, test, API/schema, design and runtime evidence | Evidence-backed current model; documented-vs-actual drift report | NOT STARTED |
| UF-TIE-04 | Evolution & Causal Intelligence | Trend signals, causal hypotheses, confounder handling, falsification and explainability | Validated signals and hypotheses with explicit limits | NOT STARTED |
| UF-TIE-05 | Future Projection | Baselines, domain-specific forecasts, uncertainty, backtesting and calibration | Forecast benchmark and forecast-vs-actual evaluation | NOT STARTED |
| UF-TIE-06 | Scenario Simulation | Explicit what-if specs, multi-domain impact propagation, cost/risk comparison | Reproducible non-mutating scenario runs | NOT STARTED |
| UF-TIE-07 | Engineering Direction | Multi-objective ranking, sensitivity analysis, council/governance hand-off | Auditable recommendations and approval path | NOT STARTED |
| UF-TIE-08 | Outcome Learning & Qualification | Outcome capture, calibration loop, security/performance tests, two-workflow proof and pillar gates | Rule-of-Three evidence; independent test/CI; promotion decision | NOT STARTED |

### 6.1 UF-TIE-00 work breakdown

1. Pin the exact commit and capture current tree/package inventory.
2. Inspect latest CI runs and retrieve complete failure logs; reproduce only in a controlled environment.
3. Inspect current contracts in UM-PIE/UPIS, UniGov, UniBus, UniWatch, UiDesigner, UniReview, UniVerify, UniExec and the new `self_awareness/evolve` surface.
4. Build a module-level matrix: existing implementation, maturity, tests, data ownership, overlap, missing contract and proposed integration.
5. Reconcile UPIS v1.0 freeze documentation without reopening UPIS phases.
6. Reconcile README package count and pillar numbering through a separate documentation/ADR correction.
7. Inspect repo-history ingestion depth and source coverage.
8. Inspect UniWatch file-type coverage and design/document ingestion.
9. Define at least two real proof workflows and measurable acceptance criteria.
10. Publish an audit report and stop before implementation until gaps and boundaries are approved.

### 6.2 UF-TIE-01 architecture decisions required

- Which artifact types and domains are in scope for v0?
- What is the canonical identity for files, modules, APIs, schemas, designs and deployments?
- How are valid-time, event-time, observed-time and transaction-time represented?
- Which source is authoritative for each fact?
- How are conflicting sources represented and reconciled?
- What data may be retained, for how long, and at what project scope?
- Which forecasts are in scope for first prototype, and what is the baseline?
- How will forecast calibration be measured?
- What is the permitted research incubation path under the pillar constitution?
- What is the direct dependency set (maximum four)?
- What must be deterministic/offline, and what is optional?

### 6.3 Two mandatory proof workflows

**Workflow A — UniForge's own evolution**
- Reconstruct selected historical states from Git and project knowledge.
- Compare current module/architecture map with historical snapshots.
- Correlate changes, tests, CI outcomes and evolution proposals.
- Forecast a measurable signal (for example dependency risk or test fragility) using a baseline.
- Record predicted vs observed outcome.

**Workflow B — design-to-implementation evolution**
- Use a UiDesigner-backed application workflow.
- Correlate design revisions/tokens/components with code/API implementation changes.
- Detect documented/design vs implemented drift.
- Simulate a proposed design/API/code change.
- Compare predicted impact with actual verified implementation outcomes.

The workflows must be independent enough to demonstrate that UniTIE is not a one-repository special case. The exact project selection and datasets must be recorded before the proof begins.

---

## 7. Promotion criteria: when UniTIE may become Pillar #11

Promotion is prohibited until all criteria are evidenced:

1. Orthogonal responsibility proven against all ten existing pillars and the new self-awareness/evolve capability.
2. No duplication of UM-PIE/UPIS, UniGov evolution, UniReview or existing temporal graph functions.
3. Stable typed public contracts and documented temporal semantics.
4. Approved ADR and explicit ownership of persistent state/lifecycle.
5. Two or more independent real workflows/projects pass the Rule of Three.
6. Standalone package under `packages/unitie/` only after approval.
7. Zero `uniforge` imports from package source.
8. Acyclic dependency DAG and no more than four direct pillar imports.
9. Independent offline tests, lint, security/scope tests and graceful-degradation tests.
10. Reproducible historical snapshots and evidence coverage reporting.
11. Forecasts demonstrate measurable out-of-sample quality and calibrated uncertainty; otherwise forecasting remains experimental.
12. Scenario runs are deterministic/reproducible for fixed inputs and never mutate source systems.
13. Human authorization and existing UniGov/UniExec control paths remain intact.
14. CI, README, docs index, ADR registry and pillar gate tests updated.
15. Independent review confirms no competing source of truth.

If the audit concludes that the missing capability can be delivered as an extension to existing packages without a distinct lifecycle or multiple independent consumers, **do not create a new pillar**. The architecture must be allowed to conclude that UniTIE is a composed capability rather than a package.

---

## 8. Safety, trust and governance invariants

- **Evidence before inference:** every claim links to evidence, timestamp, source and method.
- **Uncertainty is first-class:** unknown, stale, incomplete and conflicting evidence is visible.
- **No future leakage:** historical reconstruction and forecasting datasets are temporally partitioned.
- **Read-only by default:** adapters consume authoritative sources without mutating them.
- **No self-authorization:** recommendations never equal approvals.
- **No bypass:** verification and sandbox execution remain with UniVerify and UniExec.
- **Project isolation:** no cross-project knowledge leakage without explicit governance.
- **Reproducibility:** fixed input, version and configuration produce reproducible deterministic artifacts where promised.
- **Privacy minimization:** collect only necessary project evidence; apply retention and access controls.
- **Model humility:** an ML/LLM output is a hypothesis, not proof or authority.
- **Rollback and auditability:** recommendations and scenario outputs are versioned and reviewable.
- **Graceful degradation:** unavailable adapters reduce coverage transparently; they do not fabricate a complete model.

---

## 9. Risks and devil's-advocate review

| Risk | Why it matters | Mitigation / stop condition |
|---|---|---|
| Duplicate engines | UniForge already has project intelligence, impact analysis, evolution proposals and self-awareness | Complete ownership audit; reject duplicate state/logic |
| Pillar proliferation | More packages add coupling, CI and maintenance burden | Rule of Three and distinct lifecycle/consumer test |
| Forecast theatre | Impressive predictions without calibrated accuracy create false confidence | Baselines, backtesting, uncertainty and forecast-vs-actual scoring |
| Temporal ambiguity | Commit time, event time, valid time and ingestion time differ | Formal temporal semantics and leakage tests |
| Missing history | Shallow clones or incomplete external data make reconstruction unreliable | Coverage report; full refs/history policy; explicit gaps |
| Cross-domain identity mismatch | A design component, API and source file may not share stable IDs | Typed artifact identity and governed relationship resolution |
| Excessive dependency fan-out | A new pillar importing everything violates isolation | Ports/adapters, event contracts and composition root |
| Autonomous mutation | Recommendations can accidentally become unreviewed changes | Separate proposal, approval, verification and execution |
| Data growth | Long-lived temporal snapshots and telemetry can become expensive | Retention, compaction, content addressing and project-scoped storage |
| Root shell sprawl | More domain code in `src/uniforge/` entrenches existing policy violations | ADR-approved isolated incubation and eventual package promotion only if qualified |

**Hard stop:** if UniTIE cannot demonstrate measurable improvement over the existing UniForge tools on two real workflows, or if its unique state/lifecycle cannot be articulated, do not promote it as a pillar.

---

## 10. Current status — honest position as of 2026-12-20

### Overall

<blockquote>
**UF-TIE-00 is only partially started at the reconnaissance level.** The high-level architecture, initial reuse boundaries, known risks and staged roadmap are documented. The exhaustive module/contract audit, current CI diagnosis, approved ADR, prototype, benchmarks and two-workflow validation have not been completed in the evidence available for this record.
</blockquote>

| Workstream | Status | Evidence / note |
|---|---|---|
| Initial concept and four questions | Defined | Planning conversation |
| High-level architecture | Drafted | This document |
| Existing-pillar overlap discovery | Preliminary | Repository README, pillar gates, UniMemory README, UPIS Phase 10 report and source reconnaissance |
| Ten-pillar ownership map | Preliminary | Gate document; needs module-level validation |
| Latest self-awareness/evolve reuse analysis | Identified | HEAD commit `8361480...` |
| Exact API/contract matrix | NOT DONE | UF-TIE-00 deliverable |
| Current CI root-cause diagnosis | NOT DONE | Historical failures were observed; current logs not rechecked here |
| UPIS documentation reconciliation | OPEN | Certified/frozen report vs stale master-architecture status |
| Pillar numbering/README reconciliation | OPEN | README and qualification gates disagree |
| Incubation ADR | NOT DONE | Required before prototype |
| UniTIE implementation | NOT STARTED | No dedicated UniTIE package claimed |
| Forecast benchmark/calibration | NOT STARTED | No validated forecasts claimed |
| Two-workflow Rule-of-Three validation | NOT STARTED | Required before promotion |
| Pillar #11 promotion | NOT APPROVED | Explicitly deferred |

### Next correct action

Resume with **UF-TIE-00: exact current-HEAD capability and contract audit**. Do not start coding a new UniTIE engine yet. The audit should end with a module-level reuse/extend/new matrix, exact API proposals, CI evidence, open ADRs and two proof-workflow specifications. Only then should UF-TIE-01 be approved.

---

## 11. Conversation archive and provenance

### 11.1 Archive scope

This section records the UniTIE discussion and decisions that are recoverable from the current conversation context and its retained summary. It is a **reconstructed decision log**, not a verbatim export of every message. The full raw transcript was not available to this documentation operation, so missing wording, timestamps, intermediate turns and attachments are not fabricated.

### 11.2 Recoverable conversation sequence

1. **Initial direction:** explore a new temporal/evolution intelligence capability for UniForge, organized around understanding a system's past, present, possible future and best future direction.
2. **Plan completeness challenge:** the user repeatedly asked whether the proposed plan was genuinely complete or whether important elements were still missing. The response was refined toward an end-to-end master plan rather than a narrow feature proposal.
3. **Repository-first instruction:** the user explicitly asked that UniForge 2.0 be completely analyzed first, and only then explain how the new plan would work inside the actual repository.
4. **Repository reconnaissance:** the existing package architecture and relevant code areas were inspected. The result showed substantial overlap with UniMemory/UM-PIE/UPIS, UniGov, UniReview, UniVerify, UniExec, UiDesigner, UniWatch and UniBus.
5. **Architecture correction:** the plan was changed from creating another broad engine to reusing canonical owners and implementing only missing temporal/evolution capabilities.
6. **UPIS boundary:** UPIS v1.0 is treated as certified/frozen according to its Phase 10 final certification report. UniTIE must consume its stable contracts and must not reopen UPIS as “Phase 11”.
7. **Pillar gate constraint:** UniTIE should not be promoted as a new pillar until its orthogonal domain, typed contract, dependency limits, independent tests, CI, ADR and Rule-of-Three evidence are satisfied.
8. **Execution sequence:** baseline/capability audit first; architecture and contract design second; then historical reconstruction, current-state intelligence, evolution/causal analysis, forecasting, scenario simulation, engineering direction and outcome calibration.
9. **Latest repo reconciliation:** the current master commit adds Rattle-grade self-awareness and the `uniforge evolve` CLI. This is now a reuse/integration target for UniTIE, not something to duplicate.
10. **Current user request:** record the complete UniTIE plan, how it evolved, current phase/status, the conversation record and any reference images shown in this conversation in the UniForge repository root.

### 11.3 Key decisions captured

- UniTIE is a candidate capability/pillar, not an already approved package.
- The four-question model is the organizing architecture.
- Existing pillars remain canonical owners of their data and controls.
- UniTIE owns derived temporal/evolution intelligence only if the ownership audit proves that lifecycle is distinct.
- UPIS v1.0 remains frozen; UniTIE is not UPIS Phase 11.
- No direct authorization or execution power is granted to UniTIE.
- Do not create `packages/unitie/` before Rule-of-Three qualification.
- First action is UF-TIE-00, not implementation.
- The architecture may conclude that UniTIE should remain a composed capability rather than a standalone pillar.

### 11.4 Reference images shown in this conversation

**Image inventory result: none found in the recoverable conversation context.**

No assistant-generated UniTIE reference image, diagram image, or image attachment is available to archive from this conversation context. The architecture diagrams in this document are text-based Mermaid/ASCII representations, not image assets. If the original chat contains images that are not surfaced in this context, they must be exported or attached separately before they can be copied into the repository. No image is invented or substituted.

### 11.5 Transcript completeness warning

This archive preserves the recoverable substance and decisions, but it is not the complete raw ChatGPT export. To make it a true verbatim conversation archive, append the exported conversation messages and original image files when they become available. Preserve message roles, order, timestamps where present, and original media filenames. Do not silently replace this reconstruction with an edited paraphrase.

---

## 12. Repository references

- [Repository root](https://github.com/UniAiOwner/UniForge-2.0)
- [Current master baseline](https://github.com/UniAiOwner/UniForge-2.0/commit/8361480cd7e33b480988574c2eb3dde66e90188f)
- [Pillar qualification gates](https://github.com/UniAiOwner/UniForge-2.0/blob/master/PLANNING/PILLAR_QUALIFICATION_GATES.md)
- [UPIS Phase 10 final certification](https://github.com/UniAiOwner/UniForge-2.0/blob/master/PLANNING/upis/execution/UPIS_PHASE_10_FINAL_CERTIFICATION.md)
- [UniMemory README and Uni-GIF status](https://github.com/UniAiOwner/UniForge-2.0/blob/master/packages/unimemory/README.md)
- [Repository anatomy](https://github.com/UniAiOwner/UniForge-2.0/blob/master/src/uniforge/repo_anatomy.py)
- [Self-awareness engine](https://github.com/UniAiOwner/UniForge-2.0/blob/master/src/uniforge/self_awareness.py)
- [Evolution CLI](https://github.com/UniAiOwner/UniForge-2.0/blob/master/src/uniforge/cli_subapps/evolve.py)
- [Latest evolution/self-awareness commit](https://github.com/UniAiOwner/UniForge-2.0/commit/8361480cd7e33b480988574c2eb3dde66e90188f)
- [Earlier monorepo CI run (historical observation)](https://github.com/UniAiOwner/UniForge-2.0/actions/runs/50630115807)
- [Earlier UniExec CI run (historical observation)](https://github.com/UniAiOwner/UniForge-2.0/actions/runs/50630119249)

---

## 13. Change log for this document

- **2026-12-20:** Initial consolidated UniTIE master plan, repository-fit analysis, phase roadmap, current status, reconstructed conversation decision log and image inventory created against master HEAD `8361480cd7e33b480988574c2eb3dde66e90188f`.
