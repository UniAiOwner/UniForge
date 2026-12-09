# UV-C3 Verification Authority & Contract (`UV-C3.2`)

**Campaign:** `UV-C3 — UniGov Default Verification Activation`  
**Phase:** `Phase 2 — Verification Authority & Contract Definition`  

## 1. Authority Separation
| Component | Authoritative Responsibility | Prohibited |
|---|---|---|
| **UniGov** | Authorization, governance policy (`ALLOW|DENY|HOLD|ESCALATE`), idempotency, state transition | Fabricating `PASS`, overriding `FAIL`/`INCOMPLETE`/`INVALID` |
| **UniVerify** | Authoritative verification decision (`PASS|FAIL|INCOMPLETE|INVALID`) & evidence binding | Bypassing evidence requirements |
| **UniExec** | Isolated sandbox execution (`bwrap`) | Making governance decisions |
| **UniBus** | Signed lifecycle event transport (`univerify.gate.*`) | Mutating verification decisions |
| **UniWatch** | Artifact digest tracking & stale-evidence invalidation | Converting stale evidence into valid |

## 2. `VerificationRequest` & `VerificationResponse` Contracts
- **`VerificationRequest`:** `request_id`, `artifact_id`, `artifact_digest`, `policy_id`, `verification_profile`, `required_evidence`, `correlation_id`, `idempotency_key`, `timestamp`.
- **`VerificationResponse`:** `request_id`, `artifact_digest`, `verifier` (`"univerify"`), `verifier_version`, `decision` (`PASS|FAIL|INCOMPLETE|INVALID`), `governance_action` (`ALLOW|DENY|HOLD|ESCALATE`), `evidence_digest`, `verification_id`, `policy_id`, `diagnostics`, `provenance`.

## 3. Governance Action Mapping
| UniVerify `decision` | Default UniGov `governance_action` | Enforcement |
|---|---|---|
| `PASS` | `ALLOW` (subject to independent governance policy) | Task may unlock if authorized |
| `FAIL` | `DENY` | Verification failed; task marked failed |
| `INCOMPLETE` | `HOLD` | Missing runtime/evidence; task held (never `PASS`) |
| `INVALID` | `ESCALATE` (`DENY` + integrity escalation) | Integrity/tamper/digest violation |
