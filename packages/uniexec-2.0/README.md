# UniExec 2.0

**Status:** Core API, policy broker, and supervisor orchestration implemented. No production isolation backend exists yet; not verified or production-ready.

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
- Thread-safe in-memory development audit sink.
- Unit tests for policy decisions, fail-closed behavior, and audit outcomes (not yet run in this environment).

The backend is currently an interface only. The test fake is not an isolation boundary. Do not execute untrusted code through a custom backend until the Linux isolation implementation and its verification suite are complete.

## Initial architecture
1. **API / Engine** — validates requests and coordinates execution.
2. **Policy Broker** — evaluates policy and produces a scoped execution decision.
3. **Capability Registry** — issues narrow, task-scoped capabilities.
4. **Platform Backend** — creates the OS isolation boundary (Linux-first).
5. **Resource Controller** — enforces workload-level CPU, memory, process, storage, and I/O budgets.
6. **I/O Gateway** — bounded input/output channels; no ambient host handles.
7. **Audit Ledger** — records actor, task, policy version, granted capabilities, runtime identity, and outcome.
8. **Verification Suite** — adversarial, isolation, resource exhaustion, regression, and platform tests.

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