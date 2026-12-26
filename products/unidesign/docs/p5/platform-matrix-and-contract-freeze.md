# P5.0 — Platform Matrix & Contract Freeze

**Phase:** P5.0 (Platform Matrix and Contract Freeze)  
**Contract Version:** `0.1.0`  
**Governing Specs:** `specs/**/*.schema.json`, `design/tokens/unidesign.tokens.json`, `docs/p4/p4-exit-report.md`

---

## 1. Supported Platform Matrix

| Platform ID | Target Runtime | Status in P5 | Fallback Guarantee |
|---|---|---|---|
| `android_compose` | Kotlin 2.x + Jetpack Compose (`com.unidesign.sdk.android`) | **Primary (Supported)** | Fail-closed to `L0` (`Arrangement.Workbench`) preserving `ContinuityState`. |
| `web_react` | TypeScript / React (`sdk/web`) | **Secondary (Supported)** | Unsupported components or capabilities explicitly degrade to `L0` baseline; never weaken accessibility or host authority. |
| `desktop` | Linux/JVM Compose Desktop or Rust/WGPU | **Deferred (NO-GO in P5.4)** | Re-evaluated only when a concrete product consumer requires Desktop. |

---

## 2. Cross-Platform Semantic Freeze (`0.1.0`)
1. **Single Source of Truth:** All platform SDKs derive their enums, component IDs, capability bounds, and token names from `specs/` and `design/tokens/unidesign.tokens.json` via `tools/generate_shared_contracts.py`.
2. **No Pixel-Identical Mandate:** Adapters preserve semantic meaning, accessibility invariants (`reduced_motion`, `font_scale`, focus/labels), and fail-closed `L0` behavior while allowing native platform presentation.
3. **Explicit Capability Reporting:** If a registered component does not list the target `platform_id` in `platform_support` (e.g., `android_compose`-only components on `web_react`), the adapter MUST reject/degrade cleanly to `L0` (`PLATFORM_UNSUPPORTED`).
