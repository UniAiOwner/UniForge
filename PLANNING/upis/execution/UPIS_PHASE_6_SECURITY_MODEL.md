# UPIS Phase 6 Security, Trust & Privacy Model (`Phase 6.0`)

---

## 1. Zero-Implicit-Trust Transport Rule
- Receiving a message from `UniBus` does NOT grant authenticity or authorization.
- Every incoming `UpisEventEnvelope` passes deterministic gates in order:
  1. Envelope integrity: recompute `payload_hash` and verify equality against `payload`.
  2. Timestamp & replay window check: validate ISO UTC format, reject expired events (`max_age_seconds`), reject duplicate `event_id` / `idempotency_key`, and enforce monotonic `sequence_number` if tracked for `(source_module, source_instance, project_id)`.
  3. Signature verification: resolve `key_id` from `EventKeyRegistry`; verify key is active (`not revoked`, `within [not_before, expires_at]`, `source_module` matches key owner); validate cryptographic `Ed25519` or `HMAC-SHA256` signature over canonical preimage (`event_id|event_type|schema_version|source_module|source_instance|project_id|aggregate_id|occurred_at|idempotency_key|payload_hash|key_id`).
  4. Schema validation: validate against registered `event_type` & `schema_version` required fields.
  5. Project validation: confirm `project_id` is valid and registered in `ProjectRegistry` (or explicit scoped connection).

## 2. Human-Only Governance Invariant
- `KnowledgeProposalManager.decide_knowledge_proposal` and UPIS adapters reject:
  - Missing `actor_id`.
  - Agent/system/runtime identities (`actor_type in ("agent", "system", "runtime", "adapter", "bot")`, or `actor_id` prefixed with `agent:`/`system:`/`adapter:`).
  - Self-approval when `actor_id == staged_by` or non-human `actor_type`.
  - Direct integration without a matching `(proposal_id, proposal_revision, content_hash)` human `APPROVED` record in `approval_records`.

## 3. Global Intelligence Privacy & Re-Identification Controls
- **Deny-by-Default:** Registration does NOT grant global sharing opt-in. Explicit row in `global_sharing_policies` (`authorized = 1`, `withdrawn_at IS NULL`) is required.
- **Sanitization Rejection Policy:** Reject any candidate containing:
  - Source project IDs or project names,
  - Absolute/relative file paths (`/` or `.py`/`.kt`/`.rs`/`.ts`/`.db`),
  - Secret patterns (`API_KEY`, `SECRET`, `PASSWORD`, `TOKEN`, PEM private-key headers, OpenAI/GitHub PAT prefixes),
  - Raw code snippets or proprietary emails/IPs.
- **K-Anonymity Contributor Threshold:** Minimum independent authorized contributors = `3` (configurable stricter >= 3). Only patterns meeting threshold (`contributor_count >= min_contributors`) and human `APPROVED` gate become queryable in `query_global_patterns()`.
- **Withdrawal & Retention:** Withdrawing a project immediately blocks future contributions, marks the project's prior candidate contributions `WITHDRAWN`, decrements distinct contributor counts, and retires any global pattern whose surviving contributor count falls below `min_contributors`.
