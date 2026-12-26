---
title: UPIS — UniForge Project Intelligence System Master Architecture & Constitution v1.0
document_type: master_architecture
project: UniForge
version: "1.0"
status: CERTIFIED_AND_FROZEN (Phase 10 Complete — see PLANNING/upis/execution/UPIS_PHASE_10_FINAL_CERTIFICATION.md)
operating_model: Hybrid
reasoning_model: Deterministic-first
knowledge_coverage: Complete lifecycle
depends_on: [UniGov, UniMemory, UniVerify, UniExec, UniWatch, UniBus, UniSkill]
---

# **UPIS — UniForge Project Intelligence System**

MASTER ARCHITECTURE & CONSTITUTION · VERSION 1.0 · ARCHITECTURE BASELINE

Architecture decisions locked for this specification:

| Decision           | Selected architecture                                                                                            |
| ------------------ | ---------------------------------------------------------------------------------------------------------------- |
| Operating model    | **Hybrid** — independent project intelligence databases + controlled Global Intelligence Layer                   |
| Reasoning model    | **Deterministic-first** — explicit rules, schemas, graph algorithms and evidence; no LLM dependency in the core  |
| Knowledge coverage | **Complete lifecycle** — vision -> plans -> architecture -> implementation -> execution -> verification -> maintenance |

**Central architectural proposition:** UPIS gives every software project its own continuously evolving, versioned and evidence-backed intelligence model. It understands the project's plans, architecture, modules, dependencies, implementation state and verification history; connects new information to existing knowledge; and evaluates the consequences of proposed changes before engineering execution.

This is a proposed architecture specification, not a claim that these components are already implemented. Existing UniForge capabilities are identified separately from proposed UPIS components and integration contracts.

# UPIS — UniForge Project Intelligence System

## Master Architecture & Constitution v1.0

**System:** UniForge Project Intelligence System (UPIS)  
**Document type:** Master Architecture & Engineering Constitution  
**Version:** 1.0  
**Architecture status:** Proposed baseline — pending implementation and architecture approval  
**Operating model:** Hybrid  
**Reasoning model:** Deterministic-first  
**Knowledge coverage:** Complete project lifecycle  
**Primary environment:** Antigravity CLI on Pop!_OS / Linux  
**Primary architectural dependencies:** UniGov, UniMemory, UniVerify, UniExec, UniWatch, UniBus, UniSkill  
**Primary persistence:** SQLite, FTS5, versioned project-local storage  
**Core principle:** One project, one independent intelligence model.

---

# PART I — EXECUTIVE ARCHITECTURE

## 1. Executive Summary

UPIS is a project intelligence system within UniForge. Its responsibility is to maintain a structured, continuously evolving understanding of a software project's complete lifecycle.

It must understand more than documents and code. It must connect:

- Project vision and objectives
- Master plans and implementation plans
- Requirements and specifications
- Architecture and design decisions
- Modules, interfaces and dependencies
- Tasks, milestones and execution workflows
- Source code and implementation changes
- Test results and verification evidence
- Defects, incidents and maintenance history
- Decisions, superseded plans and architectural evolution

The system must answer questions such as:

1. What is this project actually trying to achieve?
2. What is its current architecture?
3. Which modules exist, and what responsibilities do they own?
4. Which plans have been approved but not implemented?
5. Which parts of an earlier plan are superseded by a newer plan?
6. Where does a new requirement fit into the existing architecture?
7. Which modules, interfaces, invariants and tests could be affected?
8. Does an implementation actually satisfy the approved plan?
9. What evidence supports the current status?
10. What architectural consequences could arise if a proposed change is accepted?

UPIS must not simply retrieve relevant paragraphs. It must reconstruct the relevant project context from structured knowledge, relationships, historical versions and evidence.

### 1.1 Architectural definition

UPIS is a hybrid, project-isolated, evidence-backed intelligence architecture consisting of:

1. Project Intelligence Database
2. Project Knowledge Graph
3. Temporal Knowledge Engine
4. Document Understanding Engine
5. Project Structure and Dependency Model
6. Hybrid Retrieval Engine
7. Knowledge Evolution Engine
8. Change Impact Intelligence Engine
9. Project Truth & Evidence Engine
10. Global Intelligence Layer
11. UniForge Integration Layer

### 1.2 What UPIS is not

UPIS is not:

- Merely a vector database.
- A conventional document-search engine.
- A replacement for UniGov.
- A replacement for UniMemory.
- A code-generation agent.
- An autonomous system allowed to rewrite project architecture without approval.
- A system that treats every extracted statement as an established fact.
- A centralized database containing all project knowledge without isolation.

