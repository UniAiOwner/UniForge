# UniExec 2.0

**Status:** Core API, policy broker, supervisor orchestration, an experimental Linux Bubblewrap plus cgroup v2 backend, a host-side signed capability authority, a narrow host capability broker, host-managed execution sessions, and a durable SQLite audit ledger are implemented. The backend remains experimental and has not been verified on the target host; this project is not production-ready.

UniExec 2.0 is an independent, from-scratch execution runtime for UniForge. It is developed alongside the existing packages/uniexec/ implementation. The original package is intentionally untouched.

## Goals
- Enforce execution policy outside the untrusted workload.
- Use capability-based authorization; code intent is never permission.
- Default-deny filesystem, network, process, environment, and host integration access.
- Apply resource limits to the whole execution workload, not merely individual processes.
- Bound input, output, storage, execution time, and process creation.
- Produce structured, tamper-evident execution audit records.
- Make platform security capabilities explicit and fail closed when required isolation is unavailable.
- Preserve the UniForge principle: **Human Always Decides**.

## Non-goals for the first milestone
- No automatic replacement or modification of UniExec 1.x.
- No claim of VM-grade isolation from AST validation or a subprocess alone.
- No Windows untrusted-code execution until a genuine OS isolation backend is implemented and verified.
- No broad host mounts or implicit access to user home directories.
- No self-granting permissions or silent privilege escalation.

## Implemented in the current milestone
- Immutable execution request/result contracts.
- Default-deny policy broker with actor/task binding, source-size and timeout checks.
- Human-approval gates for configured high-impact capabilities.
- Supervisor orchestration that authorizes before backend invocation.
- Fail-closed behavior when no backend is configured.
- Host-side HMAC-SHA256 capability grants with actor/task/scope binding, expiry, and in-process revocation.
- A host-only capability broker that verifies grants immediately before each registered action, rejects unknown actions and mismatched/expired/revoked grants, freezes JSON-like arguments, and audits authorization before dispatch.
- A host-managed execution session contract with CREATED → ACTIVE → CLOSED states. The session holds signed grants privately, binds actor/task/policy-decision identity, derives required capabilities from the broker registry, dispatches only while active, adds session IDs to host-action audit records, and revokes grants on close.
- A host-side, sequential framed-JSON RPC transport primitive connected to the experimental Linux backend through a local socketpair and a single preserved workload file descriptor. It accepts only `request_id`, `action_id`, and `arguments`; validates frame sizes, duplicate keys, JSON types/depth, request budgets, and socket timeouts; dispatches through the host session; and bounds/sanitizes responses. Live Bubblewrap + delegated cgroup v2 execution remains to be verified on a target host.
- Thread-safe in-memory audit sink and optional SQLite WAL ledger with hash-chain/HMAC verification.
- Automated tests cover policy, capability grants, session lifecycle and dispatch, RPC framing and validation, audit integrity, Linux backend construction, and cgroup v2 fail-closed configuration. The opt-in live Linux integration test is present but skipped in standard CI; target-host cgroup, Bubblewrap, and seccomp verification remains pending.

**Integration boundary:** The execution session, broker, and RPC protocol remain host-authoritative. The experimental Linux backend creates a local socketpair, passes only the workload endpoint through the trusted gate launcher into Bubblewrap, and serves the host endpoint with a session-bound RPC transport. The workload receives no grant token and cannot supply actor/task identity or session authority. This wiring has unit/CI coverage, but live Bubblewrap + delegated cgroup v2 execution has not yet been verified on the target host. Do not describe this milestone as end-to-end capability enforcement.

The Linux backend is an early enforcement layer, not a complete security boundary, and its execution path is disabled by default. An explicit testing-only opt-in is required even for controlled execution. The backend now requires an explicitly delegated cgroup v2 parent. A trusted gate process is attached to the workload cgroup before it execs Bubblewrap; aggregate memory, CPU quota, PID, swap, and group-wide OOM controls are configured before untrusted source is released. The bootstrap now requires libseccomp, sets `PR_SET_NO_NEW_PRIVS`, and installs a denylist for high-risk syscalls before user code starts. This is not a syscall allowlist and does not replace kernel/host verification. Host-side HMAC-SHA256 capability grants bind issuer, actor, task, capability, scope, policy decision, and expiry; verification is constant-time and in-process revocation is supported. Revocation is not durable. Aggregate storage/I/O quotas and a full adversarial verification suite remain outstanding. The SQLite ledger uses a hash chain plus host-keyed HMAC; external checkpoints are required to detect tail truncation, and the default engine sink remains in-memory unless SQLite is injected. Per-process rlimits remain supplementary controls. Bubblewrap availability and passing unit tests do not prove isolation. Keep untrusted execution disabled until the remaining controls are implemented and verified on the target host.

