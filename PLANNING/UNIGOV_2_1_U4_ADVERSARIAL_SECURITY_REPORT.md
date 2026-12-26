# UniGov 2.1 — U4 Adversarial Security Report

## 1. Threat Model & Trust Boundaries
- **Protected Assets:** Authoritative `tasks` state & DAG, `verification_runs` integrity, `audit_logs`, workspace filesystem & `.git`/`.unigov` metadata, `UniBus` event stream, human-approval gates.
- **Trust Boundaries:**
  1. External Execution Agent (Antigravity) -> MCP Stdio Interface (`mcp.py`)
  2. MCP Lifecycle Engine (`mcp_lifecycle.py`) -> UniGov State Machine (`state_machine.py`)
  3. Cognitive Organs (`organ_adapters.py`) -> Governed Orchestrator (`organ_orchestrator.py`)
  4. Task Execution -> UniExec Linux Sandbox (`uniexec`, cgroup v2 + seccomp + namespaces)
  5. Filesystem Operations -> Path Confinement (`path_confinement.py`)

## 2. Defects Discovered & Remediated During U4
| Defect ID | Severity | Component | Root Cause | Fix & Regression Evidence |
| :--- | :--- | :--- | :--- | :--- |
| `DEFECT-U4-01` | **High** | `mcp_lifecycle.py` (`submit_evidence_and_verify`) | Executed caller-supplied `test_command` with `subprocess.run(..., shell=True)`, allowing shell metacharacter injection (`;`, `&&`, `\|`). | Replaced with `shell=False` + `shlex.split(test_command)` + explicit rejection of shell operators (`INVALID_EVIDENCE`). Verified by `test_domain_e3_submit_evidence_rejects_shell_injection_and_command_tampering`. |
| `DEFECT-U4-02` | **High** | `mcp_lifecycle.py` (`submit_evidence_and_verify`) | Accepted arbitrary caller `test_command` (e.g. `true`) without verifying it matched authoritative `tasks.verify_cmd`. | Enforced normalized argv match against `tasks.verify_cmd` when `verify_cmd` is configured. Verified by `test_domain_e3_submit_evidence_rejects_shell_injection_and_command_tampering`. |

## 3. Residual Limitations
- `stress.py:210` (internal benchmark utility, not exposed via MCP/organ boundaries) still uses `shell=True` for local stress scripts.
- Kernel-level TOCTOU between `resolve_confined_path` check and non-`dir_fd` callers remains bounded by Linux VFS semantics unless `open_confined` descriptor operations are used.
- `mcp.py` retains pre-existing `Dict`/`List`/`Optional` Ruff typing style outside U3/U4 additions.
