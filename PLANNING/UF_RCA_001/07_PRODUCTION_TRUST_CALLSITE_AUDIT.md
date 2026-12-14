# Phase 7 — Production Trust Call-Site Audit (`allow_unverified_for_testing`)

| File & Line | Symbol / Call | Classification | Assessment |
|---|---|---|---|
| `packages/unigov/src/unigov/unified_invocation.py:649` | `LinuxSandboxConfig(allow_unverified_for_testing=True)` | Production (`SANDBOX_REQUIRED`) | Requires `discover_delegated_cgroup_parent()` + `bwrap`; never falls back to host. |
| `packages/unigov/src/unigov/executor.py:905` | `allow_unverified_for_testing=True` | Production | Explicitly opts into experimental Linux sandbox; requires `AUTHORIZATION_REQUIRED` to remove globally. |
| `packages/unigov/src/unigov/doctor.py:319` | `build_default_compat_engine(allow_unverified_for_testing=True)` | Diagnostic | Doctor probe only. |
| `packages/univerify/src/univerify/execution/uniexec_adapter.py:139` | `allow_unverified_for_testing=True` | Production Adapter | Opt-in preserved; no host fallback. |
| `packages/triad/sovereign_triad/python_specialist.py:195` | `build_default_compat_engine(allow_unverified_for_testing=True)` | Specialist | Opt-in preserved. |
| `packages/deliberation/mcts_planner.py:60` | `build_default_compat_engine(allow_unverified_for_testing=True)` | Planner | Opt-in preserved. |
