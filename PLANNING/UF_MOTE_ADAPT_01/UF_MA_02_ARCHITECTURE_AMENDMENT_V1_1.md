# `UF-MA-02` — Architecture Amendment V1.1 (Design-Only)

- **Campaign:** `UF-MOTE-ADAPT-01` (Phase 1 — Core Trust & Learning Infrastructure)
- **Workstream:** `UF-MA-02` (`P1` — Unified Learning Lifecycle)
- **Amends:** `UF_MA_02_ARCHITECTURE_AND_CONTRACT.md` (Stage B V1.0 preserved untouched)
- **Status:** Design Amendment V1.1 — **Implementation NOT Authorized Yet**

---

## Traceability to Founder Review Findings

| Founder Review Correction | Target Section in V1.1 |
| :--- | :--- |
| A. Include `sentinel.py` & all sync/write paths in bypass audit | §1 + `UF_MA_02_WRITE_PATH_INVENTORY.md` |
| B. Do not equate `ProceduralMemoryManager` HMAC pattern with genuine human authentication | §2 + `UF_MA_02_OPEN_SECURITY_DECISIONS.md` |
| C. Separate canonical promotion transaction from cross-environment sync | §3 + `UF_MA_02_PROMOTION_AND_RECOVERY_STATE_MACHINE.md` |
| D. Immutable verification evidence binding + trusted provenance (not caller strings) | §4 + `UF_MA_02_TRUST_BOUNDARY_MATRIX.md` |
| E. Candidate safety pipeline beyond regex denylist | §5 |

---

## 1. Complete Trusted Knowledge Write-Path Governance (Amendment A)
- Every caller writing or syncing `SKILL.md` or `references/LESSONS_LEARNED.md` is explicitly classified into one of 4 categories in `UF_MA_02_WRITE_PATH_INVENTORY.md`:
  1. **Governed Promotion** (`SkillEvolutionEngine.evaluate_and_promote`)
  2. **Initial Skill Creation** (`uniskill/forge.py` — gated by manifest/invariant checks, separate from lesson promotion)
  3. **Explicit Administrative Update** (`uniskill/upgrader.py`, `uniskill/elevate.py`, `uniskill sync`, `unigov` parity heal — requires explicit admin/CLI operator invocation & audit log, never silent background promotion)
  4. **Unauthorized / Unverified Trusted-Knowledge Mutation** (`uniskill/learner.py`, `uniskill/cli.py:277`, `unigov/executor.py:1505`, `unigov/sentinel.py:495`) — **MUST be eliminated or routed through the governed proposal pipeline**.
- `sentinel.py:495` (`_sync_skill`) must NOT auto-sync unverified/unpromoted skill edits across environments; it must either gate on canonical manifest/promotion state or emit a governance drift alert without mutating target environments.

## 2. Human Authentication Boundary (Amendment B)
- **Explicit Distinction:** Caller-supplied `approver_id` and `approver_role` (`governance_approvals.py`) and `ProceduralMemoryManager.sign_approval_credential()` (which only proves possession of a local shared secret if configured) do **NOT** constitute cryptographic human identity authentication.
- **Required Credential Contract (Before Auto-Unlocking Human-Gated Promotion):**
  1. Trusted issuing authority (separate from executing agent/orchestrator).
  2. Authenticated human principal source (OS/CLI interactive session or signed IdP/hardware-key assertion).
  3. Binding to `(approval_request_id, proposal_id, candidate_digest, target_version, scope_hash)`.
  4. Expiry (`expires_at`), single-use nonce/replay protection, and revocation (`APPROVAL_REVOKED`).
  5. Machine processes (`unigov-policy-engine`, `executor`, `agent`) strictly forbidden from minting human credentials.
- **Fail-Closed Rule:** Until an authenticated principal source is established, any human-gated learning promotion MUST remain in **`AUTHORIZATION_PENDING`** and never transition to `APPROVED` or `PROMOTED`.

## 3. Canonical Promotion vs. Cross-Environment Sync Transaction Separation (Amendment C)
- **Canonical Source of Truth:** The canonical skill store (e.g., `~/.gemini/config/skills/<skill_name>/` or configured canonical root) is the sole transactional promotion target.
- **Promotion Transaction (`PROMOTED`):**
  1. Acquire per-skill lock / `.unigov/state.db` `BEGIN IMMEDIATE`.
  2. Snapshot current canonical files into `<skill>/.versions/<baseline_version>/` with SHA-256 manifest.
  3. Re-verify exact candidate bytes & invoke `recheck_artifact_bundle()`.
  4. Atomically replace canonical target via temp sibling + `os.replace()` + update proposal/version record in `.unigov/state.db`.
  5. Transition proposal state to **`PROMOTED`** (and NOT `SYNCED_TO_ALL_ENVIRONMENTS`).
- **Separate External Sync (`SYNC_PENDING -> SYNCED | SYNC_PARTIAL | SYNC_FAILED`):**
  - Cross-environment sync (`sync_skill_to_all_environments`) runs as a separately tracked post-promotion operation recording per-environment `(env_name, status, target_digest, error)` in `.unigov/state.db` (`skill_env_sync_status`).
  - Partial sync failure leaves canonical state `PROMOTED` and marks only the failed target environment `SYNC_FAILED` for deterministic retry/reconciliation.
  - Rollback reverses the canonical promotion (`ROLLED_BACK`) first, then triggers separate environment reconciliation.

## 4. Immutable Verification Evidence & Provenance Binding (Amendment D)
- **Immutable Promotion Binding:** Promotion is permitted ONLY if ALL 5 match identically:
  `proposal_id + candidate_digest + verification_id + verification_bundle_digest + workspace_identity`.
- **Pre-Promotion Recheck:** `recheck_artifact_bundle()` runs immediately before `os.replace()`; promoted bytes are re-hashed and asserted `== candidate_digest`. Any mismatch aborts promotion with zero canonical mutation.
- **Provenance Honesty:** `producer_id`, `trust_source`, `policy_authorized`, and `governance_decision_id` must be verified against authoritative registries/DB state (`.unigov/state.db`), never accepted solely from caller-supplied Python attributes.

## 5. Multi-Layer Candidate Safety & Classification Pipeline (Amendment E)
Regex denylists (`eval(`, `exec(`, `rm -rf`, `curl | sh`) are **Layer 1 preliminary screening only**, never the final security boundary:
1. **Deterministic Secret Detection:** High-entropy token / API key / private-key header / credential pattern rejection.
2. **Structured Content Validation:** Non-empty, bounded length, valid Markdown/YAML structure, no NUL/control-byte smuggling.
3. **Source Provenance Validation:** Must trace to a valid `source_component` + `source_observation_ids` / `source_execution_id`.
4. **Executable Instruction Screening:** Preliminary regex + AST/shell-snippet detection; flagged candidates classified `SECURITY_SENSITIVE` and quarantined.
5. **Deduplication & Conflict Classification:** `content_hash` dedup (`DUPLICATE`) and contradiction check (`CONFLICTING`).
6. **Quarantine & Human Review:** `SECURITY_SENSITIVE` and `CONFLICTING` candidates require explicit human review (`AUTHORIZATION_PENDING`).
