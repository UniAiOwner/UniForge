# P10.0 Baseline & Architecture Gap Analysis

- **Reused P9 Baseline:** `ApplicationContract`, `ScreenGraphEngine`, `TokenEngine`, `ComponentCompiler`, `ScreenStateCompiler`, `SafeSourceWriter`, `LayerAuditEngine`, `AndroidBuildGate`.
- **Carried-Forward P9 Findings Status:**
  - `L01` `WARN(1)` / `L05` `WARN(2)`: `CARRIED_FORWARD` (static heuristic checks in `layer_audit.py`).
  - Runtime TalkBack & Macrobenchmark: `UNVERIFIED` (`CARRIED_FORWARD`).
  - Physical printed GS1 scan (P8): `NOT_APPLICABLE` to P10 scope (`CARRIED_FORWARD` in P8).
- **P10 Gaps Closed:** Device environment profiling, deterministic layout decisions, `NavigationRail` on `>=600dp`, `supportingPane` two-pane on `>=840dp`, `widthIn(max = maxContentDp.dp)`, `ThemeModePreference` + `dynamicColor` fallback, and `heading()` semantics.
