# UE-SCC 1.0: Reliability & Performance Report (`UE-P5`)

| Benchmark | Observed Measurement | Notes |
| :--- | :--- | :--- |
| **Single Sandboxed Execution** | `79.60 ms` (`SINGLE_SANDBOX_MS=79.60`) | Full `bwrap --unshare-all` + `libseccomp` + delegated `cgroup v2` lifecycle |
| **4x Concurrent Sandboxed Executions** | `133.97 ms` (`CONC_4X_MS=133.97`) | 4 parallel threads with isolated cgroups & clean teardown |
| **Fail-Closed Without Opt-In** | `True` (`FAIL_CLOSED=True`) | Raises `LinuxIsolationUnavailable` when `allow_unverified_for_testing=False` |
