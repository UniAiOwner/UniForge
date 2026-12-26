# P6 Pillar Integration Specifications (WS-04 to WS-14)

| Pillar | Adapter File | Real Target API | Key Guardrails |
| :--- | :--- | :--- | :--- |
| **UniGov** | `adapters/unigov.py` | `unigov.auditor.check_ecosystem_sync`, `unigov.sentinel.check_file_invariants` | Fail-closed approval gate (`PENDING`/`REJECTED` blocks); `auto_approved=False`. |
| **UniSkill** | `adapters/uniskill.py` | `uniskill.router.list_skills`, `route_skills_for_task` | Rejects untrusted manifests (`POLICY_REJECTED`) and missing DBs (`TARGET_UNAVAILABLE`). |
| **UniMemory** | `adapters/unimemory.py` | `unimemory.engine.get_engine()` (`.recall`, `.store_fact`) | Zero direct SQLite writes; blocks unapproved writes (`APPROVAL_REQUIRED`) and missing provenance (`POLICY_REJECTED`). |
| **UniVerify** | `adapters/univerify.py` | `univerify.Gatekeeper` (`.verify_bounds_safety`, `.verify_code`, `.verify_file`) | Checks `res.is_passed`; failed invariants return `VERIFICATION_FAILED`. |
| **UniExec** | `adapters/uniexec.py` | `uniexec.runtime.build_default_compat_engine` | Enforces `sandbox_allowed` policy; never falls back to raw local subprocesses. |
| **UniBus** | `adapters/unibus.py` | `unibus.UniBus.publish_event` | Topic must start with `ui.`; scrubs sensitive keys; caps payload at 16 KB; idempotent `event_id`. |
| **UniWatch** | `adapters/uniwatch.py` | `uniwatch.audit_file` | Read-only drift & hash verification (`mutated=False`). |
| **Sovereign Triad** | `adapters/sovereign_triad.py` | `SovereignTriadOrchestrator.audit_target`, `.verify_and_certify` | Independent findings; `self_approved=False`. |
| **Deliberation** | `adapters/deliberation.py` | `UniCortexFrontalLobe.deliberate` | Advisory only (`authorization_granted=False`). |
| **UniReview** | `adapters/unireview.py` | `UniReviewEngine.review_file`, `.review_repo` | Independent UQI scoring; never suppresses critical findings. |
| **Screen Studio** | `adapters/screen_studio.py` | `unigov.screen_renderer` (`extract_screen_blueprint`, `render_screen_bundle`) | Thin adapter (`is_live_android_screenshot=False`). |
