# P6 Pillar Capability Inventory (Grounded in Actual Source)

| Pillar | Real Module / Entrypoint | Verified Public API | Adapter Readiness | Honest Limitations |
| :--- | :--- | :--- | :--- | :--- |
| **UniGov** | `unigov.auditor`, `unigov.sentinel` | `check_ecosystem_sync(consumer_project)`, `check_file_invariants(file_path, rel_path, ...)` | **IMPLEMENTED (Read/Policy Gate)** | No standalone HTTP/API `submit_design_proposal` endpoint in `unigov.auditor`; approval state must be supplied via explicit governance decision/client (fail-closed by default). |
| **UniSkill** | `uniskill.router` | `list_skills(category, db_path)`, `route_skills_for_task(task_description, top_k, db_path)` | **IMPLEMENTED** | Defaults to `/home/uniai/.unigov/state.db`; trust/provenance must be validated by adapter before execution. |
| **UniMemory** | `unimemory.engine` | `get_engine()` -> `UniMemoryEngine.recall(...)`, `.store_fact(...)` | **IMPLEMENTED** | Requires `UNICORTEX_BRAIN_MEMORY_DB` for isolated test DBs; adapter blocks unapproved/draft writes (`APPROVAL_REQUIRED`). |
| **UniVerify** | `univerify.gatekeeper` | `Gatekeeper().verify_code_with_evidence(...)`, `verify_file(...)`, `verify_bounds_safety(...)` | **IMPLEMENTED** | Verifies Python/bounds/loop obligations; Android Kotlin runtime invariants remain `UNVERIFIED`. |
| **UniExec** | `uniexec.runtime` | `build_default_compat_engine(...)` -> `CompatUniExecEngine.execute(ExecutionRequest, PolicyContext)` | **IMPLEMENTED (Contract + Bwrap)** | Live `bwrap` sandbox execution requires Linux user namespaces/host capability; never falls back to silent local subprocess. |
| **UniBus** | `unibus.bus` | `UniBus(db_path).publish_event(topic, payload, priority, event_id)` | **IMPLEMENTED** | Uses SQLite WAL / UDS IPC; payloads are bounded and stripped of secrets/raw source. |
| **UniWatch** | `uniwatch.watcher` | `audit_file(path, bus=None) -> FileWatchAuditResult` | **IMPLEMENTED** | Advisory file-level invariant/drift audit; never mutates artifacts. |
| **Sovereign Triad** | `sovereign_triad` | `SovereignTriadOrchestrator().audit_target(target_path)`, `verify_and_certify(target_path)` | **IMPLEMENTED** | Independent code/security audit; findings cannot self-approve UniGov gates. |
| **Deliberation** | `deliberation` | `UniCortexFrontalLobe().deliberate(topic, spec_or_code)`, `SovereignCouncilsEngine()` | **IMPLEMENTED** | Advisory trade-off analysis; recommendations never bypass UniGov approvals. |
| **UniReview** | `uniforge.unireview` | `UniReviewEngine().review_file(...)`, `.review_repo(repo_root)` | **IMPLEMENTED** | Deterministic quality scoring (`UQI`); never self-certifies or hides critical findings. |
| **Screen Studio** | `unigov.screen_renderer` | `extract_screen_blueprint(...)`, `render_screen_bundle(...)`, `build_screen_audit(...)` | **IMPLEMENTED (Thin Adapter)** | Static preview/blueprint rendering only; never treated as live Android device screenshot evidence. |