## Linux environment preflight

Call `LinuxBubblewrapBackend(config).preflight()` to obtain a read-only `LinuxPreflightReport`. It checks the Linux platform, Bubblewrap executable, libseccomp resolution, Python runtime mounts, the configured cgroup v2 parent, required `cpu`/`memory`/`pids` controllers, child-controller delegation, and parent write/search access. The report exposes `ready`, `checks`, and `failures`. This inspection does not create a cgroup, enable controllers, change permissions, or modify systemd configuration. A passing report is a prerequisite check, not proof that a workload cgroup can be created or that Bubblewrap isolation works; only the live integration test can establish those runtime behaviors. The Bubblewrap command also recreates `/lib`, `/lib64`, and `/bin` symlink aliases only when their resolved targets are already covered by the configured read-only runtime mounts; this preserves ELF interpreter paths on usr-merged distributions without widening filesystem exposure.

## Linux cgroup v2 prerequisite
The experimental backend requires a pre-created delegated cgroup v2 parent. The parent must expose and have enabled the `cpu`, `memory`, and `pids` controllers for child cgroups. UniExec does not modify the host's controller delegation or systemd configuration. Set `LinuxSandboxConfig.cgroup_parent` explicitly; if the path is absent, not delegated, or lacks `cgroup.kill`, execution is rejected. I/O bandwidth and aggregate writable-storage quotas are not implemented yet.

## Initial architecture
1. **API / Engine** — validates requests and coordinates execution.
2. **Policy Broker** — evaluates policy and produces a scoped execution decision.
3. **Capability Authority + Execution Session + Host Capability Broker + RPC Transport** — issues signed grants, holds them in trusted host memory, binds them to an execution session, and verifies every registered host action. The host-side framed-JSON transport, workload RPC helper, Linux backend socketpair, and trusted-gate FD pass-through are implemented; live sandbox verification is tracked separately.
4. **Platform Backend** — Linux Bubblewrap, cgroup v2 CPU/memory/PID enforcement, and an experimental libseccomp denylist are implemented; target-host verification remains required.
5. **Resource Controller** — enforces workload-level CPU, memory, process, storage, and I/O budgets.
6. **I/O Gateway** — bounded input/output channels; no ambient host handles.
7. **Audit Ledger** — records actor, task, session, policy version, granted capabilities, runtime identity, and outcome.
8. **Verification Suite** — adversarial, isolation, resource exhaustion, regression, and platform tests.

## Proposed workload ↔ host RPC flow

The diagram below is the target trust boundary for workload-mediated host actions. The RPC protocol is being implemented incrementally; this diagram is a proposed flow, not a claim that the Linux workload is already connected to it.

Source: [`docs/workload-host-rpc-flow.mmd`](docs/workload-host-rpc-flow.mmd)

```mermaid
flowchart TD
    W["Untrusted Workload"] -->|Framed JSON request| C["Restricted RPC Channel"]
    C --> G["Host RPC Transport Gateway"]
    G --> V["Frame + Schema + Size Validation"]
    V --> S["Host Execution Session"]
    S --> B["Capability Broker"]
    B --> R["Registered Action + Scope Resolution"]
    R --> A["Grant / Actor / Task / Expiry Verification"]
    A -->|Authorized| H["Trusted Host Handler"]
    A -->|Denied| D["Bounded Error Response"]
    H --> L["Audit Ledger"]
    H --> O["Bounded JSON Result"]
    O --> C
    D --> C
    S -. "Session close / revoke grants" .-> C
```

## Development policy
Implementation proceeds in small, reviewable milestones. A security feature is not considered complete until its enforcement and negative tests exist. Documentation must distinguish implemented, tested, and merely planned controls.

## Continuous integration
A GitHub Actions workflow runs the Python 3.11 test suite and Ruff checks for changes to this package. Passing CI is a code-quality checkpoint only; it does not prove OS isolation or security against hostile workloads.

## Verification and promotion gate
UniExec 2.0 will be compared against UniExec 1.x on the same laptop and test corpus. Promotion requires:
- All required tests pass on the target environment.
- No known critical/high security regression remains unresolved.
- Isolation, environment secrecy, filesystem boundaries, network policy, and resource limits are tested directly.
- Failure modes are fail-closed and diagnosable.
- Performance and resource costs are measured rather than estimated.
- API compatibility and migration impact are documented.

Only after this evidence-based review should a merge or replacement be considered.
