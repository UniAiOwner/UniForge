# UE11 Baseline & Forensic Verification Report

**Inspected Repository:** `UniAiOwner/UniForge-2.0` (`master` @ `1402730ca36311162aa9c159283d3905a148ffa0`)  
**PR #6 State:** `MERGED` (`99ce11eed526796f3ae35d35cfdd8044f33a647f`, commits `55c970a` + `1c0cd69`), `0` `APPROVED` reviews, `2` `COMMENTED` Codex reviews, `4` unresolved `P2` inline threads.  
**Latest Master CI:** `UniForge Monorepo CI` (`47982915937`) -> `success`; `UniExec 2.0 checks` (`47982448138` on `99ce11e`) -> `success` (`169 passed, 18 skipped` in portable CI).

---

## 1. Source, Test & CI Inventory (`packages/uniexec/`)
- **Source Modules (`17`):** `__init__.py`, `adapters.py`, `audit.py`, `backend.py`, `broker.py`, `capabilities.py`, `cli.py`, `compat.py`, `engine.py`, `io_gateway.py`, `models.py`, `policy.py`, `rpc.py`, `runtime.py`, `session.py`, `platforms/cgroups.py`, `platforms/linux.py`.
- **Test Modules (`18`):** `16` unit suites (`test_adapters_and_compat.py`, `test_audit.py`, `test_broker.py`, `test_capabilities.py`, `test_cgroups.py`, `test_default_deny.py`, `test_engine.py`, `test_linux_backend.py`, `test_models.py`, `test_phase3_hardening.py`, `test_policy_configuration.py`, `test_policy.py`, `test_rpc.py`, `test_runtime_and_cli.py`, `test_session.py`, `test_step_a_hardening.py`, `test_ue_scc_remediations.py`) + `2` integration suites (`integration/test_adversarial_security.py`, `integration/test_linux_sandbox_live.py`).
- **Workflows:** `.github/workflows/monorepo-ci.yml`, `.github/workflows/uniexec-2.0.yml`.

---

## 2. Forensic Validation of Findings (`UE11-001` – `UE11-010`)

| ID | Status | File & Exact Lines | Technical Diagnosis |
| :--- | :--- | :--- | :--- |
| **`UE11-001`** | **VERIFIED** | `rpc.py:153-159`, `session.py:97-112`, `linux.py:555-563, 649` | `ThreadPoolExecutor(max_workers=1)` + `shutdown(wait=False)` cannot kill a blocked host handler; `ExecutionSession.dispatch()` holds `self._lock` across handler execution, blocking `session.close()` indefinitely. |
| **`UE11-002`** | **VERIFIED** | `session.py:114-122` | `close()` revokes grants before setting `CLOSED`; if `revoke()` raises, `_state` stays `ACTIVE` and `dispatch()` remains permitted until retry. |
| **`UE11-003`** | **VERIFIED** | `runtime.py:59-75` | `os.open(..., O_CREAT \| O_EXCL)` creates a 0-byte file before `os.write(fd, key)`; a concurrent initializer hitting `FileExistsError` can read `<32` bytes and `O_TRUNC` overwrite. |
| **`UE11-004`** | **VERIFIED** | `io_gateway.py:38, 159-162`, `runtime.py:121` | `self._write_lock` is per-instance; `build_default_compat_engine()` creates a fresh `WorkspaceIOGateway` per engine, allowing concurrent engines/processes to exceed `max_total_bytes`. |
| **`UE11-005`** | **VERIFIED** | `audit.py:111-118` | `sensitive_tokens` checks `"private_key"` against `key.lower()`, so `"privateKey"` -> `"privatekey"` bypasses redaction; nested dicts/lists are not inspected. |
| **`UE11-006`** | **VERIFIED** | `io_gateway.py:90-120` | `read_text()` checks `stat.S_ISDIR(stat_info.st_mode)` after blocking `os.open(O_RDONLY)`, omitting `stat.S_ISREG` and `O_NONBLOCK`; FIFOs/devices can block host worker indefinitely. |
| **`UE11-007`** | **VERIFIED** | `audit.py:276-309`, `runtime.py:109` | `save_checkpoint()` / `load_checkpoint()` exist and are unit-tested (`test_step_a_hardening.py:246-255`), but have zero runtime/engine call sites. |
| **`UE11-008`** | **VERIFIED** | `cgroups.py:24-26, 41-51, 163-168`, `linux.py:62-78, 531-537`, `README.md:3, 39-40` | `CgroupV2Config` supports `io_device`/`io_rbps`/`io_wbps`, but `LinuxSandboxConfig` and `_execute()` do not expose or pass them. Also `README.md` drifts: claims `151 tests` (`169/18` actual) and `syscall denylist` (`SCMP_ACT_ERRNO(EPERM)` allowlist in `linux.py:332`). |
| **`UE11-009`** | **VERIFIED** | `PLANNING/ue_scc_1_0/UNEXEC_CERTIFICATION_MANIFEST.json`, `UNEXEC_SECURITY_CERTIFICATION_REPORT.md` | Manifest still reads `CERTIFIED_PENDING_COMMIT_AND_HUMAN_APPROVAL` with `base_commit: d6d3334...` (pre-merge); certification report cites pre-`1c0cd69` `170/17` while manifest cites `169/18`. |
| **`UE11-010`** | **VERIFIED** | GitHub `master` (`protected: false`), PR #6 `reviewThreads` | `master` is unprotected; PR #6 merged with `0` `APPROVED` reviews and `4` unresolved `P2` Codex threads. |
