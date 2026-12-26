# UniDesign — The Adaptive Experience Architecture

**Repository status:** Active Android-native validation programme  
**Current version:** 0.1.0-dev  
**Current phase:** P2 — Core Design System (CLOSED per [P2_EXIT_REVIEW.md](docs/implementation/P2_EXIT_REVIEW.md); cleared for P3 — Experience Intelligence)  
**Active branch:** `feature/unidesign-showcase-v0.1`

UniDesign is an independent, human-centred experience architecture. It extends beyond a theme or component library: its long-term direction is to organize software experiences around user intent and permitted context, validate declarative experience proposals, render them through native platform adapters and preserve human authority.

## Start here

- [Master Plan](docs/plan/MASTER_PLAN.md)
- [Strategic Roadmap](docs/plan/ROADMAP.md)
- [Architecture and trust boundaries](docs/plan/ARCHITECTURE.md)
- [Decision Register](docs/plan/DECISIONS.md)
- [Current P2 execution plan](docs/plan/P2_EXECUTION_PLAN.md)
- [P2 Exit Review](docs/implementation/P2_EXIT_REVIEW.md)
- [Planning index](docs/plan/README.md)

## Current P2 scope

- Warm Editorial semantic tokens and light/dark theme foundation.
- Universal Application Shell for compact, medium and expanded layouts.
- Governed semantic Compose components and catalogue.
- UniRetail dashboard, inventory and mobile POS reference workflows.
- Deterministic L0 baseline and bounded L1/L2 presentation demonstrations.
- Accessibility, localization, resilience, visual and performance qualification.
- UniMed second-domain portability proof.

P2 is a design-system foundation and validated showcase. It is not a production ERP, payment system, adaptive AI runtime or cross-platform SDK release.

## Architecture boundaries

- UniDesign owns experience standards, tokens, shell/component contracts and rendering/adaptation constraints.
- Compose owns Android rendering and interaction mechanics.
- Host products own business data, workflow state, permissions and transaction truth.
- Reasoning systems may propose experience changes; trusted validation constrains them.
- Host applications authorize consequential actions; host services execute and confirm them.
- No arbitrary model-generated executable UI or direct model-to-renderer authority.

## Design direction

Hybrid / Intelligent / Adaptive density with **Warm Editorial** visual language: warm ivory/porcelain and sand surfaces, terracotta primary, peach and sage/evergreen support, restrained semantic status colours and deep neutral typography. Violet is not the default brand or AI accent. See the [Visual Constitution](docs/plan/VISUAL_CONSTITUTION.md).

## Android build

Open in Android Studio with the Android SDK configured, or use the repository's Gradle wrapper/build setup. The connected UI-test task requires an Android emulator/device. Follow the [P2 execution plan](docs/plan/P2_EXECUTION_PLAN.md) for current verification status and gates.

## Current evidence boundary

Per [P2_EXIT_REVIEW.md](docs/implementation/P2_EXIT_REVIEW.md) and [MASTER_PLAN.md](docs/plan/MASTER_PLAN.md), **P2 (`P2.0–P2.9`) is recorded CLOSED** (2026-12-23): 45/45 device instrumentation tests on RMX3998 (Android 16 / API 36), 11/11 JVM unit tests, `:app:assembleDebug`, `tools/validate_design_tokens.py` (29 light / 27 dark color roles, 28 contrast pairs), and `git diff --check` pass. P3 — Experience Intelligence (`P3.0–P3.8`) is cleared to begin.

Scope remains the UniDesign Showcase and synthetic Business Space; no production readiness, live business integration, or cross-platform conformance is claimed.
