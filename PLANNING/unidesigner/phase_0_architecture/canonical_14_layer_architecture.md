# Canonical 14-Layer UI Engineering Architecture (`WS-04`)

## 1. Evidence & Status Model

Every layer check produces an evidence-backed record with `layer_id`, `status`, `tool`, `file_path`, `line`, `severity`, `evidence`, and `remediation`:

| Status | Meaning & Rules |
| :--- | :--- |
| `PASS` | Required static and/or runtime checks passed with traceable evidence. |
| `WARN` | Partial implementation or non-blocking best-practice gap. |
| `FAIL` | Confirmed engineering, accessibility, or security violation. |
| `NOT_APPLICABLE` | Excluded **only** with documented justification in UDC (e.g., `L11` on a pure calculator). |
| `UNVERIFIED` | Check could not execute (e.g., no ADB device or Gradle environment). **Never treated as `PASS`.** |

**Invariant:** Static source scanning (`AST` / `rg` / regex) NEVER certifies runtime behavior (`recomposition`, `TalkBack focus`, `frame timing`, or actual rendered contrast over scrims). Static checks emit `static_pass` + `runtime=UNVERIFIED` until P5 runtime verification runs.

---

## 2. Canonical 14-Layer Specification (`L01`–`L14`)

| Layer | Purpose & Scope | Required Capabilities | Platforms | Static Verification | Runtime Verification | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **L01 — OS Shell & Brand Entry** | App entry, cold start, splash, icons, edge-to-edge, system bars, cutouts | `installSplashScreen()`, `enableEdgeToEdge()`, adaptive icon XML, cutout mode | Android (primary), Desktop | Manifest/Activity AST check for `enableEdgeToEdge` & splash | Cold-start screenshot & cutout overlap check | Zero clipped system bars; splash transitions cleanly |
| **L02 — Design Token Architecture** | 4-tier W3C DTCG tokens (primitive, semantic, component, theme), polarity, dynamic color | Light/dark parity, brand-preserving dynamic color fallback, schema version | Android, Web, CLI | DTCG JSON schema + contrast pair validation (`>=4.5:1`) | Theme switch visual diff | 0 broken token refs; all semantic pairs pass WCAG |
| **L03 — Typography & Optical Hierarchy** | Type scale, weights, tabular numerals (`tnum`), dynamic font scaling, overflow | `fontFeatureSettings = "tnum"` on numeric/currency, `sp` scaling, `maxLines`/ellipsize | Android, Web | AST check for `tnum` on price/balance + `sp` usage | `2.0x` font-scale screenshot test | Zero truncated currency or overlapping labels at `2.0x` |
| **L04 — Spatial Geometry & Layout Physics** | 4dp/8dp grid, shape/corner scale, density, alignment, anti-starvation | Context-aware `Modifier.weight(1f, fill=false)` in flexible `Row`s, consistent `RoundedCornerShape` | Android, Web | Compose AST check for unbounded `Row` children | Multi-width layout overflow test | 0 horizontal text starvation or off-grid spacing |
| **L05 — Adaptive Form Factors & Insets** | Compact/Medium/Expanded `WindowSizeClass`, tablets, foldables, `WindowInsets`, IME, rotation | `BoxWithConstraints` / `WindowSizeClass`, `imePadding()`, `navigationBarsPadding()`, fold posture | Android, Web | AST check for inset modifiers on scrollable/bottom CTAs | Phone + Tablet + IME-open snapshot tests | Zero obscured inputs under IME or nav bar |
| **L06 — Navigation & Information Topology** | Nav graph, Bottom Bar vs Rail, nested graphs, backstack, deep links, predictive back | Explicit destination contracts, auth-gated deep links, `PredictiveBackHandler` | Android, Web | Destination graph completeness & deep-link URI audit | Navigation flow & backstack restoration UI test | 0 orphan routes; predictive back & deep links pass |
| **L07 — Component Library Anatomy** | Atoms, molecules, organisms, inputs, controls, containers, feedback, variants | Reusable Compose components bound to UDC component contracts | Android, Web | Component contract & variant coverage check | Interactive component state gallery snapshot | All UDC components expose required states/variants |
| **L08 — Screen State & Lifecycle** | `Loading`, `Content`, `Empty`, `Error`, `Offline`, `Partial`, process death, restoration | Sealed `UiState`, `SavedStateHandle`, retry/recovery CTA, offline banner | Android, Web | Sealed state exhaustiveness & `SavedStateHandle` check | Process-death & offline-toggle UI test | Every screen handles all UDC-declared states |
| **L09 — Touch Ergonomics & Haptics** | `>=48dp` touch targets, thumb zone, gestures, focus, keyboard nav, haptics | `minWidth/minHeight >= 48.dp` (`defaultMinSize`), `HapticFeedback`, focus order | Android, Desktop | Compose modifier bound check + ADB `uiautomator` XML bounds | TalkBack / keyboard traversal test | 0 interactive controls `<48dp` |
| **L10 — Motion & GPU Surfaces** | Spring physics, transitions, gesture motion, surface effects, reduced motion | `spring()` specs, `prefers-reduced-motion` / animator duration scale guard | Android, Web | Check for reduced-motion branch & non-blocking shaders | Jank / frame-drop check during transition | 0 unguarded infinite animations; smooth transitions |
| **L11 — Media & Hardware UI** | CameraX, scanner/QR/barcode, image loading, permissions, sensors, charts, receipts | Permission rationale UI, Coil/AsyncImage placeholders, hardware fallback | Android | Permission flow & hardware abstraction check | Mocked camera/scanner & chart render test | Graceful denied-permission state; `N/A` if unused |
| **L12 — Security & Privacy UX** | Sensitive data masking, auth/biometrics, `FLAG_SECURE` policy, destructive confirmation | Threat-model-driven `FLAG_SECURE` on auth/ledger/PIN screens, confirm dialogs | Android, Web | Policy check against UDC `security.sensitive_screen` | Screenshot-block verification on sensitive screens | Policy-matched `FLAG_SECURE` + destructive confirm |
| **L13 — Accessibility & i18n** | TalkBack, `contentDescription`, contrast, color-blind safety, RTL, localization, dynamic type | Non-null semantics on icon buttons, `Arrangement`/`Alignment` RTL-safe (`Start`/`End`) | Android, Web | Contrast math + `contentDescription` + `Left`/`Right` RTL lint | Semantics tree test + RTL (`ar`/`ur`) + `2.0x` scale | 0 unlabeled interactive icons; 0 RTL regressions |
| **L14 — Performance & Visual QA** | Recomposition stability, frame timing, Macrobenchmark, Baseline Profiles, screenshot tests | `@Immutable`/`@Stable` state models, Roborazzi/Paparazzi tests, `baseline-prof.txt` | Android | Stability annotation & screenshot test presence check | Macrobenchmark + Roborazzi/Paparazzi diff pass | Zero visual regression diffs; target frame budget met |
