# UniForge — Antigravity Master Handoff

**Prepared:** 2026-12-06  
**Repository:** https://github.com/UniAiOwner/UniForge  
**Local workspace recorded in project history:** /media/uniai/UniAi/PROJECTS_MIGRATED/UniForge  
**Current development branch:** feature/uniexec-2.0-rewrite  
**Latest observed branch commit:** f57da733c96de1a31d7521db509822d547d14cf5  
**Default branch:** master  
**Handoff status:** Ready for Antigravity execution; this document is not a declaration that all tasks are complete.

---

## 1. Mission: What UniForge is

UniForge is the Sovereign Autonomous Developer Suite & Engineering Machine. It is not merely a code generator, chat assistant, or collection of disconnected agents. It is intended to be a local-first, policy-governed engineering platform that can understand a project, preserve its constraints, plan work, execute changes safely, verify results, learn from failures, and maintain a traceable engineering history.

The long-term workflow is:

Founder intent and project vision → architecture and constraints → task graph → controlled implementation → verification and adversarial review → human approval where required → auditable delivery → learning and improvement.

The governing principle is **Human Always Decides**. Autonomy may perform bounded work, but it must not invent authority, bypass policy, weaken invariants, silently expand permissions, or make irreversible decisions without approval.

## 2. Core product principles and non-negotiable invariants

1. **Human authority:** human approval remains mandatory for high-impact actions, security-boundary changes, destructive operations, external project mutation, and promotion to production.
2. **Local-first and offline-capable:** core engineering workflows must remain useful without network access; online research is an optional enhancement with a deterministic fallback.
3. **Default deny:** execution and host access are denied unless explicitly authorized by trusted policy.
4. **No ambient authority:** untrusted code must not inherit host credentials, environment secrets, filesystem access, or broad permissions.
5. **Fail closed:** when a required security capability is unavailable, reject the operation rather than silently downgrade.
6. **Traceability:** tasks, decisions, code changes, verification evidence, failures, and approvals must be attributable and auditable.
7. **Law ACC-001:** financial values use integer paise; no floating-point money arithmetic.
8. **Law-000:** no shortcuts, test suppression, fake verification, hidden bypasses, or claims unsupported by evidence.
9. **Test armor:** never delete, weaken, skip, xfail, or rewrite existing assertions merely to obtain a green build. Add new tests without damaging existing protection.
10. **Portability:** do not reintroduce machine-specific absolute paths or assumptions tied to one developer machine.
11. **Backward compatibility:** existing standalone package commands and UniExec 1.x must remain intact unless an explicitly approved migration plan says otherwise.
12. **Security honesty:** passing unit tests, a successful Bubblewrap launch, or a green CI run does not by itself prove hostile-code isolation or production readiness.

## 3. The nine sovereign pillars

The root README defines these nine integrated packages:

| Pillar | Package | Responsibility |
|---|---|---|
| 1 | packages/unigov | Governance, project vision, task DAG, invariants, drift, audit, telemetry |
| 2 | packages/uniskill | Skill discovery, routing, parity and token economy |
| 3 | packages/unimemory | Persistent multi-tier engineering memory and semantic graph |
| 4 | packages/univerify | Deterministic verification, Z3 proofs and quality gates |
| 5 | packages/uniexec | Existing UniExec 1.x sandboxed execution |
| 6 | packages/unibus | IPC, event transport, leases and work coordination |
| 7 | packages/uniwatch | Filesystem watcher and AST integrity monitoring |
| 8 | packages/triad | Python, Kotlin and Security specialist council |
| 9 | packages/deliberation | Five deliberative councils and MCTS planning |

The master CLI is provided by src/uniforge and exposes the unified engineering workflow.

## 4. Additional engineering engines in src/uniforge

The repository has grown beyond the original nine packages. The current source inventory includes:

- activator.py — workspace activation and project introspection.
- cli.py — master CLI and command registration.
- doctor.py — holistic diagnostics and package/engine discovery.
- workspace.py — workspace status and project context.
- genesis.py — vision categorization, stack recommendation, architecture blueprint and project scaffolding.
- planner.py — planning and roadmap orchestration.
- task_engine.py — task execution, dependency management, verification gates and autonomous loop.
- spec_architect.py — specification structure, wiring and architecture audits.
- repo_manager.py — GitHub/repository operations, repository hygiene and history audits.
- review_engine.py — code review and change assessment.
- android_engine.py — Android build, UI and device QA workflows.
- design_engine.py — design-system and UI generation, design learning and audit.
- invention_engine.py — research-backed invention proposals and feasibility gates.
- synthesizer.py — synthesis workflows.

UniGov 2.0 adds five cognitive organs: architecture cartography, screen/spatial intelligence, founder-vision evaluation, autonomous risk-based deliberation, and reflexive learning. UniEvolve adds protected self-improvement proposals with immutable safety gates and explicit approval.

