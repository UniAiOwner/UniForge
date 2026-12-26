# UniGov 2.1 — U4 Adversarial & Release Certification Matrix

**Branch:** `feature/unigov-2.1-hardening` (`HEAD`: `125b12497451f5764328272e51f1ad800d4ed5a1`)  
**Master Branch:** `c53eee6138cd25b0552a37dbe6af9ab8d3d0784a` (untouched)  
**Foundation:** U0 (`CLOSED`), U1 (`CLOSED`), U2 (`CLOSED`), U3 (`CLOSED`)  

## 1. Sixteen Mandatory U4 Certification Gates

| Gate | Requirement | Protected Boundary / Evidence | Status |
| :--- | :--- | :--- | :--- |
| `U4-G01` | Forensic baseline & canonical requirement discovery | Git integrity (`HEAD=125b1249`, `master=c53eee61`), static scan, baseline suites (`196` UniGov, `179` UniExec, `45` Root) | **CLOSED** |
| `U4-G02` | Identity & authentication integrity | `mcp_lifecycle.py` (`register_agent`, `open_session`), `test_u4_domains_a_b_c.py` (`A1`, `A2`) | **CLOSED** |
| `U4-G03` | Authorization & privilege-escalation resistance | `organ_orchestrator.py` HMAC-SHA256 tokens, `mcp_lifecycle.py`, `test_u4_domains_a_b_c.py` (`A1`–`A4`) | **CLOSED** |
| `U4-G04` | Human approval & self-authorization protection | `HUMAN_APPROVAL_REQUIRED_OPERATIONS` (7 ops), single-use `mcp_human_approvals`, `SELF_AUTHORIZATION_FORBIDDEN` (`A5`, `A6`) | **CLOSED** |
| `U4-G05` | Authoritative state-machine integrity | `state_machine.py` (`TaskStatus`, `ALLOWED_TRANSITIONS`), 0 direct SQL status bypasses (`B1`, `B2`) | **CLOSED** |
| `U4-G06` | Task revision, verification & evidence integrity | `compute_task_revision`, `verification_runs`, DEFECT-U4-01/02 fixed in `mcp_lifecycle.py` (`B3`, `E3`) | **CLOSED** |
| `U4-G07` | Dependency & concurrency integrity | `DependencyCycleError`, 6-thread `claim_task` race (`B4`, `B5`, `B6`) | **CLOSED** |
| `U4-G08` | Filesystem path confinement | `path_confinement.py` (`../`, abs, null-byte, `.git`, `.unigov`, symlink, hardlink) (`C1`, `C2`, `C6`) | **CLOSED** |
| `U4-G09` | Checkpoint & rollback integrity | `checkpoints.py` (`create_task_checkpoint`, `rollback_task_checkpoint` preserves unrelated files) (`C4`, `C5`) | **CLOSED** |
| `U4-G10` | Sandbox isolation & resource enforcement | `uniexec` live cgroup v2 (`179 passed, 0 skipped`), `D4` no-host-fallback (`test_domain_d4`) | **CLOSED** |
| `U4-G11` | Timeout, cancellation & cleanup integrity | `organ_orchestrator.py` `ORGAN_TIMEOUT`, `mcp_lifecycle.py` `cancel_execution`, `uniexec` cleanup | **CLOSED** |
| `U4-G12` | MCP protocol, identity & session security | `mcp.py`, `mcp_lifecycle.py`, `test_u3_antigravity_mcp_lifecycle.py` + live isolated `agy` `unigov_status` + `E3`/`E4` | **CLOSED** |
| `U4-G13` | Audit, database & event integrity | Fail-closed `AUDIT_PERSISTENCE_FAILED`, `UniBus` duplicate `event_id` rejection (`F2`, `F4`, `F5`) | **CLOSED** |
| `U4-G14` | Five-organ & cross-domain adversarial resilience | `test_u2_five_organs_integration.py` (`14 passed`), `test_domain_g2_g3_cross_domain_attack_chains` | **CLOSED** |
| `U4-G15` | Full regression, static checks & documentation | Post-fix `UniGov`, `UniExec` (`179 passed`), `Root` (`45 passed`), Ruff (`0` errors on U4 files), `git diff --check`, 4 U4 reports | **CLOSED** |
| `U4-G16` | Independent release-readiness decision | `UNIGOV_2_1_RELEASE_CERTIFICATION_REPORT.md` (**CONDITIONALLY CERTIFIED** — bounded medium/low residual risks documented) | **CLOSED** |