UPIS is an intelligence and knowledge coordination layer. Existing UniForge modules retain their respective ownership responsibilities.

---

# PART II — ARCHITECTURAL CONSTITUTION

## 2. Fundamental Principles

These principles are mandatory constraints for every UPIS implementation.

### Principle 1 — Project Independence

Every project must maintain an independent intelligence database.
A project's knowledge must not accidentally contaminate another project's knowledge.
A project may reference another project, but such references must be explicit and governed.

### Principle 2 — Hybrid Intelligence Architecture

UPIS uses independent project intelligence databases combined with a controlled Global Intelligence Layer.
The project-local database is the authoritative home for project-specific knowledge.
The Global Intelligence Layer maintains only permitted cross-project information (project identity, explicit inter-project relationships, shared architectural standards, reusable engineering patterns, cross-project dependency declarations, approved global policies, shared capability references).

### Principle 3 — Deterministic-First Reasoning

The primary intelligence engine must operate without requiring an LLM.
Core operations must use explicit schemas, deterministic parsers, entity resolution rules, version comparison, graph traversal, dependency analysis, rule-based conflict detection, provenance tracking, evidence validation, and reproducible scoring and ranking.
LLM output must never automatically become verified project truth.

### Principle 4 — Complete Lifecycle Coverage

Vision -> Planning -> Requirements -> Architecture -> Design -> Implementation -> Execution -> Verification -> Release -> Maintenance.

### Principle 5 — Source Provenance

Every important knowledge claim must have a traceable origin. A claim without sufficient provenance must be marked as unverified or inferred.

### Principle 6 — Temporal Knowledge Preservation

New information must not silently destroy historical knowledge. UPIS must preserve previous plans, architecture decisions, module relationships, implementation states, superseded requirements, rejected proposals, and historical verification evidence.

### Principle 7 — Explicit Truth Separation

- A proposed plan is not an approved plan.
- An approved plan is not an implementation.
- An implementation is not a verified implementation.
- A successful test is not proof that every architectural requirement has been satisfied.

### Principle 8 — Controlled Knowledge Evolution

New knowledge must be analyzed before integration. Material architectural changes must generate reviewable proposals. Automatic integration is permitted only within explicitly authorized, low-risk policies.

### Principle 9 — No Ownership Duplication

UPIS must not duplicate the authoritative responsibilities of existing UniForge modules.

### Principle 10 — Offline-First Operation

Core functionality must work without cloud connectivity.

### Principle 11 — Explainable Intelligence

Every significant UPIS conclusion must be explainable (supporting sources, traversed relationships, applied rules, assumptions, unresolved uncertainty).

### Principle 12 — Safe Failure

If indexing, synchronization, parsing or reconciliation fails, UPIS must preserve the last valid knowledge state.

---

# PART III — SYSTEM BOUNDARIES AND OWNERSHIP

## 3. UniForge Ecosystem Position

| Existing module      | Authoritative responsibility                          | UPIS responsibility                                                                    |
| -------------------- | ----------------------------------------------------- | -------------------------------------------------------------------------------------- |
| UniGov               | Plan governance, WBS, task DAG, approvals, invariants | Understand plans and connect them to project knowledge                                 |
| UniMemory            | Memory storage and retrieval substrate                | Use memory capabilities where appropriate and maintain project intelligence structures |
| UniVerify            | Verification and validation                           | Consume verification evidence and connect it to requirements and implementation        |
| UniExec              | Controlled execution                                  | Supply execution context and receive impact-aware execution specifications             |
| UniWatch             | File monitoring and change observation                | Consume change events and initiate relevant knowledge updates                          |
| UniBus               | Inter-module communication                            | Exchange versioned intelligence events and requests                                    |
| UniSkill             | Skill and workflow selection                          | Use project context to select relevant workflows                                       |
| Deliberation / Triad | Complex review and multi-perspective assessment       | Provide structured project context for review                                          |

## 4. UPIS Logical Subsystems

Project Registry, Document Intelligence, Entity Resolution, Knowledge Graph, Temporal Engine, Retrieval Engine, Dependency Intelligence, Truth & Evidence Engine, Knowledge Evolution Engine, Change Impact Engine, Global Intelligence Layer, Integration Gateway.

---

# PART IV — DATABASE AND DATA ARCHITECTURE

## 5. Project Database Isolation

Storage layout under `.uniforge/`:
- `registry/global_intelligence.db`, `registry/project_registry.db`, `registry/registry_config.json`
- `projects/<project_id>/intelligence.db`, `documents/`, `indexes/`, `evidence/`, `snapshots/`, `exports/`
- `shared/policies/`, `shared/schemas/`, `shared/patterns/`