Do not reduce UniForge's scope to the nine package names alone. Read the source, package READMEs, root README, walkthrough, development logs and planning records before changing architecture.

## 5. Current repository structure observed on GitHub

Root:
- README.md
- dev_logs.txt
- walkthrough.md
- pyproject.toml
- Makefile
- PLANNING/
- assets/
- src/uniforge/
- packages/
- tests/

The nine packages are present under packages/. The root src/uniforge directory contains the engineering engines listed above. The repository also contains historical planning documents and cognitive/GSIE records.

UniExec 2.0 is a separate package at packages/uniexec-2.0 on feature/uniexec-2.0-rewrite. It is intentionally developed alongside packages/uniexec. Do not replace or delete UniExec 1.x.

## 6. Branch and repository facts verified on 2026-12-06

- Repository: UniAiOwner/UniForge.
- Repository visibility: public.
- Default branch: master.
- The feature branch feature/uniexec-2.0-rewrite is 235 commits ahead of master and 0 behind at the time of inspection.
- The branch merge base is the current master commit 99db5842566a06076f5d377a4b157b26bb4ea4d5.
- Latest observed feature branch commit: f57da733c96de1a31d7521db509822d547d14cf5.
- No open pull request was found for the repository.
- The branch currently contains UniExec 2.0 source, tests, architecture/README docs and its GitHub Actions workflow.

These are point-in-time remote facts. Re-fetch before acting; do not assume the local checkout is clean or at the same commit.

## 7. UniExec 2.0: current implementation boundary

The separate UniExec 2.0 package is a from-scratch, policy-governed execution runtime. Its stated goals are:

- Policy enforcement outside untrusted workloads.
- Capability-based authorization; code intent is never permission.
- Default-deny filesystem, network, process, environment and host integration access.
- Whole-workload resource limits.
- Bounded inputs, outputs, storage, execution time and process creation.
- Structured, tamper-evident audit records.
- Explicit platform capabilities and fail-closed isolation.
- Human approval for configured high-impact actions.

Observed implementation includes immutable request/result contracts, a default-deny policy broker, engine/supervisor orchestration, HMAC-SHA256 capability grants, host-side action broker, host-managed execution sessions, framed JSON RPC, SQLite WAL audit ledger, experimental Bubblewrap/cgroup v2 Linux backend and a seccomp denylist bootstrap.

The package README explicitly says the backend remains experimental and the project is not production-ready. Preserve that statement until the promotion gates are empirically satisfied.

### 7.1 Critical security limitations to preserve and close

- The Linux backend is experimental and disabled by default; testing-only opt-in is required.
- A delegated cgroup v2 parent is required. UniExec must not silently alter systemd or host controller delegation.
- Current seccomp setup is a denylist, not a strict syscall allowlist.
- Aggregate storage and I/O quotas remain outstanding.
- Capability revocation is currently in-process/in-memory, not durable.
- SQLite hash-chain/HMAC detects record tampering with the host key, but tail truncation requires an external checkpoint.
- The default audit sink is in-memory unless SQLite is explicitly injected.
- Bubblewrap availability and passing unit tests are not proof of isolation.
- Target-host adversarial verification remains mandatory.

### 7.2 Latest CI evidence

Latest observed run: UniExec 2.0 checks, run #206, commit f57da733.

- Python 3.11 test step: **126 passed, 7 skipped**.
- Ruff step: **failed** on FLY002 in src/uniexec2/adapters.py at line 230.
- The failure is a lint issue in the generated prelude string construction; tests themselves passed in that run.
- Six live Linux integration tests are opt-in and skipped in standard CI when UNIEXEC_LIVE_CGROUP_PARENT is not supplied. One compatibility integration test is also opt-in.
- A prior local transcript showed Bubblewrap 0.11.0 rejecting --preserve-fds. A later branch commit, 7fb66919, explicitly removed the unsupported option and recorded live Tasks 3.2–3.5 verification. Do not reintroduce --preserve-fds. Re-run current live tests rather than relying on the old transcript.

### 7.3 Documentation conflict requiring reconciliation

The current UniExec 2.0 README describes socketpair creation, workload FD transfer, Linux backend RPC wiring and host session integration as implemented. ARCHITECTURE.md still contains earlier statements saying these integrations are pending. Read the actual code and tests, establish the true boundary, then update the stale document. Do not resolve this by copying claims from one document into another without source verification.

## 8. Historical root-level progress (not a substitute for a fresh run)

The repository development log records these milestones:

