# UniExec 2.0 verification suite

Current tests cover policy decisions, identity binding, approval gates, malformed inputs, fail-closed engine behavior, Bubblewrap command construction, cgroup v2 controller prerequisites, configured resource limits, and pre-exec cgroup gating. The current baseline passes GitHub Actions: 48 tests passed on Python 3.11 and Ruff reported no issues. Laptop-specific OS isolation verification is still pending. Tests will be added alongside each enforcement feature. Planned suites:
- test_policy.py — default-deny decisions and policy evaluation
- test_capabilities.py — scope, expiry, issuer, and task binding
- test_environment_isolation.py — inherited environment and secret non-disclosure
- test_filesystem_isolation.py — allowlist and write boundaries
- test_network_isolation.py — default-deny network and constrained egress
- test_resource_limits.py — aggregate CPU, memory, PID, storage, and output
- test_supervision.py — timeout, cancellation, process-tree cleanup
- test_platform_fail_closed.py — unsupported or degraded backend rejection

A test must not be marked as proof of a property unless it actually exercises that property on the target OS/kernel.