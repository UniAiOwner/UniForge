# UPIS Phase 6 Controlled Global Intelligence Governance Report

**Date:** 2026-12-08  
**Implementation:** `packages/unimemory/src/unimemory/project_intelligence/global_intelligence.py` backed by `.uniforge/registry/global_intelligence.db`

---

## 1. Opt-In Governance & Retention Policy
- **Deny-by-Default:** `ProjectRegistry.register_project()` does NOT enroll a project in global pattern sharing.
- **Explicit Authorization:** `authorize_project_sharing(project_id, actor_id, actor_type)` requires an authorized human/governor/founder actor and writes an auditable policy record into `global_sharing_policies`.
- **Withdrawal & Retention:** `withdraw_project_sharing()` revokes future submissions, transitions that project's contributions to `WITHDRAWN`, recalculates independent distinct contributors (`COUNT(DISTINCT contributor_digest)`), and automatically retires (`WITHDRAWN`) any global pattern dropping below `min_contributors` (`3`).

## 2. Sanitization & Re-Identification Safeguards
`sanitize_and_validate()` rejects any contribution containing:
- Known project IDs, project names, or project-root identifiers.
- POSIX or Windows file paths and source/config file extensions (`.py`, `.kt`, `.rs`, `.ts`, `.sql`, `.db`, `.md`, `.json`, `.yaml`).
- Secret tokens (`API_KEY`, `SECRET`, `PASSWORD`, `TOKEN`, `PRIVATE KEY`, OpenAI/GitHub PAT prefixes, `Bearer`).
- Emails, IPv4 addresses, raw code snippets (`def `, `class `, `import `, `SELECT `, `CREATE TABLE`), or insufficient descriptions (`< 12` chars).
- Internal contributor tracking uses a per-DB random salted SHA-256 `contributor_digest` that is NEVER returned by `query_global_patterns()`.

## 3. Lifecycle & Failure Isolation
- State progression: `CANDIDATE -> CLASSIFIED -> SANITIZED -> VALIDATED -> APPROVED -> AGGREGATED -> INDEXED` (or `REJECTED` / `WITHDRAWN`).
- Human-only `approve_and_aggregate()` required; per-project intelligence DBs (`recall_project_context`, `analyze_change_impact`, `simulate_architecture_change`, `analyze_requirement_traceability`) have zero runtime dependency on `global_intelligence.db` (empirically verified by corrupting `global_intelligence.db` and proving local analysis continues cleanly).
