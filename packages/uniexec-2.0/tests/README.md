# UniExec 2.0 verification suite

Current tests cover policy decisions and identity binding, HMAC capability grant issuance/verification/revocation, SQLite audit persistence and tamper detection, fail-closed engine behavior, Bubblewrap/seccomp bootstrap construction, cgroup v2 resource configuration, and pre-exec cgroup gating. GitHub Actions currently reports 70 passed, 1 opt-in live test skipped, and Ruff clean on Python 3.11. Target-host isolation verification remains pending. Planned suites:
- test_policy.py — default-deny decisions and policy evaluation
- test_network_isolation.py — default-deny network and constrained egress
- test_environment_isolation.py — inherited environment and secret non-disclosure
- test_filesystem_isolation.py — allowlist and write boundaries
- test_resource_limits.py — aggregate CPU, memory, PID, storage, and output
- test_supervision.py — timeout, cancellation, process-tree cleanup
- test_platform_fail_closed.py — unsupported or degraded backend rejection

A test must not be marked as proof of a property unless it actually exercises that property on the target OS/kernel.

## Live Linux verification

The live Bubblewrap/cgroup/seccomp integration test is opt-in and is skipped by default.
On the target Linux host, configure a delegated cgroup v2 parent that has the `cpu`,
`memory`, and `pids` controllers enabled for children, then run:

```bash
UNIEXEC_LIVE_CGROUP_PARENT=/absolute/path/to/delegated/cgroup \
  python -m pytest tests/integration/test_linux_sandbox_live.py -q
```

The test exercises the real Bubblewrap launch, cgroup attachment, host-environment
secrecy, filesystem visibility and write boundaries, and a seccomp negative check for
namespace creation. A passing GitHub CI run does not replace this
target-host test. Do not enable untrusted workloads based only on the opt-in test.
