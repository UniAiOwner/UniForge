# P2 Static Rule Catalog

All `22` implemented static rules in `verification/layer_audit.py` and `verification/accessibility.py`:

| Rule ID | Layer | Severity | Detection Method | Remediation | Limitations | Test Ref |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| `UD-L01-001` | L01 | HIGH/INFO | `ET.fromstring` on `AndroidManifest.xml` / presence | Fix manifest XML / add entry files | No runtime launch check | `test_layer_audit.py` |
| `UD-L01-002` | L01 | MEDIUM | `enableEdgeToEdge` in Activity `.kt` | Call `enableEdgeToEdge()` | Static string check only | `test_layer_audit.py` |
| `UD-L02-001` | L02 | HIGH | Token JSON / `Theme.kt` / theme key check | Add `design_tokens.json` & required themes | No dynamic runtime switch | `test_layer_audit.py` |
| `UD-L02-002` | L02 | HIGH | `json.loads` on `*token*.json` | Fix JSON syntax | Schema depth checked in P3 | `test_accessibility.py` |
| `UD-L03-001` | L03 | MEDIUM | `fontSize = <n>.dp` regex in `.kt` | Use `.sp` units | No `2.0x` overflow render | `test_accessibility.py` |
| `UD-L03-002` | L03 | MEDIUM | Currency UI missing `tnum` when required | Set `fontFeatureSettings = "tnum"` | Heuristic keyword scope | `test_accessibility.py` |
| `UD-L04-001` | L04 | MEDIUM | Inline `Row(` with `Text(` lacking `weight(` | Add `Modifier.weight(1f, fill=false)` | Single-line heuristic | `test_layer_audit.py` |
| `UD-L05-001` | L05 | HIGH | Multi-form-factor UDC missing adaptive container | Use `WindowSizeClass`/`BoxWithConstraints` | No tablet snapshot diff | `test_layer_audit.py` |
| `UD-L05-002` | L05 | MEDIUM | `TextField`/`OutlinedTextField` without `imePadding` | Add `Modifier.imePadding()` | No IME-open layout check | `test_layer_audit.py` |
| `UD-L06-001` | L06 | HIGH | Duplicate `composable("route")` | Deduplicate route names | Static route extraction | `test_layer_audit.py` |
| `UD-L06-002` | L06 | LOW | `predictive_back=true` without `BackHandler` | Add `PredictiveBackHandler` | Static symbol check | `test_layer_audit.py` |
| `UD-L07-001` | L07 | HIGH | Duplicate UDC `components[].id` | Assign unique component IDs | Gallery deferred to P5 | `test_layer_audit.py` |
| `UD-L08-001` | L08 | HIGH | UDC `states` missing from `.kt` sources | Handle all declared states | No process-death execution | `test_layer_audit.py` |
| `UD-L08-002` | L08 | MEDIUM | `ViewModel` without `SavedStateHandle` | Inject `SavedStateHandle` | Static presence only | `test_layer_audit.py` |
| `UD-L09-001` | L09 | HIGH | Clickable/Button explicit `<48.dp` size | Ensure `>=48.dp` bounds | Rendered hitbounds need ADB | `test_accessibility.py` |
| `UD-L10-001` | L10 | MEDIUM | `rememberInfiniteTransition` without reduced-motion guard | Guard with duration scale | Frame timing deferred to P5 | `test_layer_audit.py` |
| `UD-L11-001` | L11 | MEDIUM | `CAMERA` permission without rationale UI | Add permission rationale flow | Excluded if `L11` in `excluded_layers` | `test_layer_audit.py` |
| `UD-L12-001` | L12 | CRITICAL | `flag_secure=true` without `FLAG_SECURE` | Set `WindowManager.LayoutParams.FLAG_SECURE` | Screenshot block is runtime | `test_layer_audit.py` |
| `UD-L12-002` | L12 | HIGH | Word-boundary `\b(delete\|wipe\|reset)\b` without confirm dialog | Add `AlertDialog`/confirm | Word-boundary heuristic | `test_layer_audit.py` |
| `UD-L13-001` | L13 | HIGH | `IconButton` with `contentDescription = null` | Provide localized `contentDescription` | TalkBack order needs runtime | `test_accessibility.py` |
| `UD-L13-002` | L13 | HIGH/INFO | Token fg/bg `contrast_ratio()` vs UDC threshold; dynamic refs -> `UNVERIFIED` | Use `ensure_contrast` hex or runtime check | Scrim/alpha is `UNVERIFIED` | `test_accessibility.py` |
| `UD-L13-003` | L13 | MEDIUM | `Left`/`Right` arrangement/padding when `rtl_required=true` | Use `Start`/`End` | Visual RTL check in P5 | `test_accessibility.py` |
| `UD-L14-001` | L14 | LOW | `data class *UiState` missing `@Immutable`/`@Stable` | Annotate with `@Immutable` | Recomposition profile in P5 | `test_layer_audit.py` |
