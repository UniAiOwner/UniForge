# P3 Privacy, Provenance, Redaction & Retention Policy

**Document version:** 0.1.0  
**Scope:** UniDesign Phase P3 (`P3.0.4`, `P3.2`, `P3.6.4`)  

## 1. Context Minimization & Sensitivity Classes
Only task-relevant, permitted context is admitted into `UXM` and `ExperienceProposal`:
- Allowed `sensitivity_class` values: `public_ui`, `task_scoped`, `host_capability`.
- Prohibited: `sensitive_trait`, `restricted`, demographic/behavioral profiling, or raw personal identifiers (`email`, `phone`, `patient_name`, `customer_ledger`).
- Every `ContextSignal` MUST declare `source`, `purpose`, `observed_at`, `expires_at`, `confidence`, and `permission_basis`.

## 2. Precedence & Opt-Out Semantics
Strict precedence order enforced by `ux-model.schema.json` and `p3_validator.py`:
1. `accessibility_platform` (`reduced_motion`, `font_scale`, `platform_support`, `window_class`)
2. `explicit_user` (`pinned_level`, `opt_out_inference`, `dismissed_proposal_ids`)
3. `host_constraints` (authoritative host state & `confirmation_envelope`)
4. `eligible_inferred` (non-expired `session_inferred` signals when `opt_out_inference == false`)
5. `defaults` (`L0` baseline)

When `explicit_preferences.opt_out_inference == true`, any proposal referencing a `session_inferred` signal is rejected with `P3_PRIVACY_POLICY_VIOLATION`.

## 3. Audit Redaction & Retention
- `audit-record.schema.json` stores **references only**: `proposal_id`, `task_ref_id`, `context_signal_refs`, `finding_codes`, `disposition`, and schema/catalogue/policy/validator versions.
- Raw user text (`desired_outcome`, `annotation_text`, free-text rationale) is **never** copied into `AuditRecord`.
- `audit_id` is derived deterministically via SHA-256 over canonical `(proposal_id, task_ref_id, disposition, finding_codes, recorded_at, validator_version)` so identical inputs reproduce the same audit ID without leaking PII.
- Retention: session-inferred signals expire at `expires_at`; audit records retain only non-PII structural metadata for reproducibility.
