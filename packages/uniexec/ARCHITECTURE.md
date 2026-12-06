# UniExec 2.0 — Architecture Baseline

**Document state:** Mixed. Core API, policy evaluation, supervisor orchestration, Linux Bubblewrap launch, cgroup v2 CPU/memory/PID enforcement, an experimental seccomp denylist, a host-side HMAC capability authority, a narrow host capability broker, and host-managed execution session lifecycle are implemented. A SQLite WAL audit ledger with a SHA-256 chain and host-keyed HMAC verification is implemented experimentally. External head checkpoints are needed to detect tail truncation.

## 1. Trust model
### Trusted computing base (TCB)
Keep the TCB small and explicit:
- UniExec supervisor / engine
- Policy decision, capability issuance, execution session, and host capability broker code
- Platform isolation backend
- Resource enforcement controller
- Minimal bootstrap and I/O boundary

The submitted program, generated code, imported packages, task payloads, and tool outputs are untrusted.

### Core invariants
1. Untrusted code never decides its own permissions.
2. No ambient authority: access is granted only through explicit, scoped capabilities.
3. Deny by default.
4. Policy evaluation occurs before workload creation.
5. Required isolation unavailable = execution denied.
6. Resource budgets apply to the complete workload/process tree.
7. The supervisor remains outside the workload's writable namespace.
8. Human approval is required for configured high-impact actions.
9. Every decision and execution outcome is attributable to a task and policy version.
10. Capability tokens and signing keys remain in trusted host memory; they are never exposed through the session API.

## 2. Request lifecycle
Request → Validate → Policy Decision → Capability Grant → Host Execution Session → Isolated Launch → Supervise → Collect Bounded Result → Audit

The host-managed session has explicit CREATED → ACTIVE → CLOSED states. It binds actor ID, task ID, policy decision, and the grants issued for that decision. Dispatch is allowed only while ACTIVE; the session derives the action's required capability from the trusted broker registry and supplies the session-bound actor/task identity. Closing the session blocks further dispatch and revokes its grants. Session lifecycle and host-action audit records carry the session ID.

For host integrations, each individual action follows a separate boundary: trusted session identity → registered action lookup → scope derivation → grant verification → pre-dispatch audit → trusted host handler. The broker and session contract are implemented as host-side primitives. A sequential, bounded framed-JSON RPC transport now accepts only request ID, registered action ID, and arguments, then dispatches through the host session. It rejects caller-supplied identity/grant fields, duplicate JSON keys, malformed or oversized frames, non-finite values, excessive nesting, and oversized results. It serves an already-established socket only: socketpair creation, descriptor transfer through Bubblewrap, Linux backend integration, and engine-managed session lifetime are not implemented yet.

Any failed mandatory stage terminates before untrusted code runs. Runtime failures trigger process-tree termination, cleanup, and an audit outcome.

## 3. Planned modules
| Module | Responsibility |
|---|---|
| models.py | Immutable request/result/audit contracts — implemented |
| engine.py | Lifecycle orchestration and fail-closed backend gate — implemented; session lifecycle integration pending |
| policy.py | Default-deny policy evaluation and approval gates — implemented |
| capabilities.py | Host-side HMAC-signed, task-scoped capability grants and verification — experimental |
| session.py | Host-managed CREATED/ACTIVE/CLOSED lifecycle, grant custody, scoped dispatch, and close-time revocation — implemented as a host primitive |
| broker.py | Static host action registry, per-dispatch grant verification, scoped argument handling, and audit-before-dispatch — experimental; backend integration pending |
| rpc.py | Bounded sequential framed-JSON transport to an existing host-owned socket — host primitive implemented; socket creation, workload connection, and backend integration pending |
| platforms/base.py | Platform backend contract |
| platforms/linux.py | Bubblewrap namespace launcher and read-only runtime mounts — experimental |
| platforms/cgroups.py | Delegated cgroup v2 CPU, memory, and PID limits — experimental |
| resource_controller.py | Workload-wide resource budgets |
| io_gateway.py | Bounded stdin/stdout/stderr and file exchange |
| audit.py | In-memory development sink and SQLite WAL hash-chain/HMAC ledger — implemented experimentally |
| integrity.py | Runtime/bootstrap/dependency identity checks |

Names and boundaries may change during implementation, but the invariants must not be weakened without an explicit design review.

