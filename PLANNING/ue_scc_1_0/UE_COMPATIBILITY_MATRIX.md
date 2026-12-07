# UE-SCC 1.0: Compatibility Matrix (`UE-P5`)

| Component | Verified Version / Requirement | Status |
| :--- | :--- | :--- |
| **Python** | `Python 3.14.10` (`>= 3.12`) | Verified |
| **Bubblewrap** | `bubblewrap 0.11.0` | Verified |
| **Linux Kernel** | `7.1.5-76070105-generic` (cgroup v2 unified hierarchy) | Verified |
| **libseccomp** | `libseccomp.so.2` | Verified |
| **Portable CI Profile** | `169 passed, 18 skipped` (when `UNIEXEC_LIVE_CGROUP_PARENT` unset) | Explicit `SKIPPED` |
| **Privileged Linux Profile** | `187 passed in 5.09s` (`UNIEXEC_LIVE_CGROUP_PARENT` set) | Verified (`0` skipped) |
