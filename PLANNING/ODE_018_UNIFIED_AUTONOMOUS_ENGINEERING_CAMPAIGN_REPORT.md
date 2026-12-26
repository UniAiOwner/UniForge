# ODE-018 — Unified Autonomous Engineering Campaign Report (`UF-MOTE-ADAPT-06`)

**Campaign ID:** `ODE-018` (`UF-MOTE-ADAPT-06`)  
**Verdict:** `ODE_018_COMPLETED_WITH_CARRIED_CONDITIONS`  
**Target Repositories:**
- UniForge: `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge` (branch `feat/uf-mote-adapt-01-phase1`)
- UniRetail: `/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail` (branch `feature/unisync-final-hardening`)

---

## 1. Delivered Feature: UniRetail Customer Khata Aging UI Integration

Integrated the existing `KhataAgingSummary` / `KhataAgingCalculator` domain model (Law ACC-001 integer paise `Long`, zero UI-layer balance recalculation) into the UniRetail Compose Khata UI:
- **Showroom-wide Khata Aging Breakdown Card** rendered in `KhataBookScreen` (`ShowroomKhataAgingCard`).
- **Per-customer Khata Aging Breakdown Card** rendered in `CustomerLedgerDetailView` (`CustomerKhataAgingCard`) via `uiState.selectedCustomerAging()`.
- **State Delegation:** `KhataState.agingSummary(asOfTimestampMs)` and `KhataState.selectedCustomerAging(asOfTimestampMs)` delegate directly to `KhataAgingCalculator`.

---

## 2. Changed & Created Files

### UniRetail (`/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail`)
| File | Operation | SHA-256 Digest (UniVerify) |
| --- | --- | --- |
| `app/src/main/java/com/unicore/uniretail/ui/khata/components/KhataAgingBreakdownCard.kt` | `CREATED` | `3365776c5b43e4fb416a0811a8cd696b86664d707e878cbf5f2e6b68a73d3074` |
| `app/src/test/java/com/unicore/uniretail/ui/khata/KhataStateAgingIntegrationTest.kt` | `CREATED` | `6fbaa8d8ee6a0331a8fca2b7a9b3e436476c0dc0fce9fc7477931894ee53a73d` |
| `app/src/main/java/com/unicore/uniretail/ui/khata/KhataState.kt` | `MODIFIED` | `5da30120e4793290683ba359e26f6a209eb4a89c6a0fb6bf2610c2dc5c8c3c22` |
| `app/src/main/java/com/unicore/uniretail/ui/khata/KhataBookScreen.kt` | `MODIFIED` | `613bab9a30b471e580d6e22ba39dcfa79f18ecd2a648b2bb4a684692ca5e9e50` |
| `app/src/main/java/com/unicore/uniretail/ui/khata/components/CustomerLedgerDetailView.kt` | `MODIFIED` | `84166bd8d1ec39153dcb929cdeffb4e1d23c9716016a3284e9c4348d7d006a4e` |

### UniForge (`/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`)
| File | Operation | Purpose |
| --- | --- | --- |
| `packages/uniexec/src/uniexec/platforms/jvm_gradle.py` | `CREATED` | `JvmGradleBubblewrapRunner` (`--unshare-pid --unshare-net --offline`, `GRADLE_RO_DEP_CACHE`, fail-closed preflight, zero host fallback) |
| `packages/unigov/src/unigov/unified_invocation.py` | `MODIFIED` | Added `SANDBOX_GRADLE` execution mode and `uniretail.gradle.test` capability |
| `tests/test_ode018_autonomous_campaign.py` | `CREATED` | 6 tests covering preflight fail-closed, no host fallback, real `bwrap` Gradle execution, timeout propagation, MA-07/UniBus/UniWatch/TurnLedger lifecycle, and UniVerify artifacts |

---

## 3. Sandbox Profile & Live Gradle Build Evidence (`JvmGradleBubblewrapRunner`)

