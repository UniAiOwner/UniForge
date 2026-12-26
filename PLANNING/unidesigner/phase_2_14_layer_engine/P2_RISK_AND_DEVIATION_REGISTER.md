# P2 Risk and Deviation Register

## 1. Deviations from P0/P1
- **Golden Fixtures Embedded Inline in `test_layer_audit.py` / `test_accessibility.py`:** Instead of static directories under `tests/ui_designer/fixtures/`, `tmp_path` fixture builders construct compliant, broken, empty, and symlink-escape Android trees deterministically per test.

## 2. Reassessed Risks (`R-06`, `R-07`, `R-09`, `R-11`, `R-13`)
- **R-06 (Incorrect Accessibility PASS):** Mitigated — `runtime_status` stays `UNVERIFIED`; dynamic color refs emit `UNVERIFIED`.
- **R-07 (Static False Positives):** Mitigated — caught and fixed `UD-L12-002` `"reset"` substring false positive on `fontFeatureSettings` via `\b(?:delete|wipe|reset)\b`. Static pattern heuristics remain documented as conservative scans rather than full Kotlin AST parsing.
- **R-09 (Runtime Behavior Missed Statically):** Mitigated — `AuditReport.overall_status` stays `UNVERIFIED` whenever UDC requires runtime/visual checks until P5 executes.
- **R-11 (Device & OS Fragmentation):** Static `WindowSizeClass`/`imePadding`/`enableEdgeToEdge` checks active; multi-device rendering deferred to P5.
- **R-13 (Security/Privacy UX):** `UD-L12-001` enforces `FLAG_SECURE` when `security_privacy.flag_secure=true`.
