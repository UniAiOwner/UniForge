# `uniexec` Core Package

Core supervisor, policy, capability, RPC, audit, and runtime package (`__version__ = "2.0.0a0"`). Re-exports primary contracts in [`__init__.py`](__init__.py).

## Modules

| Module | Responsibility |
|---|---|
| [`__init__.py`](__init__.py) | Public exports (`UniExecEngine`, `PolicyBroker`, `CapabilityAuthority`, `CapabilityBroker`, `ExecutionSession`, `ExecutionSessionManager`, `HostRPCTransport`, `SQLiteAuditSink`, models) |
| [`models.py`](models.py) | Immutable `ExecutionRequest`, `ExecutionResult`, `AuditRecord`, `ExecutionStatus` |
| [`policy.py`](policy.py) | Default-deny `PolicyBroker`, `ExecutionPolicy`, `PolicyContext`, timeout/size/surrogate checks, human approval gates (`approved_capabilities`) |
| [`capabilities.py`](capabilities.py) | HMAC-SHA256 `CapabilityAuthority`, `CapabilityGrant`, `CapabilityError`, and durable `SQLiteRevocationStore` |
| [`session.py`](session.py) | Thread-safe `CREATED -> ACTIVE -> CLOSED` `ExecutionSession` (`ExecutionSessionState`) & `ExecutionSessionManager` |
| [`broker.py`](broker.py) | `CapabilityBroker` & `HostAction` with argument deep-freezing and audit-before-dispatch |
| [`rpc.py`](rpc.py) | Framed JSON RPC (`HostRPCTransport`, `WorkloadRPCClient`, `create_rpc_socketpair`, `RPCProtocolError`) with replay & handler deadline guards |
| [`io_gateway.py`](io_gateway.py) | `WorkspaceIOGateway` blocking traversal, symlinks (`O_NOFOLLOW`), and enforcing atomic writes & byte quotas |
| [`adapters.py`](adapters.py) | 13 capability-gated `HostAction` adapters (UniMemory, UniVerify, UniBus, Research, Council, Git) |
| [`backend.py`](backend.py) | `ExecutionBackend` protocol and `BackendResult` |
| [`engine.py`](engine.py) | `UniExecEngine` coordinating policy, session lifecycle, backend execution, and audit (fails closed with `NO_VERIFIED_BACKEND` if `backend=None`) |
| [`compat.py`](compat.py) | `CompatUniExecEngine` & `LegacyExecutionResult` over `UniExecEngine` |
| [`runtime.py`](runtime.py) | `build_default_compat_engine()`, `_resolve_sandbox_python()`, and `discover_delegated_cgroup_parent()` |
| [`trusted_runtime.py`](trusted_runtime.py) | `verify_trusted_runtime`, `verify_trusted_parser_runtime`, `generate_runtime_manifest`, and `RuntimeVerificationResult` for `python-pytest`, `kotlin-psi`, and `typescript-ast` |
| [`parser_sandbox.py`](parser_sandbox.py) | `run_isolated_parser` executing `uniexec-kotlin-psi` and `uniexec-typescript-ast` inside Bubblewrap (`2 MiB` input / `1 MiB` output cap, zero host fallback) |
| [`audit.py`](audit.py) | `InMemoryAuditSink`, `SQLiteAuditSink` (HMAC hash-chain), `AuditHead`, `AuditIntegrityError`, `save_checkpoint` / `load_checkpoint` |
| [`cli.py`](cli.py) | Dependency-free CLI (`version`, `doctor`, `eval`, `run`) |

## Sub-Packages

- [`platforms/`](platforms/README.md) — Linux Bubblewrap, `libseccomp`, `cgroup v2`, and offline JVM/Gradle sandbox backends

## Key Invariants

- **Non-executing default**: `UniExecEngine(backend=None)` refuses execution (`NO_VERIFIED_BACKEND`).
- **TCB boundary**: Capability tokens, signing keys, and audit logs never cross the `socketpair` RPC boundary into the untrusted workload.
- **Zero-dependency core**: All modules in `src/uniexec/` use Python 3.11+ stdlib only.