## 4. Linux-first isolation target
The Linux backend currently implements an initial Bubblewrap launch profile: `--unshare-all` (including network isolation), read-only configured runtime mounts, no writable scratch mount, cleared environment, wall-clock supervision, per-process rlimits, and combined streaming output bounds. It now requires a delegated cgroup v2 parent, attaches a trusted gate process to the workload cgroup before that process execs Bubblewrap, and configures aggregate memory, CPU quota, PID limits, swap denial, and group-wide OOM behavior before source is sent to the sandbox. The bootstrap now sets `PR_SET_NO_NEW_PRIVS` and loads a libseccomp denylist for selected high-risk syscalls before user code. This is not a complete syscall allowlist. Aggregate storage/I/O quotas and a complete adversarial test suite remain outstanding. Its execution path is disabled by default and requires an explicit testing-only opt-in. Treat it as an intermediate engineering milestone, not a production security boundary.

The complete target remains defense in depth:
- User, mount, PID, IPC, UTS, and network namespaces as required by policy.
- Minimal filesystem assembled from explicit mounts.
- Explicit environment allowlist; inherited host environment is not passed through.
- Dedicated unprivileged identity and carefully controlled namespace mappings.
- cgroup v2 workload-level CPU, memory, and PID controls are implemented experimentally; I/O controls remain pending.
- An initial libseccomp high-risk syscall denylist is implemented experimentally; a strict allowlist and syscall-surface review remain future hardening.
- Bounded tmpfs / scratch storage and output streaming limits.
- Process-tree supervision, timeout handling, and reliable cleanup.

Bubblewrap may be used as one component, but its presence alone is not a security proof. Each required property needs a direct test on the target kernel and configuration.

## 5. Capability model
Capabilities are explicit, narrow, task-scoped, and time-bounded. Examples:
- workspace.read — read only within an authorized workspace.
- workspace.write — write only to an approved task output area.
- network.egress — disabled by default; if enabled, destination and protocol constrained.
- memory.read / memory.write — broker-mediated, scoped access.
- event.publish — publish only approved event types to an authorized bus.
- lease.acquire / lease.release — constrained by resource and task identity.

A capability grant identifies issuer, actor, task, scope, expiry, policy version, and the originating decision. The host authority signs canonical claims with HMAC-SHA256; verification binds expected actor/task/capability/scope, checks expiry, and supports in-process revocation. The signing key remains in the host process and must never be exposed to the workload. Revocation state is currently in-memory only. Grant issuance and host-side broker verification now exist. The broker accepts only statically registered host actions, verifies actor/task/capability/scope/expiry/revocation on every dispatch, freezes JSON-like arguments, and records authorization before invoking a handler. The execution session holds grants privately and does not expose serialized tokens through its public API. It supplies trusted actor/task identity to the broker and revokes grants when closed. The broker is not yet connected to a workload-facing tool transport or Linux backend, and registered handlers remain trusted code that must independently enforce their resolved resource scope.

## 6. Resource budget
The policy must define limits for wall-clock duration, aggregate CPU, aggregate memory, process count, open file descriptors, per-file and total writable storage, input size, output bytes (enforced while streaming), and optional I/O bandwidth.

Per-process rlimits may supplement but must not be mistaken for aggregate workload limits.

## 7. Platform policy
Linux is the initial supported untrusted-execution target. Other platforms must report their actual isolation guarantees. A platform that cannot satisfy the selected policy must reject untrusted execution rather than silently downgrade to a normal subprocess.

## 8. Verification matrix
- Policy default-deny and capability scope
- Session lifecycle transitions, task/actor binding, and close-time revocation
- Environment-variable and secret-file non-disclosure
- Filesystem allowlist and write-boundary enforcement
- Network isolation and explicit egress policy
- Process creation and process-tree cleanup
- Aggregate CPU, memory, PID, storage, and output exhaustion
- Timeout, cancellation, supervisor crash, and cleanup behavior
- Import/call obfuscation and AST guard regression (defense-in-depth only)
- Malformed request and serialization fuzzing
- Runtime integrity and dependency reproducibility
- Platform capability detection and fail-closed behavior

## 9. Current implementation boundary
The engine still returns BLOCKED when no backend is injected. The Linux Bubblewrap backend can be explicitly injected for controlled testing, but must not be enabled for untrusted production workloads until the syscall policy is reviewed and tested on target kernels, capability grants are consumed and enforced by host brokers, the session contract is integrated with a trusted workload transport and engine lifecycle, the SQLite audit ledger is integrated with an externally stored checkpoint, and target-host adversarial verification passes. The backend protocol is not a proof of isolation. The default audit sink remains in-memory; the optional SQLite ledger detects row tampering with its host-held HMAC key, but tail truncation requires an external checkpoint. Policy approval context must be supplied by a trusted host-side caller; untrusted workload code must never construct or alter that context.

## 10. Promotion criteria
No security rating or production-readiness claim is made from code inspection alone. Promotion requires repeatable tests, target-laptop verification, documented residual risks, and a side-by-side comparison with UniExec 1.x.
