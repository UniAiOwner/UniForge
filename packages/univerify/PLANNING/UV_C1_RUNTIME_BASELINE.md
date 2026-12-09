# UV-C1.1 — Forensic Runtime Discovery & Baseline

**Date:** 2026-12-09  
**Campaign:** `UV-C1` (UniExec Runtime Enablement for UniVerify)  
**Status:** Baseline Recorded (Zero Implementation Mutations Applied)

---

## 1. Forensic Findings

| Area | Empirical Observation |
| :--- | :--- |
| **Host System Python** | `/usr/bin/python3` -> symlink to `/usr/bin/python3.12` (**Python `3.12.3`**) |
| **User Venv Python** | `/home/uniai/.local/venv314/bin/python` (Python `3.14.10`, outside `/usr`, `/lib`, `/lib64`) |
| **Bubblewrap Version** | `bubblewrap 0.11.0` |
| **UniExec Python Discovery** | `packages/uniexec/src/uniexec/runtime.py:117-124` (`_resolve_sandbox_python()`) falls back to `/usr/bin/python3` when `sys.executable` is outside `("/usr", "/lib", "/lib64")` |
| **Bubblewrap Mounts** | `packages/uniexec/src/uniexec/platforms/linux.py:64,122,237-284` restricts `runtime_mounts` to `("/usr", "/lib", "/lib64")`, runs `--clearenv --unshare-all --new-session --die-with-parent`, recreates `/lib`, `/lib64`, `/bin` symlinks, binds `workspace_ro_dir` `--ro-bind`, and mounts `--tmpfs /tmp` when `enable_scratch_tmp=True` |
| **Python Isolation** | Sandbox invokes Python with `-I` (isolated mode: ignores `PYTHON*` env vars and disables user `site-packages`) |
| **Host Pytest Inventory** | `pytest==9.2.0` (`pluggy==1.7.0`, `iniconfig==2.3.1`, `packaging==26.3`, `pygments==2.21.0`) in `/home/uniai/.local/venv314` — **NOT** present in `/usr/bin/python3.12` |
| **Host Fallback Policy** | `packages/univerify/src/univerify/test_runner.py` & `execution/uniexec_adapter.py`: **Host fallback DENIED** (`HOST_FALLBACK_DENIED` / `INCOMPLETE`) |
| **JUnit XML Parsing** | `UniExecAdapter._parse_junit_xml` (`uniexec_adapter.py:132-165`) parses JUnit XML from `/tmp/junit.xml` cleanly without regex heuristics |

---

## 2. Live Reproduction Result
Running `UniExecAdapter.run_pytest(...)` inside live `LinuxBubblewrapBackend` on a valid `test_sample.py`:
- **Result:** Fails closed as **`INCOMPLETE`** (`PYTEST_MISSING` / `No module named 'pytest'`).
- **Root Cause:** `/usr/bin/python3.12` inside the read-only `/usr` mount has stdlib `unittest` (which passes live `bwrap`), but has no `pytest` package or locked dependencies, and `LinuxSandboxConfig.__post_init__` rejects any `runtime_mounts` outside `/usr`, `/lib`, `/lib64`.

---

## 3. Recommended Next Architecture (`UV-C1.2` .. `UV-C1.4`)
1. Provision a dedicated, immutable, versioned Python `3.12.3` virtual environment (using `/usr/bin/python3.12`) with pinned `pytest`, `pluggy`, `iniconfig`, `packaging`, `pygments` + `requirements.lock` + `manifest.json` (`sha256` integrity verification) under an explicit trusted runtime root (e.g. `packages/uniexec/runtimes/python-pytest/` or `/opt/uniexec/runtimes/python-pytest/`).
2. Extend `UniExec` (`LinuxSandboxConfig` / runtime loader) to verify the trusted runtime manifest & SHA-256 hashes BEFORE launching `bwrap`, mount the validated runtime **read-only** (`--ro-bind`) at a stable path inside the sandbox, and invoke `<trusted_runtime>/bin/python -I -m pytest -p no:cacheprovider ...` with third-party plugin autoload disabled (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`).
3. Consume the resulting runtime contract from `UniVerify` (`UniExecAdapter.run_pytest`) with zero host fallback.
