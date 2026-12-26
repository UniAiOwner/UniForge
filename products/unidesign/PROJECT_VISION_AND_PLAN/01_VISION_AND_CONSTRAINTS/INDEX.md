# 01_VISION_AND_CONSTRAINTS — Vision, Personas & Constitutional Hard Constraints
**Project:** UniDesign  
**Architectural Layer:** `LAYER_1_DOMAIN`  
**Dimension Overview:** Core problem statement, target personas, non-goals, and non-negotiable architectural laws.

---

### Live Tasks in this Dimension
- [x] **P2.0-BASELINE-AUDIT** (`COMPLETED`): Baseline Audit and Execution Controls
- [x] **P2.1-TOKEN-SYSTEM** (`COMPLETED`): Canonical Warm Editorial Token System
- [x] **P2.2-UNIVERSAL-SHELL** (`COMPLETED`): Universal Application Shell
- [x] **P7-MILESTONE-01** (`COMPLETED`): Ecosystem Readiness and Governance
- [x] **P7.0-02** (`COMPLETED`): Reconcile P7.0 Adoption Charter

### Locked Project Constraints
- Adaptation cannot authorize transactions: UI events are intents; host/domain services own authorization.
- All adoption kits must include L0 continuity-preserving rollback mechanisms.
- All consumer integrations require explicit, per-product written authorization (P7.4-AUTH-CANDIDATE).
- Assistant is contextual and optional: must not displace primary work or be forced.
- Constitutional Law-000: Zero Shortcuts, Zero @Suppress allowed.
- Desktop expansion remains a NO-GO unless re-justified by concrete demand.
- Desktop expansion remains a NO-GO unless re-justified by concrete product demand.
- Desktop expansion remains a NO-GO unless re-justified with concrete demand.
- Extensions and themes must not bypass P3 validation or WCAG accessibility requirements.
- Extensions and themes must not bypass P3 validation, WCAG accessibility, or host authority.
- External developer preview is strictly blocked until P6-FU-01 (N >= 5 human-operator study) is completed and signed off.
- External preview (P7.6) is strictly gated by N >= 5 human-operator study completion and signed evidence.
- External rollout (P7.6) is strictly blocked until P6-FU-01 (N >= 5 human-operator study) is completed and signed off.
- Host products retain exclusive authority over business rules, permissions, inventory, and transaction persistence.
- L0 always works: core showcase tasks remain usable with no model, network, or adaptive service.
- Mobile is task-first: never scale desktop multi-column dashboards down mechanically.
- Native accessibility wins over pixel uniformity.
- No unauthorized access or modification of consumer repositories (e.g., UniRetail).
- No unauthorized access to consumer repositories (e.g., UniRetail) is permitted.
- No violet-dominant AI aesthetic.
- P6-FU-01 (human study N >= 5) must be completed before external rollout (P7.6) or broad expansion (P7.4+).
- P7.4 first-party adoption requires explicit, per-product written authorization.
- Preserve user state: selection, input, scroll, and stable record identity survive supported reflow and recreation.
- UniDesign SDK readiness (passing internal tests) does not constitute production qualification or ecosystem adoption.
- UniDesign must never modify or couple to consumer repositories (e.g., UniRetail) without explicit, per-product written authorization.
- UniDesign must never own host business rules, permissions, or transaction commits.
- UniDesign must never own or modify host business rules, permissions, or transaction logic.
- Universal Portability: Zero hardcoded project paths; dynamic relative workspace resolution.
- Use `./gradlew testDebugUnitTest --tests ...` for unit tests; never use `./gradlew test`.
- Validate UniDesign using local synthetic fixtures only; do not access or modify consuming product projects.
- Warm Editorial is canonical: warm porcelain/ivory canvas, sand surfaces, terracotta primary, peach support, sage/evergreen support, restrained marigold/coral status, deep neutral text.

### Modular Specifications in this Dimension
- [01_Core_Vision_and_Product_Philosophy.md](./01_Core_Vision_and_Product_Philosophy.md): Core Vision, Operating Philosophy & Continuity Layer
- [02_User_Personas_and_Shopfront_Reality.md](./02_User_Personas_and_Shopfront_Reality.md): User Personas, Shopfront Realities & Ground Constraints
- [03_Constitutional_Invariants_and_Laws.md](./03_Constitutional_Invariants_and_Laws.md): Constitutional Laws, Strict Engineering Rules & Invariants
- [04_System_Boundaries_and_Non_Goals.md](./04_System_Boundaries_and_Non_Goals.md): System Boundaries, Scope Limits & Explicit Non-Goals