1. **Initial Cold-Lock Discovery & Fix:** Mounting `~/.gradle/caches` directly as `--ro-bind` at `GRADLE_USER_HOME/caches` caused `FileNotFoundException: .../fileHashes.lock (Read-only file system)`. Resolved by mounting `~/.gradle/caches` read-only at `/opt/gradle-ro-cache` with `GRADLE_RO_DEP_CACHE=/opt/gradle-ro-cache` and giving each sandbox invocation an isolated writable `GRADLE_USER_HOME` in `/tmp/uniexec_gradle_*`.
2. **Timeout Failure & Recovery Evidence:**
   - First `300s` cold invocation (`inv-4fd17ca1535244`) timed out cleanly with `status="TIMED_OUT"`, `exit_code=124`, `error.code="EXECUTION_TIMEOUT"`, and UniBus event `invocation.timed_out`.
   - Subsequent `600s` invocation (`inv-8e5a12760a1b43`, turn `turn-e08cbb05704440`) succeeded inside `bwrap`:
     - `status`: `COMPLETED`
     - `exit_code`: `0`
     - `execution_mode_used`: `SANDBOX_GRADLE_BWRAP`
     - `backend`: `JvmGradleBubblewrapRunner`
     - `duration_ms`: `204650.40` (`BUILD SUCCESSFUL in 3m 24s`, `26 actionable tasks: 2 executed, 24 up-to-date`)
     - `gradle_args`: `[":app:testDebugUnitTest", "--tests", "com.unicore.uniretail.domain.khata.*", "--tests", "com.unicore.uniretail.ui.khata.*", "--tests", "com.unicore.uniretail.architecture.ArchitectureInvariantsTest"]`

---

## 4. Connected Pillar Evidence (`inv-8e5a12760a1b43`)

| Pillar | Outcome / Evidence |
| --- | --- |
| **UniGov** | `policy_status="POLICY_ALLOWED"`, `decision_id="gov-policy-99941e4c33"`, `human_approved=false`, `human_approval_status="NOT_REQUIRED"` |
| **UniBus** | 3 correlated events published (`corr-inv-8e5a12760a1b43`): `invocation.execution_started` (`evt_465bacb440d5`) -> `invocation.verified` (`evt_f8de8d619e29`) -> `invocation.completed` (`evt_479f3daf31c1`) |
| **UniWatch** | 3 lifecycle observations (`EXECUTION_STARTED`, `VERIFIED`, `COMPLETED`), `watch_anomalies=[]` |
| **UniVerify** | `verify_execution_artifacts` (`ver-ode018-khata-ui`): `verdict="VERIFIED"`, `decision_status="PASS"`, `test_status="PASS"`, `invariant_passed=true`, `bundle_digest="8aed26d63f1cfeee0c079955168ef2d672d0d7eb0ba7a9c2236941ec4c38e34c"` |
| **AgentTurnLedger** | `verify_turn_integrity("turn-e08cbb05704440")`: `CHAIN_VALID (3 events)` (`TOOL_CALL`, `GOVERNANCE_REF`, `STATUS_CHANGE`) |
| **UniReview** | `ui/khata` (11 Kotlin files): `repository_uqi=8.0`, 0 critical/high findings; `jvm_gradle.py`: `overall_score=8.0`, 0 critical/high findings |

---

## 5. Automated Regression Results

Executed across 10 UniForge suites (`test_ode018_autonomous_campaign.py` + `test_ode017` + `test_ode016` + `test_ode015` + `test_uf_ma_07` + `test_uf_ma_06` + `test_uf_ma_05` + `test_h6a` + `test_risk01` + `test_uf_ma_01`):
- **Result:** `152 passed in 68.12s (0:01:08)` — `0 failed, 0 skipped`.

---

## 6. Carried Conditions & Honest Limitations

1. **RISK-02 (`OPEN`):** Same-UID filesystem isolation remains an open security boundary.
2. **Sandbox Trust Gate:** `LinuxSandboxConfig.allow_unverified_for_testing=True` remains in place for `SANDBOX_REQUIRED` Python workloads.
3. **On-Device UI Capture:** Live APK installation and screenshot capture on `XGQ8JFZXEITGJ7IB` were not executed during ODE-018; UI correctness is verified at the Kotlin/Compose compilation and `KhataStateAgingIntegrationTest` unit-test level inside `bwrap`.

---

## 7. Final Verdict

`ODE_018_COMPLETED_WITH_CARRIED_CONDITIONS`
