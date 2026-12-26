# CRA-01 Audit D: Ecosystem Adapter Verification (Actual vs Claimed)

*Critical Note:* `uniforge ui integrations verify --json` reports `11/11 LIVE_OPERATIONAL` because all 11 target Python packages are importable and pass `module_available(...)` probes. Operation-by-operation readiness is classified strictly below:

| Adapter | Imported Module / Symbol | Verified Operations | Tests | Classification & Honest Limitation |
| :--- | :--- | :--- | :--- | :--- |
| `UniGovAdapter` | `unigov.auditor`, `unigov.sentinel` | `check_ecosystem_sync`, `check_file_invariants`, `submit_proposal`, `query_approval`, `enforce_approval_gate` | `test_unigov_approval_gates_fail_closed`, `test_p7_unigov_cross_scope_and_expired_approval_blocked` | `LIVE_OPERATIONAL` (sync/sentinel) + `CONTRACT_ONLY` (approval gate — no remote approval-queue endpoint; fail-closed explicit state). |
| `UniSkillAdapter` | `uniskill.router` | `list_skills`, `route_task`, `validate_skill_trust` | `test_uniskill_trust_validation_blocks_untrusted_skill` | `LIVE_OPERATIONAL` (local SQLite router; trust enforced). |
| `UniMemoryAdapter` | `unimemory.engine.get_engine` | `recall`, `submit_approved_knowledge` | `test_unimemory_blocks_unapproved_and_stores_approved_in_isolated_db` | `LIVE_OPERATIONAL` (isolated DB tested; blocks unapproved/no-provenance writes). |
| `UniVerifyAdapter` | `univerify.Gatekeeper` | `verify_bounds`, `verify_code`, `verify_file` | `test_univerify_uniexec_unibus_uniwatch_and_review_adapters` | `LIVE_OPERATIONAL` (Z3 bounds & Python Gatekeeper; Kotlin runtime `UNVERIFIED`). |
| `UniExecAdapter` | `uniexec.runtime.build_default_compat_engine` | `inspect_sandbox`, `execute_manifest` | `test_univerify_uniexec_unibus_uniwatch_and_review_adapters` | `CONTRACT_TESTED` / `BLOCKED` on host namespace privileges for live `bwrap`; never falls back to raw shell. |
| `UniBusAdapter` | `unibus.UniBus`, `EventPriority` | `publish_event` | `test_p7_unibus_nested_secret_and_idempotency_mutation_rejected` | `LIVE_OPERATIONAL` (16 KB bound, recursive secret scrub, idempotency). |
| `UniWatchAdapter` | `uniwatch.audit_file` | `audit_file`, `check_drift` | `test_univerify_uniexec_unibus_uniwatch_and_review_adapters` | `LIVE_OPERATIONAL` (read-only SHA-256 drift; zero mutation). |
| `SovereignTriadAdapter` | `sovereign_triad.SovereignTriadOrchestrator` | `audit_target`, `verify_and_certify` | `test_univerify_uniexec_unibus_uniwatch_and_review_adapters` | `LIVE_OPERATIONAL` (`self_approved=False`). |
| `DeliberationAdapter` | `deliberation.UniCortexFrontalLobe` | `deliberate` | `test_univerify_uniexec_unibus_uniwatch_and_review_adapters` | `LIVE_OPERATIONAL` (`authorization_granted=False`). |
| `UniReviewAdapter` | `uniforge.unireview.UniReviewEngine` | `review_file`, `review_repo` | `test_univerify_uniexec_unibus_uniwatch_and_review_adapters` | `LIVE_OPERATIONAL` (independent UQI scoring). |
| `ScreenStudioAdapter` | `unigov.screen_renderer` | `extract_blueprint`, `render_preview` | `test_univerify_uniexec_unibus_uniwatch_and_review_adapters` | `STATIC_ONLY` / `LIVE_OPERATIONAL` (static preview only; never live Android screenshot). |
