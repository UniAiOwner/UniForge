# Phase 8 — Cross-Pillar Governance Assurance

- **UniGov:** Authoritative policy decisions (`POLICY_ALLOWED` / `DENIED`); no synthetic Founder approval.
- **UniExec:** `SANDBOX_REQUIRED` / `SANDBOX_GRADLE` never fall back to `HOST`.
- **UniVerify:** Missing/tampered artifacts fail closed (`FAILED`, never `VERIFIED`).
- **UniReview:** Static findings preserved (`UR-REL-001` fixed in `unified_invocation.py`).
- **UniMemory / UniSkill:** Retrieval remains non-authoritative; no automatic skill promotion.
- **UniBus / UniWatch / AgentTurnLedger:** Correlated leases/events, observational monitoring, SHA-256 hash-chain tamper detection (`HASH_MISMATCH_AT_SEQ_11`) verified.
