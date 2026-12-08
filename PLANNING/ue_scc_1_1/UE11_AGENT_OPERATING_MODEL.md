# UE11 Agent Operating Model

## 1. Role Separation (13 Roles)
- **Campaign Director / Principal Security Architect:** Owns `UE11-T02`, `UE11-T03`, `UE11-T17`, DAG scheduling, and escalation. Forbidden from self-certifying code.
- **Forensic Auditor:** Owns `UE11-T01` baseline capture (read-only).
- **Implementation Engineers (5 Single-Owner Roles):** RPC Security (`rpc.py`, `engine.py`, `linux.py`), Session & Capability (`session.py`), Runtime Reliability (`runtime.py`), Workspace I/O (`io_gateway.py`), Audit Integrity (`audit.py`), Linux Sandbox & Resource (`README.md`, `ARCHITECTURE.md`). Forbidden from editing files outside their ownership row or approving their own PRs.
- **Adversarial Test Engineer & Integration Engineer:** Own `UE11-T10`..`UE11-T14`; forbidden from modifying production source code.
- **Independent Security Reviewer & Independent `UniVerify` Agent:** Own `UE11-T15`, `UE11-T16`; must be distinct subagents from implementers.
- **Final Human Approver (Founder Shoeb Ahmad):** Owns `UE11-T18` final sign-off and `master` merge.

## 2. Antigravity Coordination & Platform Fallback
- Antigravity coordinates parallel read-only/disjoint-file subagents via `invoke_subagent`; shared-file dependencies (`T06 -> T08` on `runtime.py`, `T04 -> T05` on `session.py`/`rpc.py`) run strictly sequentially.
- If a host runner lacks `UNIEXEC_LIVE_CGROUP_PARENT`, privileged tests (`ADV-11-15`) are explicitly marked `SKIPPED` (never counted as passed) and escalated to a delegated Linux runner before `CERTIFIED`.
