# Screen Studio — Antigravity Handover

**Goal:** finish and qualify UniForge Screen Studio so a developer can inspect a real Jetpack Compose screen on the host without a physical phone or booted emulator. Keep all work inside UniForge's Screen Studio tooling and an isolated test adapter; do not edit UniRetail or another product's business/UI implementation.

## Verified current state

- `screen-render` defaults to real host-side capture and must not silently present a synthetic wireframe as a real render.
- Real capture is routed through a screen-bound Roborazzi/Robolectric test contract. Paparazzi is verify-only. Synthetic wireframes are explicit and labelled.
- Capture output is isolated per screen/run and protected against source/output aliasing. Preview serving is constrained to the generated preview file.
- Profile matrix exists: compact 360×800, standard 393×873, large 432×960, landscape 800×360, tablet 960×600, and 599/600/839/840 dp breakpoint probes.
- Profile/theme/inset inputs are passed to adapters as environment metadata. Adapter claims are only reported; they are not independently proved. Insets remain unverified.
- A generated adapter is a TODO/ignored template, not proof of capture. The actual Android project has not yet been shown to invoke the target composable and write the requested PNG.
- A static Android toolchain reference lane exists (Kotlin 2.5.0, AGP 9.4.0, Gradle 9.6, JDK 17, Compose BOM 2026.09.00, compileSdk 37). This is a comparison reference only: do not upgrade or mutate the target project's toolchain to match it.
- Code-level checks previously reported clean `git diff --check` and Python AST parsing. No end-to-end Android capture or visual comparison has been verified. Treat implementation as **partially complete; capture acceptance pending**.

## Remaining DAG

1. **SS-HO-01 — Inspect target Android project and pin its actual toolchain** (no edits). Record Gradle wrapper, AGP, Kotlin, JDK, Compose compiler/plugin and relevant test modules. Compare with the reference lane and report compatibility gaps without upgrading anything.
2. **SS-HO-02 — Build the real screen adapter** (depends on 01). Add one `*SnapshotTest.kt` in the target Android test module. It must instantiate the exact requested screen composable with representative deterministic UI state/fakes, use Roborazzi + Robolectric, read `UNIFORGE_SCREEN_STUDIO_OUTPUT`, and save the captured PNG exactly there. Do not use a physical device or emulator.
3. **SS-HO-03 — Apply and verify render profiles** (depends on 02). Map width, height, density, orientation, theme, font scale and insets to the actual Robolectric configuration. Emit adapter-applied metadata only for values actually set. Mark unsupported values explicitly; never treat an environment variable alone as proof.
4. **SS-HO-04 — Run the end-to-end Screen Studio command** (depends on 02–03). Use `unigov screen-render <exact target Screen.kt> --profile <profile> --engine roborazzi`; confirm exit code, PNG path/dimensions, metadata and that the image depicts the exact target composable. Cover at least standard and compact profiles; include one wide/tablet profile if the screen supports it.
5. **SS-HO-05 — Inspect output and close acceptance gaps** (depends on 04). Review the actual PNG, verify profile/state evidence and failure behaviour, then run focused adapter/module checks and relevant Screen Studio tests. Do not update goldens/baselines as a side effect. Report anything that still needs human visual judgment.
6. **SS-HO-06 — Final handover evidence** (depends on 05). Record exact commands, toolchain, screenshot paths, test results, limitations and remaining tasks in UniForge RAG/DAG. Do not claim 9.9 or completion unless the real capture and checks pass.

## Guardrails

- No emulator installation/boot and no physical phone requirement for the host renderer's core acceptance.
- No synthetic result may satisfy the real-render gate.
- No broad test-suite claims from focused tests; report exact scope and results.
- Preserve all unrelated dirty files and user changes. Do not reset, checkout, clean, or overwrite them.
- Keep the reference toolchain lane read-only. Any necessary compatibility change must be a separate, evidence-backed proposal.

## First action for Antigravity

Start with SS-HO-01. Inspect repository state and the exact Android project/test module that owns the target screen; then proceed through the dependency chain. If no target Android project/screen can be identified from the current workspace, stop and report the precise missing path instead of inventing an adapter.