SQLite baseline: Foreign-key enforcement, transactional writes, WAL mode, schema migrations, FTS5, unique constraints, explicit indexes, integrity checks, backup and recovery. Vector storage is not a Phase 0 or Phase 1 dependency.

Database separation rules:
1. A project database must not directly query another project's SQLite database.
2. Cross-project access must pass through the Global Intelligence API.
3. Project databases must have independent migrations.
4. A project database must remain usable if the Global Intelligence Layer is unavailable.
5. Project deletion or archival must not silently delete shared references.
6. Global records must reference project identity and knowledge identifiers, not duplicate entire project knowledge graphs.

## 6. Canonical Knowledge Model

### 6.1 Core entity types
PROJECT, VISION, REQUIREMENT, PLAN, MILESTONE, MODULE, COMPONENT, INTERFACE, API, DATA_MODEL, ARCHITECTURE_DECISION, INVARIANT, TASK, FILE, SYMBOL, TEST, VERIFICATION, DEFECT, RELEASE, INCIDENT, EXTERNAL_SYSTEM.

### 6.2 Relationship taxonomy
BELONGS_TO, CONTAINS, IMPLEMENTS, DEPENDS_ON, EXTENDS, REPLACES, SUPERSEDES, CONFLICTS_WITH, REQUIRES, VERIFIED_BY, IMPLEMENTED_BY, AFFECTS, DERIVED_FROM, REFERENCES, BLOCKED_BY, COMMUNICATES_WITH, MIGRATED_TO.

### 6.3 Knowledge claim model
Atomic assertion (`subject`, `predicate`, `object`, `source`, `source_location`, `claim_status`, `confidence`, `valid_from`, `recorded_at`).

## 7. Core Database Schema

- **Project & documents:** `projects`, `project_config`, `documents`, `document_versions` (immutable), `document_chunks`, `document_locations`, `extraction_runs`, `extraction_errors`
- **Knowledge:** `entities`, `entity_aliases`, `relationships`, `knowledge_claims`, `claim_sources`, `claim_history`, `entity_resolution_candidates`
- **Temporal:** `temporal_records`, `decision_history`, `supersession_records`, `lifecycle_transitions` (bitemporal: valid time + transaction time)
- **Architecture & dependency:** `modules`, `components`, `interfaces`, `dependencies`, `architectural_invariants`, `module_file_mappings`, `symbol_mappings`
- **Evidence:** `evidence_records`, `verification_records`, `implementation_records`, `execution_records`, `evidence_claim_links`, `evidence_history`
- **Evolution:** `knowledge_proposals`, `proposal_operations`, `conflict_records`, `approval_records`, `integration_runs`, `impact_analyses`, `impact_edges`
- **Retrieval (FTS5, rebuildable):** `document_chunks_fts`, `knowledge_claims_fts`, `entities_fts`, `modules_fts`, `symbols_fts`

---

# PART V–X — ENGINES & LIFECYCLE

## 8. Document Understanding Engine
15 document categories; deterministic parsing of headings, tables, numbered requirements, checkboxes, modules, file paths, APIs, interfaces, dependencies, versions, status labels, invariant blocks, and explicit references.

## 9. Project Knowledge Evolution Pipeline (PKEP)
12 stages: Discovery -> Parsing -> Classification -> Entity Resolution -> Relationship Discovery -> Temporal Comparison -> Architecture Mapping -> Impact Analysis -> Knowledge Proposal -> Validation & Approval -> Atomic Integration -> Retrieval Refresh.
Proposal lifecycle: `DETECTED -> ANALYZED -> VALIDATED -> PENDING_APPROVAL -> (REJECTED | DEFERRED | APPROVED) -> INTEGRATED -> INDEXED`.

## 10. Temporal Knowledge Engine
Bitemporal tracking (`valid_from`, `valid_to`, `recorded_at`, `superseded_at`). Supersession requires evidence (Extends / Replaces / Partially replaces / Conflicts / Independent / Proposal / Unresolved).

## 11. Project Truth & Evidence Model
5 independent dimensions: `planning_status`, `approval_status`, `implementation_status`, `verification_status`, `lifecycle_status`.
7 evidence origins: `DOCUMENT_EVIDENCE`, `SOURCE_CODE_EVIDENCE`, `TEST_EVIDENCE`, `VERIFICATION_EVIDENCE`, `EXECUTION_EVIDENCE`, `REVIEW_EVIDENCE`, `OPERATIONAL_EVIDENCE`.
6 semantic certainties: `EXPLICIT`, `VERIFIED`, `DERIVED`, `INFERRED`, `UNRESOLVED`, `CONFLICTED`.

