# ODE-019 — UniForge Production Readiness & Reliability Assessment (`UF-MOTE-ADAPT-07`)

**Campaign ID:** `ODE-019` (`UF-MOTE-ADAPT-07`)  
**Executive Verdict:** `ODE_019_READY_WITH_CARRIED_CONDITIONS`  
**Assessment Scope:** Post-ODE-018 Ground Truth, Security Boundaries, Reliability/Recovery, Autonomy Measurements, Minimal Corrective Action, and Product Validation Readiness.

---

## 1. Executive Verdict

UniForge 2.0 is **`ODE_019_READY_WITH_CARRIED_CONDITIONS`** — suitable for **controlled developer use** (single-operator local workstation with explicit Founder Ed25519 approval for high-risk transitions), **NOT** unrestricted multi-tenant or unattended autonomous production deployment.

The connected lifecycle (`UniGov -> UniBus -> ProgressiveContext -> MA-07 UnifiedInvocation -> UniExec (Python & Gradle bwrap) -> UniWatch -> UniVerify -> AgentTurnLedger`) is empirically operational and fail-closed on governance denial, missing artifacts, duplicate leases, and ledger tampering. However, **4 carried conditions / blockers** prevent an unconditional production verdict:
1. **`RISK-02` (`OPEN`):** Same-UID filesystem access + `fuseblk` (`0o777`) on `/media/uniai/UniAi` project `.unigov/state.db` and `turn_ledger.db`.
2. **Sandbox Trust Gate:** `allow_unverified_for_testing=True` remains hardcoded in 6 production call sites for `LinuxSandboxBackend`.
3. **Gradle Sandbox Resource Caps:** `JvmGradleBubblewrapRunner` isolates PID/network/env (`--unshare-pid --unshare-net --clearenv`) but lacks `cgroup v2` memory/CPU/PID caps.
4. **Live Android Device Validation:** ODE-018 Khata Aging UI is verified at Kotlin/Compose compilation + `bwrap` unit-test level, not yet visually verified on `XGQ8JFZXEITGJ7IB`.

---

## 2. Ground Truth & Evidence Inventory

| Repository | Branch & HEAD | Working Tree State |
| --- | --- | --- |
| **UniForge** (`/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`) | `feat/uf-mote-adapt-01-phase1` (`e28efcb`) | Active ODE-013..ODE-019 development tree (uncommitted feature & test files preserved) |
| **UniRetail** (`/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail`) | `feature/unisync-final-hardening` (`37642e0`) | Active ODE-018 Khata Aging UI + UF-RETAIL-02/03 files preserved (read-only during ODE-019) |

**Empirical Evidence Sources Executed in ODE-019:**
- Filesystem & mount audit (`df -T`, `stat`) on `.unigov/state.db`, `turn_ledger.db`, `~/.config/unigov/`.
- Live `JvmGradleBubblewrapRunner` host environment secret leakage probe (before & after `--clearenv` fix).
- Live reliability & recovery probes (`activate_project`, `build_default_dispatcher`, `UniBusCoordinator`, `AgentTurnLedger`, `verify_execution_artifacts`).
- Automated verification suite: `tests/test_ode019_production_readiness.py` + `tests/test_ode018_autonomous_campaign.py` (**9 passed in 9.43s**).

---

## 3. Security Assessment & Findings

| ID | Severity | Finding | Attack Surface & Reproducibility | Impact | Remediation / Status |
| --- | --- | --- | --- | --- | --- |
| **SEC-01** | **HIGH** | **`RISK-02` Same-UID Access & `fuseblk` `0o777` DBs** | `/media/uniai/UniAi` is `fuseblk`; `.unigov/state.db` & `turn_ledger.db` have mode `0o777` (`uid=1000`). Reproducible via direct SQLite access by any same-UID process. | Same-UID process can tamper with `state.db` or `turn_ledger.db` (though `AgentTurnLedger` detects tampering via `HASH_MISMATCH`). | **OPEN (`RISK-02`).** Relocate authoritative state DBs to `ext4` `0o700` or OS-separated service user. |
| **SEC-02** | **HIGH** | **`allow_unverified_for_testing=True` in Production Paths** | Hardcoded in 6 files: `unified_invocation.py:650`, `executor.py:905`, `doctor.py:319`, `uniexec_adapter.py:139`, `python_specialist.py:195`, `mcts_planner.py:60`. | Bypasses experimental lock on `LinuxSandboxBackend` (`linux.py:582`). | **Carried Blocker.** Keep documented until `LinuxSandboxBackend` passes independent cgroup-v2 certification. |
| **SEC-03** | **HIGH** *(Fixed)* | **`JvmGradleBubblewrapRunner` Host Env Secret Leakage** | Initial probe injected `ODE019_FAKE_SECRET=top_secret_probe_value` into host env; `bwrap` without `--clearenv` leaked it + `ANTIGRAVITY_SOURCE_METADATA` into Gradle stdout. | Any host API keys/tokens in environment leaked into Gradle build/test processes. | **FIXED in ODE-019:** Added `--clearenv` + minimal allowlist (`PATH`, `LANG`, `LC_ALL`, `HOME`, `GRADLE_USER_HOME`, `GRADLE_RO_DEP_CACHE`, `JAVA_HOME`, `ANDROID_HOME`) in `jvm_gradle.py`. Verified by `test_jvm_gradle_clearenv_blocks_host_secret_leakage`. |
| **SEC-04** | **MEDIUM** | **`JvmGradleBubblewrapRunner` Missing Cgroup Resource Caps** | `jvm_gradle.py` uses `--unshare-pid --unshare-net` and `timeout`, but no `cgroup v2` memory/CPU/PID limits. | Runaway Gradle/Kotlin daemon could exhaust host RAM before timeout. | **Recommended (ODE-021):** Bind `JvmGradleBubblewrapRunner` to delegated `cgroup v2` slice. |
| **SEC-05** | **LOW / PASS** | **Founder Ed25519 Key Custody** | `~/.config/unigov/founder_keys` (`0o700`) and `trusted_principals.json` (`0o600`) reside on `ext4` (`/dev/sdb1`). | Protected against cross-UID access; same-UID bound by `RISK-02`. | **Preserved.** |

