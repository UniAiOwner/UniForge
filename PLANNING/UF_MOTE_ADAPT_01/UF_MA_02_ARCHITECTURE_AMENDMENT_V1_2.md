# `UF-MA-02` — Architecture Amendment V1.2 (Two-Phase Immutable Binding & Final Founder Decisions)

- **Campaign:** `UF-MOTE-ADAPT-01` (Phase 1 — Core Trust & Learning Infrastructure)
- **Workstream:** `UF-MA-02` (`P1` — Unified Learning Lifecycle)
- **Amends:** `UF_MA_02_ARCHITECTURE_AMENDMENT_V1_1.md` (V1.0 & V1.1 preserved untouched)
- **Status:** V1.2 Finalized — **WP-1 Implementation Authorized; WP-2/3/4 Locked**

---

## 1. Final Founder Security Decisions (Locked)
1. **Human Identity Gate:** Human-gated promotions MUST remain `AUTHORIZATION_PENDING` until an independent authenticated human principal mechanism is established. Agents and policy engines cannot generate human approval; caller-supplied `approver_id` / `approver_role` alone cannot transition a proposal to `APPROVED`.
2. **Authoritative Database Cross-Check:** `governance_decision_id` and `verification_id` MUST be cross-verified against authoritative `.unigov/state.db` records (checking creator provenance, proposal/digest binding, artifact evidence existence, and non-revocation), never trusted from in-memory Pydantic booleans/strings.
3. **Sentinel Policy:** `sentinel.py` manual `SKILL.md` drift detection is **ALERT-ONLY** (`OBSERVED` event + canonical checksum comparison + drift alert; zero automatic multi-environment sync).
4. **Scope Separation:** `UF-MA-03` remains `BLOCKED`.

---

## 2. Two-Phase Immutable Evidence Binding (Correction B)

Previously, V1.1 defined a single 5-tuple at proposal creation, even though `verification_id` and `verification_bundle_digest` do not exist until verification runs. V1.2 splits this into two immutable phases:

### Phase A — Immutable Proposal Identity (Fixed at Creation)
Stored in `skill_learning_proposals` (`proposal_id` PRIMARY KEY):
- `proposal_id`
- `skill_id`, `baseline_version`, `target_version`
- `candidate_lesson`, `candidate_digest` (SHA-256 of canonical candidate bytes), `content_hash`
- `source_component`, `source_observation_ids`, `source_execution_id`
- `classification`, `risk_level`, `created_at`
- **Immutability Rule:** Once inserted, `candidate_digest`, `content_hash`, `skill_id`, and `source_observation_ids` are **never mutated**.

### Phase B — Append-Only Immutable Verification Binding (Attached Post-Verification)
Stored in `skill_proposal_verifications` (`binding_id` PRIMARY KEY, `FOREIGN KEY(proposal_id)`):
- `binding_id`, `proposal_id`, `candidate_digest` (must match Phase A `proposal.candidate_digest`)
- `verification_id`, `verification_bundle_digest`, `workspace_identity`
- `verifier_producer_id`, `verdict`, `recorded_at`, `superseded_by` (optional link only)
- **Append-Only Rule:** A new verification attempt inserts a **new** row in `skill_proposal_verifications`; existing verification records are **never** silently overwritten (`UPDATE` of `verification_id` or `verification_bundle_digest` is forbidden).
