# UV-C1 Security Validation Report

**Component:** `UniExec` + `UniVerify`  
**Status:** VERIFIED  

## Security Controls & Adversarial Verification

| Control | Mechanism | Verified Outcome |
| :--- | :--- | :--- |
| **Fail-Closed Integrity Gate** | `verify_trusted_runtime` checks SHA-256 of 517 files against `manifest.json` before `bwrap` launch | Tampered `pytest/__init__.py` -> `INVALID` (`C1-RT-06`) |
| **Path Traversal Defense** | Rejects `..` path segments and paths outside `APPROVED_RUNTIME_ROOTS` | Traversal / untrusted root -> `INVALID` (`C1-RT-07`, `C1-LV-06`, `C1-LV-07`) |
| **Symlink Escape Defense** | Rejects symlinked runtime root and symlinked files inside runtime | Symlink escape -> `INVALID` (`C1-RT-08`) |
| **Immutable Read-Only Runtime** | `--ro-bind <trusted_runtime_dir> <trusted_runtime_dir>` in Bubblewrap | Write attempt inside `bwrap` raises `EROFS` (`C1-RT-10`, `C1-LV-10`) |
| **Python Isolated Mode (`-I`)** | `python -I` ignores `PYTHON*` env vars and `~/.local` user site-packages | `site.ENABLE_USER_SITE is False`; host `PYTHONPATH` stripped (`C1-RT-09`, `C1-LV-12`) |
| **Plugin Autoload Blocked** | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` via `bwrap --setenv` and bootstrap | Confirmed `os.environ.get('PYTEST_DISABLE_PLUGIN_AUTOLOAD') == '1'` (`C1-LV-11`) |
| **Network Isolation** | Bubblewrap `--unshare-all` without network interface | `socket.connect(('1.1.1.1', 80))` fails with `OSError` (`C1-LV-09`) |
| **Zero Host Fallback** | `UniExecAdapter.run_pytest` never calls host `pytest` when runtime is missing | `subprocess.run` host pytest guard never triggered; returns `INCOMPLETE` (`C1-LV-05`, `C1-LV-08`) |
| **POSIX Storage Placement** | Runtime stored on `ext4` (`~/.local/share/uniexec/runtimes/python-pytest`), not `/media/uniai/UniAi/` | Full POSIX permission & symlink semantics preserved |
