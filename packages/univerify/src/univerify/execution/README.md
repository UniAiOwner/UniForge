# `univerify.execution`

Fail-closed sandboxed test execution bridge (`UVM-R2`) routing UniVerify Level 4 test runs into `uniexec` Bubblewrap + delegated `cgroup v2`.

## Modules

| File | Responsibility |
|---|---|
| [`__init__.py`](__init__.py) | Exports `UniExecAdapter`, `compute_workspace_digest` |
| [`uniexec_adapter.py`](uniexec_adapter.py) | `UniExecAdapter` (`run_pytest`, `run_unittest`, `run_python_inline`, `run_python_script`) using `uniexec.platforms.linux.LinuxBubblewrapBackend` and `uniexec.trusted_runtime.verify_trusted_runtime` |
| [`uniexec_helpers.py`](uniexec_helpers.py) | `compute_workspace_digest`, `_resolve_target_within_workspace` (path traversal & symlink escape guard), `parse_junit_xml` (strict `xml.etree.ElementTree`, no regex), `build_execution_request`, `build_pytest_script`, `build_unittest_script`, `build_python_inline_script`, `classify_execution_result` |

## Key Invariants

- **Zero host fallback**: If `uniexec` is unimportable, `discover_delegated_cgroup_parent()` returns `None`, `LinuxBubblewrapBackend.preflight()` fails, or `verify_trusted_runtime` fails for `python-pytest`, `UniExecAdapter` returns `TestRunResult(passed=False, status="INCOMPLETE" | "INVALID")` and never executes on the host.
- **Workspace confinement**: `_resolve_target_within_workspace` rejects targets escaping `workspace_root` (`PATH_ESCAPE_DENIED`) and records pre/post workspace SHA-256 digests (`pre_workspace_digest`, `post_workspace_digest`).
- **Trusted pytest runtime**: `run_pytest` requires a verified read-only `python-pytest` runtime (`UNIEXEC_PYTEST_RUNTIME_DIR` or `~/.local/share/uniexec/runtimes/python-pytest`).

## Limitations

- Requires Linux with Bubblewrap (`bwrap`), `libseccomp`, and a delegated `cgroup v2` parent (`cpu`, `memory`, `pids`). On non-Linux hosts or environments without delegated cgroups, Level 4 execution returns `INCOMPLETE`.
