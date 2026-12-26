# Phase 3 — Task 3 Assurance (`JvmGradleBubblewrapRunner`)

- **Target:** `packages/uniexec/src/uniexec/platforms/jvm_gradle.py`
- **Live `/proc/self/cgroup` inside `bwrap`:** `/user.slice/user-1000.slice/user@1000.service/app.slice/run-rbdb2f781c8b440448f1954ab9f82f1af.scope`
- **Live cgroup v2 limits verified on scope:** `memory.max=6442450944` (6 GiB), `cpu.max=200000 100000` (200%), `pids.max=256`.
- **Gap Note:** If `systemd-run` is absent on host, `use_systemd_cgroup` currently skips wrapping rather than failing closed (`PARTIALLY_VERIFIED` on missing-`systemd-run` fail-closed; `VERIFIED` on live Pop!_OS enforcement).
