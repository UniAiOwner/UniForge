# Phase 7 — Production Trust Call-Site Audit (`allow_unverified_for_testing`)

**Status:** `SEC-02 CLOSED` (All 6 production/diagnostic call sites migrated to `allow_unverified_for_testing=False, trust_mode="VERIFIED_LOCAL"`, verified by `tests/test_sec02_production_trust.py`).

| File | Symbol / Call | Classification | Assessment |
|---|---|---|---|
| `packages/unigov/src/unigov/unified_invocation.py` | `LinuxSandboxConfig(allow_unverified_for_testing=False, trust_mode="VERIFIED_LOCAL")` | Production (`SANDBOX_REQUIRED`) | Enforces live `verify_sandbox_trust_posture`; fails closed on `TRUST_GATE_FAILED`. |
| `packages/unigov/src/unigov/executor.py` | `LinuxSandboxConfig(allow_unverified_for_testing=False, trust_mode="VERIFIED_LOCAL")` | Production | Enforces live `verify_sandbox_trust_posture`; no host fallback. |
| `packages/unigov/src/unigov/doctor.py` | `build_default_compat_engine(allow_unverified_for_testing=False, trust_mode="VERIFIED_LOCAL")` | Diagnostic | Doctor probe exercises live `VERIFIED_LOCAL` gate. |
| `packages/univerify/src/univerify/execution/uniexec_adapter.py` | `LinuxSandboxConfig(allow_unverified_for_testing=False, trust_mode="VERIFIED_LOCAL")` | Production Adapter | Enforces `VERIFIED_LOCAL` trust gate; no host fallback. |
| `packages/triad/sovereign_triad/python_specialist.py` | `build_default_compat_engine(allow_unverified_for_testing=False, trust_mode="VERIFIED_LOCAL")` | Specialist | Enforces `VERIFIED_LOCAL` trust gate. |
| `packages/deliberation/mcts_planner.py` | `build_default_compat_engine(allow_unverified_for_testing=False, trust_mode="VERIFIED_LOCAL")` | Planner | Enforces `VERIFIED_LOCAL` trust gate. |
