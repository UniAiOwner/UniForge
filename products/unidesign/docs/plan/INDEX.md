# UniDesign — Canonical Plan Index

This directory contains the complete planning/specification set migrated from the temporary UniDesign planning workspace in UniForge-2.0.

## Provenance

- Source repository: https://github.com/UniAiOwner/UniForge-2.0
- Source path: `PLANNING/UNIUI_DESIGN_PLAN/`
- Source branch: `docs/uniui-design-plan-v0`
- Source PR: https://github.com/UniAiOwner/UniForge-2.0/pull/12
- Source head at migration: `764796bedbe3a199a2d87419394604b797b50d42`
- Destination repository: https://github.com/UniAiOwner/UniDesign
- Destination branch: `feature/unidesign-showcase-v0.1`

The original documents have been copied without intentionally rewriting their contents. Draft labels, approval states, research dates, caveats and open validation items remain as authored. Migration does not convert draft proposals into approved production decisions.

## Canonical documents

- [README — plan overview](README.md)
- [Master Plan](MASTER_PLAN.md)
- [Master Execution Blueprint — P0–P7 sub-phases, dependencies and gates](UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md)
- [Architecture](ARCHITECTURE.md)
- [Visual Constitution](VISUAL_CONSTITUTION.md)
- [Visual System Specification](VISUAL_SYSTEM_SPECIFICATION.md)
- [Visual Laboratory](VISUAL_LAB.md)
- [Business Space Experience Blueprint](../design/BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md)
- [UniDesign Business Space Visual Target v1.0](../design/UNIDESIGN_BUSINESS_SPACE_VISUAL_TARGET.md)
- [Component Architecture](COMPONENT_ARCHITECTURE.md)
- [Component Anatomy & State Matrix](COMPONENT_ANATOMY_STATE_MATRIX.md)
- [Android Compose Contract Mapping](ANDROID_COMPOSE_CONTRACT_MAPPING.md)
- [Human Factors Research](HUMAN_FACTORS_RESEARCH.md)
- [Prior Art Research](PRIOR_ART_RESEARCH.md)
- [Protocol Interoperability Review](PROTOCOL_INTEROPERABILITY_REVIEW.md)
- [A2UI Android Feasibility](A2UI_ANDROID_FEASIBILITY.md)
- [Decision Register](DECISIONS.md)
- [Roadmap](ROADMAP.md)
- [P2 Execution Plan](P2_EXECUTION_PLAN.md)
- [P3 Experience Intelligence Execution Plan](P3_EXECUTION_PLAN.md)
- [P2 Exit Review](../implementation/P2_EXIT_REVIEW.md)

## Ownership and authority

**UniDesign is an independent product and architecture.** UniForge-2.0 was only the temporary planning workspace; it is not the owner or runtime parent of UniDesign.

The Android Compose Showcase is the first native validation surface. It is intentionally smaller than the full master plan. The implementation must progressively satisfy the specifications; the existence of a document or prototype is not evidence that a capability is complete.

## Current implementation boundary

- Native Android Jetpack Compose showcase.
- Semantic tokens and theme mapping.
- Small semantic component foundation and adaptive business dashboard.
- Stable L0 baseline; bounded L1 suggestion presentation.
- No production adaptive runtime, A2UI dependency, custom protocol, arbitrary generated executable UI, or business/transaction authority in the design system.

## Governance

- Preserve the distinction between approved direction, draft specification, research hypothesis and implementation evidence.
- Record changes through versioned decisions and migration notes.
- Validate accessibility, contrast, responsiveness, state preservation, security and performance before claiming conformance.
- Host applications retain business state, authorization and transaction authority.
- No merge or release is implied by the document migration.

## Visual reference

The user-approved **UniDesign Adaptive Business Dashboard** is the visual north star for Hybrid / Intelligent / Adaptive density. The reference is a directional artefact, not a universal screen template. Its saved reference image remains separately available in the ChatGPT reference-image context; this file records the reference's role but does not embed the binary image.
