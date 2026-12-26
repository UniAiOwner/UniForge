# UniDesign — Planning and Specification Index

**Version:** 1.0.0  
**Status:** Active repository documentation index  
**Last reconciled:** 2026-12-22

## Product north star

**UniDesign — The Adaptive Experience Architecture**

An independent, human-centred experience architecture based on Intent-Centric Experience Architecture (ICEA). It aims to help software understand intent, organize relevant context and adapt within predictable, explainable and user-governed boundaries.

UniDesign is not a UniForge subsystem and is not owned by UniCortex or any consuming product.

## Read in this order

1. [Master Plan](MASTER_PLAN.md) — strategic mandate, product boundaries, principles, phases and governance.
2. [Strategic Roadmap](ROADMAP.md) — P0–P7 sequence and phase gates.
3. [Architecture](ARCHITECTURE.md) — target subsystems, trust boundaries and staged implementation.
4. [Decision Register](DECISIONS.md) — accepted decisions and open questions.
5. [P2 Execution Plan](P2_EXECUTION_PLAN.md) — authoritative current operational plan.
6. [P3 Execution Plan](P3_EXECUTION_PLAN.md) — future plan; implementation gated on P2 exit.

## Normative design specifications

- [Visual Constitution](VISUAL_CONSTITUTION.md) — visual principles and invariants.
- [Visual System Specification](VISUAL_SYSTEM_SPECIFICATION.md) — visual roles, geometry, typography, layout and state rules.
- [Universal Experience Standard](UNIVERSAL_EXPERIENCE_STANDARD.md) — shared shell and experience grammar.
- [Component Architecture](COMPONENT_ARCHITECTURE.md) — component architecture and contracts.
- [Component Anatomy and State Matrix](COMPONENT_ANATOMY_STATE_MATRIX.md) — component anatomy, states and adaptation constraints.
- [Android Compose Contract Mapping](ANDROID_COMPOSE_CONTRACT_MAPPING.md) — native implementation mapping.
- [Core Component Contracts](../design/UNIDESIGN_COMPONENT_CONTRACTS.md) — current P2.3 API contracts.

## Research and supporting evidence

- [Prior-art research](PRIOR_ART_RESEARCH.md)
- [Protocol interoperability review](PROTOCOL_INTEROPERABILITY_REVIEW.md)
- [A2UI Android feasibility](A2UI_ANDROID_FEASIBILITY.md)
- [Human factors research](HUMAN_FACTORS_RESEARCH.md)
- [Visual laboratory](VISUAL_LAB.md)
- [Business Space Experience Blueprint](../design/BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md)
- [UniDesign Business Space Visual Target v1.0](../design/UNIDESIGN_BUSINESS_SPACE_VISUAL_TARGET.md)
- [Execution roadmap and gates](ROADMAP.md)
- [Decision register](DECISIONS.md)

Research documents inform decisions; they do not override accepted decisions or execution gates.

## Implementation tracking

- [Requirements traceability and backlog](../implementation/TRACEABILITY_AND_BACKLOG.md)
- [Canonical token registry](../../design/tokens/unidesign.tokens.json)
- [Android showcase source](../../app/src/main/java/com/unidesign/showcase/)

## Current status — 2026-12-22

- Current phase: **P2 — Core Design System, IN PROGRESS / NOT EXITED**.
- P2.1–P2.3 source implementation exists; qualification is still pending.
- P2.4 is gated on P2.3 qualification and formal exit.
- Emulator/device execution remains deferred by user instruction.
- P3 is a future contract/validation phase; no P3 implementation is authorized before P2 exit.

## Governance rules

- Master Plan governs strategic intent and phase order.
- P2/P3 execution plans govern their operational work packages and status.
- Domain-specific constitutions/specifications govern their normative contract.
- Decision Register records changes and unresolved questions.
- Source code does not silently override a normative contract.
- Report authored, executed, passed and manually qualified evidence separately.
- No merge, release or modification of `main` without explicit authorization.
