# UV-C1 Implementation Report

**Component:** `UniExec` + `UniVerify`  
**Status:** COMPLETE  

## Summary of Changes

### 1. Trusted Runtime Packaging (`UV-C1.2`)
- Provisioned isolated Python 3.12.3 virtual environment at `/home/uniai/.local/share/uniexec/runtimes/python-pytest/runtime` with pinned dependencies:
  - `pytest==9.2.0`
  - `pluggy==1.7.0`
  - `iniconfig==2.3.1`
  - `packaging==26.3`
  - `pygments==2.21.0`
- Committed pinned lockfile at `packages/uniexec/runtimes/python-pytest/requirements.lock` (without committing generated venv binaries).

### 2. Manifest & Integrity Verifier (`UV-C1.3`)
- Added `packages/uniexec/src/uniexec/trusted_runtime.py`:
  - `RuntimeVerificationResult`, `generate_runtime_manifest`, `verify_trusted_runtime`, `DEFAULT_TRUSTED_RUNTIME_ROOT`, `DEFAULT_PYTEST_RUNTIME_DIR`, `APPROVED_RUNTIME_ROOTS`.
  - Generates and verifies `manifest.json` with SHA-256 digests across 517 tracked files, plus live `-I` Python + `pytest` version probe.

### 3. Bubblewrap Integration (`UV-C1.4`)
- Updated `packages/uniexec/src/uniexec/platforms/linux.py`:
  - Added `LinuxSandboxConfig.trusted_runtime_dir` with `__post_init__` path validation and `preflight()` `"trusted_runtime"` check.
  - Pre-execution verification via `verify_trusted_runtime()` inside `_build_command()`.
  - Read-only mount (`--ro-bind`) of `trusted_runtime_dir` into Bubblewrap and `--setenv PYTEST_DISABLE_PLUGIN_AUTOLOAD 1`.
  - Invokes `rt_res.python_executable -I -c <bootstrap>` (retaining `-I`, omitting `-S` only when `trusted_runtime_dir` is set so `pyvenv.cfg` loads the runtime's isolated `site-packages`).
  - Added `/tmp` scratch syscalls (`mkdir`, `mkdirat`, `rmdir`, `unlink`, `unlinkat`, `rename`, `renameat`, `renameat2`) to `seccomp` allowlist when `trusted_runtime_dir` is set so `pytest` capture and `--basetemp=/tmp/pytest_tmp` operate inside ephemeral `--tmpfs /tmp`.

### 4. UniVerify Adapter Wiring (`UV-C1.5`)
- Updated `packages/univerify/src/univerify/execution/uniexec_adapter.py`:
  - Extended `_build_backend` with `require_pytest_runtime: bool = False` and `trusted_runtime_dir: Optional[str] = None`.
  - Updated `run_pytest` to require the verified trusted runtime, map `INVALID|...` vs `INCOMPLETE|...` cleanly into `TestRunResult.status`, enforce `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, and pass `-p no:cacheprovider --basetemp=/tmp/pytest_tmp --junitxml=/tmp/junit.xml`.
- Updated `packages/univerify/tests/test_test_runner_uvm_r2.py` to test missing runtime via `UNIEXEC_PYTEST_RUNTIME_DIR` pointing to a non-existent path under `DEFAULT_TRUSTED_RUNTIME_ROOT`.