- Monorepo consolidation and master CLI.
- One-phrase workspace activation.
- UniGov hardening, drift checks, AST cache and parent milestone roll-up.
- UniVerify Z3 proofs for integer paise, touch targets and ledger balance.
- UniEvolve anti-rogue self-improvement locks and explicit approval.
- UniGov 2.0 five cognitive organs.
- Genesis vision-to-blueprint and scaffold workflow.
- Portability and zero-hardlink checks.
- Fifteen-dimension vision/plan synchronization and error telemetry.
- Researcher integration.
- Cross-platform merge and dynamic discovery.
- Screen Studio v4 integration.
- Wave 1–3 hardening across TaskEngine, AndroidEngine, SpecArchitect, UniVerify, UniBus, UniMemory, UniWatch, UniSkill, UniExec and repository management.
- Design/Learning Engine, 104-pattern knowledge bridge, adaptive five-state UI generation, Research and Invention Engine.

The development log records a 2026-12-04 result of 296 passing tests across package suites and root tests, and a 2026-12-05 root pytest result of 32 passing tests. These are historical records, not verified current results for the present branch. Re-run the current suite before publishing any test count.

## 9. Existing documents that must be read and reconciled

Read these before making new plans or code changes:

- README.md
- dev_logs.txt
- walkthrough.md
- PLANNING/antigravity_plan/uniforge_monorepo_plan.md
- PLANNING/antigravity_plan/unigov_2_autonomous_chief_architect_plan.md
- PLANNING/antigravity_plan/unigov_self_upgrade_plan.md
- PLANNING/antigravity_plan/unievolve_anti_rogue_plan.md
- PLANNING/UI_ANATOMY_BIBLE.md
- PLANNING/UI_DESIGN_100_SOURCES.md
- PLANNING/cognitive_brain_state.json
- PLANNING/gsie_task_reviews.json
- packages/uniexec-2.0/README.md
- packages/uniexec-2.0/ARCHITECTURE.md
- packages/uniexec-2.0/tests/README.md

Known stale/conflicting items:
- The root README test badge and quick-start test count do not agree.
- Historical development logs report later counts than the README badge.
- walkthrough.md contains older UniGov 2.0 test totals.
- uniforge_monorepo_plan.md describes an older diagnostic count and older package layout.
- unigov_self_upgrade_plan.md still describes gaps that later dev_logs say were completed.
- UniExec 2.0 README, ARCHITECTURE and tests README have inconsistent implementation/test claims.
- cognitive_brain_state.json reports a single :app subproject and zero entities/composables; verify whether this is stale or intentionally scoped before regenerating it.

Treat source code, tests, Git history and reproducible command output as evidence. Planning documents are intent/history, not proof that code exists.

## 10. Antigravity execution protocol

1. Start by inspecting the local workspace: pwd, git status, git remote -v, current branch, HEAD SHA, recent commits, submodules and available disk/runtime prerequisites.
2. Do not discard, reset, clean, rebase, force-push or overwrite existing work. Preserve dirty/untracked user work.
3. Fetch the remote and compare local state with origin/master and origin/feature/uniexec-2.0-rewrite. Do not switch branches until local work is safe.
4. Use feature/uniexec-2.0-rewrite for UniExec 2.0 work. Do not push this work directly to master.
5. For each task: inspect relevant code → reproduce the issue → identify root cause → make the smallest safe change → add focused tests → run focused tests → run full relevant suites → inspect diff → update docs/logs → commit.
6. Never claim a test passed unless the command output or CI evidence exists. Distinguish PASS, FAIL, SKIP and BLOCKED.
7. Never use unsafe automated lint fixes without inspecting the resulting diff.
8. Never remove or weaken existing tests, security assertions, approval gates, invariants or audit records to make a task green.
9. Keep changes scoped and reviewable. One coherent task per commit where practical.
10. Never enable untrusted production execution or claim security readiness until all explicit promotion gates pass on the target host.
11. Do not modify external user projects during UniForge development. Use synthetic fixtures and temporary workspaces unless the Founder explicitly approves a specific external target.
12. Ask the Founder only when a genuine product/security decision or irreversible approval is needed. Do not ask questions already answered in these documents.

## 11. Definition of done

A task is complete only when:
- Its acceptance criteria are met.
- The relevant test evidence is recorded.
- No existing test or invariant has been weakened.
- The final diff is reviewed for unintended changes and secrets.
- Documentation and development logs reflect the actual state.
- The task ledger records the commit SHA and PASS/FAIL/SKIP/BLOCKED status.

A milestone is not complete merely because code was generated or a planning document was written.

## 12. Immediate next action

Open PLANNING/ANTIGRAVITY_EXECUTION_BACKLOG_2026-12-06.md and execute the P0 tasks in order. First resolve the current Ruff FLY002 failure, then re-run the UniExec 2.0 test suite and CI, then perform target-host live verification. Do not merge UniExec 2.0 into UniExec 1.x or master as part of this handoff.
