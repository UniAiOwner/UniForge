# P3 Deterministic Validation Pipeline & Quality Metrics

**Document version:** 0.1.0  
**Reference implementation:** `tools/p3_validator.py` (`VALIDATOR_VERSION = "0.1.0"`)  

## 1. Pipeline Stages (Fail-Closed)
Every call to `validate_experience_proposal(proposal, intent, uxm, catalogue, platform_context, now)` executes in strict deterministic order:

1. **Structural Guard (`MAX_JSON_DEPTH = 16`, `MAX_PAYLOAD_BYTES = 262_144`):** Rejects non-object, deeply nested, or oversized fuzz payloads with `P3_SCHEMA_INVALID`.
2. **JSON Schema & Format Validation (`Draft202012Validator` + `FormatChecker`):** Validates `intent`, `uxm`, and `proposal` (and nested `operation` items), including `date-time` format and `additionalProperties: false`.
3. **Version Compatibility Gate (`P3-INV-13`):** Verifies `catalogue_version` major matches `catalogue["catalogue_version"]` and `policy_version` major matches `SUPPORTED_POLICY_MAJOR (0)`; mismatches fail closed with `P3_VERSION_UNSUPPORTED`.
4. **Intent Correlation & Clarification:** Verifies `proposal["intent_id"] == intent["intent_id"]`. If `intent.lifecycle_status` is `ambiguous`, `needs_clarification`, or `unsupported`, returns `NEEDS_CLARIFICATION` (`P3_INTENT_CLARIFICATION_REQUIRED`, `fallback_level = "L0"`, `normalized_operations = []`).
5. **Temporal, Session & Privacy Checks:** Rejects expired proposals, `expires_at <= created_at`, previously dismissed `proposal_id`s, missing/expired `context_signal_refs`, `opt_out_inference` violations (`P3_PRIVACY_POLICY_VIOLATION`), and disallowed `sensitivity_class`.
6. **Preference Precedence & Accessibility Gate:** Enforces `pinned_level` (`P3_EXPLICIT_PREFERENCE_CONFLICT`), prohibits `layout_reorder` when `reduced_motion == true`, and prohibits `Compact` variant when `font_scale >= 1.5` (`P3_A11Y_CONSTRAINT_VIOLATION`).
7. **Authority & Confirmation Boundary:** Rejects `host_outcome_handoff.authoritative_status == "host_confirmed"` and mismatched/denied/expired `confirmation_envelope` (`P3_FORBIDDEN_AUTHORITY_MUTATION`).
8. **Catalogue, Capability & Platform Gate:** Verifies each operation's `target_component_id` exists, is `active`, has `shared_conformance_evidenced == true`, supports `target_platform`, allows `op_type`, allows `max_experience_level`, allows every parameter key (`allowed_properties`), and never touches `protected_properties`.
9. **Bounded Restriction (`ACCEPT_WITH_RESTRICTIONS`):** On `compact` window class, at most 1 `prioritize` operation is retained; secondary `prioritize` operations are stripped with a `warning` finding (`P3_A11Y_CONSTRAINT_VIOLATION`) and `normalized_operations` contains only the safe bounded subset.
10. **Output Self-Validation & Fail-Closed Exception Handler:** Validates both `ValidationReport` and `AuditRecord` against their schemas; any internal exception returns `VALIDATOR_UNAVAILABLE` with `fallback_level = "L0"` and `normalized_operations = []`.

## 2. Quality Indicators (`P3.6.6`)
| Metric | Definition | Target |
|---|---|---|
| Schema validity rate | Valid fixtures accepted / total valid schema fixtures | 100% |
| Adversarial rejection rate | Adversarial/invalid fixtures rejected or clarified / total adversarial | 100% |
| Validator determinism | Identical `(report, audit)` across repeated runs with identical inputs | 100% |
| False acceptance count | Invalid/unsafe fixtures returning `ACCEPT` | 0 |
| Fallback correctness | Non-accepted outcomes returning `fallback_level == "L0"` & empty ops | 100% |