## 12. Project Knowledge Graph
Bounded traversal across dependency, upstream/downstream impact, requirement-to-code, code-to-test, decision-to-implementation, historical, and cross-module edges. Entity resolution prioritizes stable IDs, exact canonical names, aliases, document refs, file/symbol mappings, and reversible candidate review.

## 13. Hybrid Retrieval Engine
7 layers (L1 Exact identifiers, L2 FTS5 lexical, L3 Entity, L4 Graph, L5 Temporal, L6 Evidence, L7 Dependency) returning structured `ProjectContext`. Deterministic versioned ranking; vector search optional/deferred.

## 14. Change Impact Engine
10 impact dimensions (Functional, Architectural, Interface, Dependency, Data, Security, Execution, Verification, Migration, Operational) and impact levels `I0`..`I5`. Unknown impact must not be reported as zero impact. Future extension: architecture simulation before execution.

---

# PART XI–XVII — GLOBAL LAYER, CONTRACTS & ROADMAP

## 15. Global Intelligence Layer
Maintains project registry, explicit inter-project relationships, shared engineering standards, approved patterns, and global invariants without duplicating private project graphs.

## 16–24. UniForge Integration Contracts
Adapter boundaries for UniGov, UniMemory, UniVerify, UniExec, UniWatch, UniBus (`upis.*` versioned idempotent events), UniSkill, and Deliberation/Triad.

## 25–27. Service Interface, CLI & Package Structure
Typed service layer + `upis` CLI (`project`, `document`, `knowledge`, `proposal`, `impact`, `evidence`, `trace`, `sync`, `doctor`) with JSON/terminal/Markdown output. Layered `packages/upis/` architecture.

## 28–32. Security, Reliability, Observability & Determinism
Project isolation at data-access boundary, untrusted documents treated strictly as data, transactional all-or-nothing updates, idempotency keys, `upis doctor`, offline-first, deterministic core.

## 33. Phased Implementation Specification
- **Phase 0:** Architecture & Constitution (freeze boundaries, ontology, contracts, threat model)
- **Phase 1:** Project Knowledge Foundation (Project Registry, isolated SQLite DBs, immutable document versions, FTS5, provenance, `upis doctor`)
- **Phase 2:** Plan Understanding Engine (deterministic extraction, entity resolution, UniGov plan adapter, proposals)
- **Phase 3:** Knowledge Evolution Engine (version comparison, temporal engine, supersession, conflict detection, atomic integration)
- **Phase 4:** Hybrid Retrieval & Reasoning (entity/graph/temporal/evidence retrieval, `ProjectContext`)
- **Phase 5:** Change Impact Intelligence (requirement-to-module-to-test mapping, `I0`..`I5` reports, architecture simulation foundation)
- **Phase 6:** Complete UniForge Integration (adapters for UniGov, UniMemory, UniVerify, UniExec, UniWatch, UniBus, UniSkill, Global Intelligence Layer)
- **Phase 7:** Advanced Intelligence Extensions (optional vector retrieval, controlled LLM enrichment, gap detection, drift intelligence)

---

# PART XXI — ARCHITECTURAL DECISIONS REGISTER (v1.0)

| ID           | Decision                                            | Status            |
| ------------ | --------------------------------------------------- | ----------------- |
| UPIS-ADR-001 | One independent intelligence database per project   | Accepted baseline |
| UPIS-ADR-002 | Hybrid project-local + global intelligence model    | Accepted baseline |
| UPIS-ADR-003 | Deterministic-first reasoning                       | Accepted baseline |
| UPIS-ADR-004 | Complete lifecycle knowledge coverage               | Accepted baseline |
| UPIS-ADR-005 | SQLite as initial persistence layer                 | Proposed baseline |
| UPIS-ADR-006 | FTS5 as initial lexical retrieval engine            | Proposed baseline |
| UPIS-ADR-007 | Project Knowledge Graph as structural model         | Accepted baseline |
| UPIS-ADR-008 | Temporal and immutable document history             | Accepted baseline |
| UPIS-ADR-009 | Explicit Project Truth & Evidence Model             | Accepted baseline |
| UPIS-ADR-010 | Proposal-based knowledge evolution                  | Accepted baseline |
| UPIS-ADR-011 | UniForge integration through adapters and contracts | Accepted baseline |
| UPIS-ADR-012 | Optional vector and LLM extensions                  | Deferred          |

---

## Appendix A & B — Pre-Implementation Audit Checklist
Before coding Phase 1, perform a repository-level compatibility audit confirming actual public APIs, schemas, and event formats of:
- UniGov, UniMemory, UniVerify, UniExec, UniWatch, UniBus, UniSkill, and current UniForge package/migration conventions.
