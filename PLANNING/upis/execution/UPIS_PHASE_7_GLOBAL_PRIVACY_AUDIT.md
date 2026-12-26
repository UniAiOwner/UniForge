# UPIS Phase 7 Global Intelligence Privacy & Re-Identification Audit

**Protocol:** UADP v1.0  
**Module Scope:** `packages/unimemory/src/unimemory/project_intelligence/global_intelligence.py`  
**Activation Status:** **FOUNDER-GATED — ZERO REAL PROJECTS OPTED IN**

---

## 1. Privacy & Governance Controls Verified
1. **Deny-by-Default Sharing Gate:** `global_sharing_policies` requires explicit `authorize_project_sharing(..., actor_type in {"human", "governor", "founder"})`. Unregistered or unauthorized projects raise `GlobalGovernanceError`.
2. **Cross-Separator & Internal Identifier Blocking (`sanitize_and_validate`):**
   - `_forbidden_project_tokens()` expands project IDs and names across `_`, `-`, and space variants (e.g. `alpha_pay_service` blocks `"alpha pay service"` and `"alpha-pay-service"`).
   - `_INTERNAL_ID_OR_HASH_PATTERN` blocks internal artifact/event IDs (`evt_*`, `prop-*`, `kn-*`, `src-*`, `gcontrib-*`) and 32–64 char hex digests.
   - Existing blockers enforce rejection on secrets (`api_key`, OpenAI/GitHub/Google API key prefixes), file paths, raw code constructs (`def `, `class `, `SELECT ... FROM`), emails/IPs, disallowed categories, and short/vague descriptions.
3. **Minimum Contributor Threshold (`k >= 3`):** Patterns remain `PENDING_THRESHOLD` and invisible to `query_global_patterns()` until at least 3 distinct salted `contributor_digest` projects contribute and receive human approval.
4. **Cascading Withdrawal (`withdraw_project_sharing`):** Marks all contributions from the project's `contributor_digest` as `WITHDRAWN`, re-counts surviving distinct contributors, and immediately transitions any active `APPROVED`/`INDEXED` pattern dropping below `min_contributors` to `WITHDRAWN`.
5. **Global Outage Isolation:** Corrupting `global_intelligence.db` leaves local `ProjectIntelligenceEngine` operations (`sync_project_knowledge`, `analyze_change_impact`, `recall_project_context`, `analyze_requirement_traceability`) 100% functional.

## 2. Residual Re-Identification Risk & Founder Decision Package
- **Identified Residual Risk (Low-to-Medium if enabled across small teams):** Even with regex sanitization and `k >= 3`, highly specific architectural prose from a small set of internal projects (`3` projects) could remain stylistically recognizable to internal engineers if free-text descriptions are overly detailed.
- **Recommended Founder Policy Options Before Real Opt-In:**
  1. Keep Global Intelligence disabled (`authorized = 0`) for proprietary client repos (current safe default).
  2. Require `min_contributors >= 5` and standardized structured templates rather than free-form descriptions when enabling multi-project sharing.
  3. Require explicit manual review of `global_architectural_patterns` before changing `status` to `INDEXED`.