---

## 4. Reliability & Recovery Assessment

| Scenario | Observed Empirical Result | Verdict |
| --- | --- | --- |
| **Repeated Invocation** | `unigov.status` dispatched twice -> both `COMPLETED`, distinct `invocation_id`s, zero cross-talk. | **PASS** |
| **Duplicate Task Lease** | `UniBusCoordinator.acquire_task_lease("T-DUP")` blocked second owner (`Resource locked by 'owner-a' for another 60.0s`). | **PASS** |
| **Interrupted / Cancelled Execution** | `cancelled=True` -> `InvocationStatus.CANCELLED`, `UniWatch` emitted `CANCELLED` stage. | **PASS** |
| **Gradle Timeout & Retry** | ODE-018 `inv-4fd17ca1535244` (`300s`) -> `TIMED_OUT` (`exit_code=124`, `EXECUTION_TIMEOUT`, `invocation.timed_out`); retry `inv-8e5a12760a1b43` (`600s`) -> `COMPLETED` (`exit_code=0`). | **PASS** |
| **Verification Rejection** | `verify_execution_artifacts` on nonexistent `does_not_exist.py` -> `FAILED` (`MISSING_REQUIRED_ARTIFACT`, `INVALID_ARTIFACT_DIGEST`). | **PASS** |
| **Ledger Tamper Detection** | Direct SQLite `UPDATE` on `turn_events.payload_json` -> `verify_turn_integrity` returned `(False, "HASH_MISMATCH_AT_SEQ_11")`. | **PASS** |
| **Process Restart Recovery** | `AgentTurnLedger.recover_interrupted_turns()` transitioned orphaned `turn-restart-1` cleanly. | **PASS** |
| **UniMemory Sync Contention** | During `activate_project` probe under concurrent DB load, `unimemory-sync` logged `database is locked` / timeout and degraded gracefully rather than hanging. | **PASS (Degraded Gracefully)** |

---

## 5. Autonomy & Context Retrieval Measurements

- **Autonomous Steps (No Human Intervention):**
  - UniGov policy evaluation (`POLICY_ALLOWED` for `uniretail.gradle.test`), UniBus lease & event correlation, `JvmGradleBubblewrapRunner` sandboxed build/test execution, UniWatch lifecycle monitoring, UniVerify SHA-256 artifact verification, and AgentTurnLedger hash-chaining.
- **Human-Assisted / Gated Steps:**
  - High-risk governance closures (`TASK_CLOSURE`, canonical skill promotion) require interactive Founder `/dev/tty` Ed25519 passphrase signing (`unigov approve`).
- **Context Retrieval Gap Observed (`ProgressiveContextAssembler`):**
  - In ODE-018 (`inv-8e5a12760a1b43`), `context_diagnostics` evaluated 3 skills (`double-entry-accounting-and-ledger`, `autonomous-code-watchdog`, `superpowers-engineering-methodology`) and excluded all 3 with `SECURITY_REJECTED` (`selected_count=0`) because global skills under `~/.agents/skills/` lie outside `UniRetail`'s `workspace_root`.
  - **Recommendation:** Add an explicit read-only trusted-skill-root allowlist for `category="skill"` in `ProgressiveContextAssembler` without relaxing workspace confinement for project files.

---

## 6. Corrective Actions Applied in ODE-019

- **Minimal Security Fix Applied:** Added `--clearenv` and an explicit 8-variable allowlist to `JvmGradleBubblewrapRunner` (`packages/uniexec/src/uniexec/platforms/jvm_gradle.py`).
- **New Verification Suite:** Added `tests/test_ode019_production_readiness.py` (3 tests) and verified with `tests/test_ode018_autonomous_campaign.py` (**9 passed in 9.43s, 0 failed, 0 skipped**).
- **No UniRetail mutations** and **no weakening of fail-closed controls** were performed.

---

## 7. Explicit Unvalidated Capabilities & Next Campaign

- **Unvalidated in ODE-019:**
  - Live Android device APK installation, runtime Compose rendering, and screenshot inspection of the ODE-018 Khata Aging UI on `XGQ8JFZXEITGJ7IB`.
  - Delegated `cgroup v2` enforcement for `JvmGradleBubblewrapRunner`.
  - Trusted global skill allowlisting in `ProgressiveContextAssembler`.
- **Recommended Next Campaign:** **`ODE-020 — Real Device Validation`** (build & install UniRetail debug APK on `XGQ8JFZXEITGJ7IB`, navigate to Khata screen & customer detail view, capture screenshots, and verify rendered UI + Law ACC-001 display).
