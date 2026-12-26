# P2 Status Aggregation Specification

1. **Layer Applicability:** If `layer_id` is in `contract.architecture.excluded_layers` (with `>=8` char justification enforced by UDC v1.0), `applicable=False`, `status=NOT_APPLICABLE`, `static_status=NOT_APPLICABLE`, `runtime_status=NOT_APPLICABLE`.
2. **Per-Layer Static Aggregation (`_aggregate_static_status`):** Precedence: `FAIL > UNVERIFIED > WARN > PASS`. When zero findings are emitted, status is `PASS` only if supported files were inspected, else `UNVERIFIED`.
3. **Per-Layer Runtime Status:** Always `UNVERIFIED` in P2 static audit (deferred to P5).
4. **Overall Audit Aggregation (`AuditReport`):**
   - `static_overall_status`: `UNVERIFIED` if 0 supported files; otherwise precedence `FAIL > UNVERIFIED > WARN > PASS` across applicable layers.
   - `runtime_overall_status`: `UNVERIFIED`.
   - `overall_status`: `FAIL` if `static_overall_status == FAIL`; else `UNVERIFIED` whenever UDC requires `visual_regression` or `runtime_ui_test` (since runtime is unverified) or `static_overall_status == UNVERIFIED`; else `WARN` / `PASS`.
