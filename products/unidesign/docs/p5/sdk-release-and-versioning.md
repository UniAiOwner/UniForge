# P5.6 — UniDesign Platform SDKs: Developer Guide & Versioning Policy

**SDK Release Candidate:** `0.1.0`  
**Supported Targets:** `android_compose` (`com.unidesign.sdk.android.UniDesignAndroidSdk`), `web_react` (`@unidesign/web-sdk`)

## 1. Quickstart
- **Android (Kotlin / Compose):**
  ```kotlin
  val sdk = UniDesignAndroidSdk(catalogueJson)
  val session = sdk.initialSession(ContinuityState("task-01", null, "", 0, 0f))
  val (decision, updated) = sdk.applyProposal(session, runtimeInput)
  ```
- **Web (TypeScript):**
  ```ts
  import { evaluateWebProposal, revertWebToL0 } from './sdk/web/src/adapter.ts';
  const decision = evaluateWebProposal(input, currentState);
  ```

## 2. Regenerating Shared Contracts
Whenever `specs/` or `design/tokens/unidesign.tokens.json` updates:
```bash
/home/uniai/.local/venv314/bin/python tools/generate_shared_contracts.py
```
`tools/test_p5_cross_platform_conformance.py` fails if `sdk/web/src/generated_contracts.ts` drifts from the generator.

## 3. Semantic Versioning & Deprecation Policy
- **Major (`X.0.0`):** Breaking schema, capability, or `L0` fallback changes; unknown major versions fail closed (`VERSION_MISMATCH`).
- **Minor (`0.X.0`):** Additive optional fields or newly registered components.
- **Deprecation:** Components marked `deprecated` remain rejected in strict runtime admission; consumers receive `REGISTRY_REJECTED` and retain `L0`.
