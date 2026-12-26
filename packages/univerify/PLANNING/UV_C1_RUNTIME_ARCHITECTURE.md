# UV-C1 Runtime Architecture

**Component:** `UniExec` (`packages/uniexec`) + `UniVerify` (`packages/univerify`)  
**Status:** IMPLEMENTED & VERIFIED  

## 1. Architecture Overview

UV-C1 provisions an immutable, version-pinned, SHA-256 verified Python + `pytest` runtime for `UniExec`'s Bubblewrap sandbox so `UniVerify` (`TestRunner` / `UniExecAdapter.run_pytest`) executes pytest suites inside isolated sandboxes with zero host-side `pytest` fallback.

```
UniVerify (TestRunner / UniExecAdapter.run_pytest)
   │
   ▼
UniExecAdapter._build_backend(require_pytest_runtime=True)
   │
   ├──▶ uniexec.trusted_runtime.verify_trusted_runtime(runtime_dir)
   │       ├── Path traversal & symlink escape rejection  ──▶ INVALID
   │       ├── Approved root check                          ──▶ INVALID
   │       ├── Manifest & requirements.lock presence        ──▶ INCOMPLETE
   │       ├── SHA-256 verification of 517 tracked files    ──▶ INVALID
   │       └── Live `-I` probe (Python 3.12.3, pytest 9.2.0)──▶ INCOMPLETE / TRUSTED
   │
   ▼
LinuxBubblewrapBackend(LinuxSandboxConfig(trusted_runtime_dir=...))
   │
   ├── --ro-bind <trusted_runtime_dir> <trusted_runtime_dir>
   ├── --ro-bind <workspace_root> <workspace_root>
   ├── --tmpfs /tmp (writable scratch only; --basetemp=/tmp/pytest_tmp)
   ├── --unshare-all (network denied by default)
   ├── --setenv PYTEST_DISABLE_PLUGIN_AUTOLOAD 1
   ├── seccomp-allowlist + PR_SET_NO_NEW_PRIVS + cgroup v2 + RLIMIT_*
   └── <trusted_runtime>/runtime/bin/python -I -c <bootstrap>
           │
           ▼
       pytest.main([target, '-q', '-p', 'no:cacheprovider',
                    '--basetemp=/tmp/pytest_tmp', '--junitxml=/tmp/junit.xml'])
           │
           ▼
       Strict ElementTree JUnit XML Parser ──▶ PASS | FAIL | INCOMPLETE | INVALID
```

## 2. Trusted Runtime Layout & Storage

Because `/media/uniai/UniAi/` does not enforce POSIX permissions, the live trusted runtime is provisioned on the POSIX `ext4` filesystem at:
- Runtime root: `/home/uniai/.local/share/uniexec/runtimes/python-pytest/`
- Lockfile: `requirements.lock` (mirrored in `packages/uniexec/runtimes/python-pytest/requirements.lock`)
- Manifest: `manifest.json` (517 SHA-256 tracked files, `runtime_id: "uniexec-python-pytest"`, `python_version: "3.12.3"`, `pytest_version: "9.2.0"`)
- Virtual environment: `runtime/bin/python` -> `/usr/bin/python3.12` with isolated `pyvenv.cfg` (`include-system-site-packages = false`)

## 3. Isolation Invariants

1. **Python `-I` Retained:** Isolated mode (`-I`) blocks `PYTHON*` environment variables and `~/.local` user site-packages. For trusted runtimes only, `-S` is omitted so `pyvenv.cfg` loads the runtime's own `site-packages` cleanly.
2. **Plugin Autoload Disabled:** `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` is enforced both via `bwrap --setenv` and inside the sandbox bootstrap script.
3. **Scoped Scratch Syscalls:** When `trusted_runtime_dir` is configured, `seccomp` permits `/tmp` scratch operations (`mkdir`, `mkdirat`, `rmdir`, `unlink`, `unlinkat`, `rename`, `renameat`, `renameat2`) solely on the ephemeral `--tmpfs /tmp` while `/`, `/usr`, workspace, and trusted runtime remain `--ro-bind` (`EROFS`).
4. **Zero Host Fallback:** Missing runtime -> `INCOMPLETE`; tampered/untrusted runtime -> `INVALID`; host `pytest` is never invoked.
