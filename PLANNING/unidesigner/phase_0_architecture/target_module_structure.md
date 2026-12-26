# Target Module Structure & Ownership Boundaries (`WS-07.1`)

## 1. Proposed Package Layout (`src/uniforge/ui_designer/`)

```text
src/uniforge/
├── design_engine.py              # Legacy compatibility facade (delegates to ui_designer)
├── cli.py                        # Preserves `uniforge design`; mounts `uniforge ui`
└── ui_designer/
    ├── __init__.py               # Public API exports (`UniUiDesigner`, `UniDesignContract`)
    ├── cli.py                    # `uniforge ui` Typer sub-application
    ├── core/
    │   ├── models.py             # Pydantic models (ProductContext, LayerFinding, AuditReport)
    │   ├── contracts.py          # UniDesignContract (UDC) schema & validator
    │   ├── registry.py           # Archetype, 14-layer & component registries
    │   └── designer.py           # Canonical `UniUiDesigner` orchestrator entrypoint
    ├── intelligence/
    │   ├── product_context.py    # Domain, workflow & form-factor classifier
    │   ├── research.py           # Curated doc ingestion (sandboxed) & provenance
    │   ├── design_learning.py    # Pattern card persistence & deduplication
    │   ├── visual_reference.py   # Reference screenshot/blueprint analyzer
    │   ├── composition.py        # Multi-screen topology & UDC synthesizer
    │   └── evolution.py          # Feedback & approved-pattern evolution
    ├── design_system/
    │   ├── color_engine.py       # WCAG 2.2 luminance, contrast_ratio, ensure_contrast
    │   ├── token_engine.py       # 4-tier W3C DTCG token compiler & validator
    │   ├── typography_engine.py  # Type scale, tabular numerals, font-scale rules
    │   └── component_registry.py # Atom/molecule/organism contracts
    ├── architecture/
    │   ├── layers.py             # Canonical L01..L14 definitions & applicability rules
    │   ├── navigation.py         # Nav graph, rail/bottom bar, deep links
    │   ├── screen_states.py      # Loading/Content/Empty/Error/Offline contracts
    │   └── adaptive_layout.py    # WindowSizeClass, insets, foldables
    ├── android/
    │   ├── theme_generator.py    # Color.kt, Type.kt, Motion.kt, Theme.kt
    │   ├── component_compiler.py # Reusable Compose atom/molecule/organism emitters
    │   ├── screen_generator.py   # Multi-screen MVI/UDF Compose screen emitter
    │   └── os_shell.py           # Splash, edge-to-edge, FLAG_SECURE templates
    ├── verification/
    │   ├── layer_audit.py        # 14-layer deterministic audit & evidence collector
    │   ├── accessibility.py      # Contrast, 48dp bounds, semantics, RTL checks
    │   ├── visual_qa.py          # Snapshot & diff orchestration via ScreenStudioAdapter
    │   └── performance.py        # Recomposition stability & benchmark checks
    ├── artifacts/
    │   ├── design_package.py     # Bundled UDC + tokens + specs + reports exporter
    │   └── audit_report.py       # JSON/Markdown certification report formatter
    └── adapters/
        ├── unigov_adapter.py     # UniGov task/approval + Screen Studio bridge
        ├── unimemory_adapter.py  # UniMemory + UPIS provenance-gated read/write
        ├── univerify_adapter.py  # UniVerify Gatekeeper & invariant bridge
        ├── uniexec_adapter.py    # Sandboxed execution for HTML fetch/Gradle/Playwright
        ├── unibus_adapter.py     # Event emission (`ui.*`)
        ├── uniwatch_adapter.py   # UI drift subscription
        ├── uniskill_adapter.py   # Skill discovery by L01..L14 tag
        ├── council_adapter.py    # Sovereign Triad + Deliberation bridge
        └── android_adapter.py    # Bridge to `uniforge.android_engine.AndroidEngine`
```

---

## 2. Import Rules & Acyclic Layering

- **Strict Internal Layer Order (Top -> Bottom):**
  1. `cli.py` -> `core.designer`, `artifacts`
  2. `core.designer` -> `intelligence`, `design_system`, `architecture`, `android`, `verification`, `artifacts`, `adapters`
  3. `intelligence`, `android`, `verification` -> `design_system`, `architecture`, `core.models`, `core.contracts`, `core.registry`
  4. `design_system`, `architecture` -> `core.models`, `core.contracts`
  5. `adapters` -> `core.models`, `core.contracts` + external `packages/*`
- **Forbidden Dependencies:**
  - `packages/*` MUST NEVER import `uniforge.ui_designer` (keeps `check_dependency_dag()` at `0` cycles).
  - `design_system/` and `architecture/` MUST NEVER import `android/`, `verification/`, or `adapters/`.
  - `intelligence/` MUST NEVER perform raw unsandboxed network/file writes outside `adapters/uniexec_adapter.py` and `design_learning.py`.
- **Test Organization (`tests/ui_designer/`):** Mirror subpackages (`test_contracts.py`, `test_14_layers.py`, `test_intelligence.py`, `test_android_compiler.py`, `test_visual_qa.py`, `test_pillar_adapters.py`) while keeping `tests/test_design_engine.py` green.
