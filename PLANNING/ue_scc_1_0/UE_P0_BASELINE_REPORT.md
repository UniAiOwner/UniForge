# UE-P0: Campaign Initialization & Repository Baseline Report

**Campaign:** `UE-SCC 1.0` (UniExec 2.0 Security Certification Campaign)  
**Branch:** `campaign/ue-scc-1.0` (branched from `v2/master` `d6d333462796c87580d0449c8828a1014818f9a3`)  
**Target Package:** `packages/uniexec` (`version = "2.0.0"`)

---

## 1. Environment & Compatibility Matrix

| Component | Observed Value |
| :--- | :--- |
| **Python Runtime** | `Python 3.14.10` |
| **Bubblewrap** | `bubblewrap 0.11.0` |
| **Linux Kernel** | `7.1.5-76070105-generic` |
| **libseccomp** | `libseccomp.so.2` |
| **Delegated Cgroup Parent** | `/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service` |

---

## 2. Package Inventory (`packages/uniexec`)

- **Source Modules (`17` files):** `__init__.py`, `adapters.py`, `audit.py`, `backend.py`, `broker.py`, `capabilities.py`, `cli.py`, `compat.py`, `engine.py`, `io_gateway.py`, `models.py`, `policy.py`, `rpc.py`, `runtime.py`, `session.py`, `platforms/cgroups.py`, `platforms/linux.py`.
- **Test Suites (`17` files):** `15` unit test modules (`test_adapters_and_compat.py`, `test_audit.py`, `test_broker.py`, `test_capabilities.py`, `test_cgroups.py`, `test_default_deny.py`, `test_engine.py`, `test_linux_backend.py`, `test_models.py`, `test_phase3_hardening.py`, `test_policy_configuration.py`, `test_policy.py`, `test_rpc.py`, `test_runtime_and_cli.py`, `test_session.py`, `test_step_a_hardening.py` — 16 unit files + `tests/README.md`) + `2` live/adversarial integration suites (`tests/integration/test_adversarial_security.py`, `tests/integration/test_linux_sandbox_live.py`).
- **GitHub Workflows:** `.github/workflows/monorepo-ci.yml`, `.github/workflows/uniexec-2.0.yml`.

---

## 3. Baseline Test & Lint Execution

| Profile | Command | Observed Result |
| :--- | :--- | :--- |
| **Portable CI** | `/home/uniai/.local/venv314/bin/python -m pytest packages/uniexec/tests -q --tb=short` | `162 passed, 17 skipped in 1.35s` (17 live-cgroup tests explicitly skipped when `UNIEXEC_LIVE_CGROUP_PARENT` unset) |
| **Privileged Linux CI** | `UNIEXEC_LIVE_CGROUP_PARENT=/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service /home/uniai/.local/venv314/bin/python -m pytest packages/uniexec/tests -q --tb=short` | `179 passed in 4.01s` (`0` failed, `0` skipped) |
| **Static Lint** | `/home/uniai/.local/venv314/bin/ruff check --ignore EXE002 packages/uniexec/src packages/uniexec/tests` | `All checks passed!` |

---

## 4. P0 Exit Gate

- Immutable baseline captured before any remediation changes (`UE-0001`..`UE-0015` satisfied).
- Ready to enter **Phase 1 — Forensic Security Audit (`UE-P1`)**.
