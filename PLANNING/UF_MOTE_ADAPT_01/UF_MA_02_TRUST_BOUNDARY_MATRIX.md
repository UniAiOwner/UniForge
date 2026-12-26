# `UF-MA-02` — Trust Boundary Matrix (V1.1)

| Boundary | Untrusted Input / Claim | Trusted Authority & Verification Mechanism | Fail-Closed Behavior |
| :--- | :--- | :--- | :--- |
| **Observation -> Proposal** | `dev_logs.txt`, agent stdout, `ReflexiveLearner` RAM episodes | `LearningProposal` validator + multi-layer safety screen + provenance check (`source_component`, `source_observation_ids`) | `REJECTED` or quarantined (`SECURITY_SENSITIVE`) |
| **Proposal -> Verification** | Agent-claimed file paths or digests | `UniVerify` `verify_execution_artifacts()` on staged candidate bytes + `TrustedTaskExpectationSpec` + `TrustedExecutionContext` | `VERIFICATION_PENDING` / `REJECTED` |
| **Verification -> Authorization** | Caller-supplied `approver_id`, `approver_role`, or `policy_authorized=True` bool | `UniGov` `.unigov/state.db` `governance_human_approvals` + authenticated human principal (when available) | Remains `AUTHORIZATION_PENDING` (never auto-`APPROVED`) |
| **Authorization -> Promotion** | Stale `ArtifactVerificationBundle` | Immutable 5-tuple binding (`proposal_id + candidate_digest + verification_id + bundle_digest + workspace_id`) + `recheck_artifact_bundle()` | Aborts promotion (`INVALID`), zero canonical disk write |
| **Promotion -> External Env Sync** | Canonical `PROMOTED` state | Separate `skill_env_sync_status` tracker (`SYNC_PENDING -> SYNCED / SYNC_PARTIAL / SYNC_FAILED`) | Canonical `PROMOTED` preserved; failed env queued for retry |
| **Memory -> Skill** | `UniMemory` episodic/semantic entries | `UniMemory` is observation/provenance-only (`EpisodicMemoryManager`) | Zero authority to write `SKILL.md` or `LESSONS_LEARNED.md` |
