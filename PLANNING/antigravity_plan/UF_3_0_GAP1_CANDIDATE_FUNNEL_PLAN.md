# UniForge 3.0 — Gap 1 Plan: Mathematically Grounded Candidate Funnel & Fault-Guided Synthesis (Hardened)

**Goal:** Close Gap 1 (Candidate Synthesis Complexity) so complex logic/bug-fix patches from agents, LLMs, developers, or `ReflexiveLearner` clusters can be localized, ranked, sandboxed, and verified with the same mathematical rigor and fail-closed governance as Stage S1.

---

## 1. Exact AI Theorems, Algorithms & Formulas (Zero Duplication with Stage S1)
1. **Fault Localization — Ochiai + Decay Salience + Blast-Radius Damping (`packages/unigov/src/unigov/reflexive_learner.py` + `src/uniforge/candidate_proposer.py`):**
   - For each candidate module $m$:
     $$S_{\text{Ochiai}}(m) = \frac{e_f(m)}{\sqrt{(e_f(m) + n_f(m)) \cdot (e_f(m) + e_p(m)) + \epsilon}}, \quad \epsilon = 10^{-9}$$
     $$\tilde{S}_{\text{decay}}(m) = 1 - \exp\!\left(-\frac{S_{\text{decay}}(C_m, t)}{2.0}\right)$$
     $$\text{TargetScore}(m) = (1 - I(m)) \cdot \Big(0.6\, S_{\text{Ochiai}}(m) + 0.4\, \tilde{S}_{\text{decay}}(m)\Big) \cdot \frac{1}{1 + 0.25 \ln(1 + B(m))}$$
   - **Data Sources:** $e_f(m), n_f(m)$ come from `reflexive_episodes.db`; $e_p(m)$ is sourced from `.unigov/state.db` (`skill_outcome_telemetry` / `verification_runs` passing counts touching $m$, defaulting to `0` if absent); $S_{\text{decay}}(C_m, t)$ reuses `compute_decay_salience`; $B(m)$ is `transitive_blast_radius` from `self_awareness.py`; $I(m) \in \{0,1\}$ is `is_immutable_kernel`. Select targets with $\text{TargetScore}(m) \ge 0.35$ (and require `has_tests=True` when $B(m) \ge 3$).
2. **Multi-Candidate Exploration & Normalized MDL Occam's Razor Ranking (`src/uniforge/candidate_proposer.py`):**
   - **Persistent UCT Bandit:** Persist $(N, n_a, \bar{R}_a)$ per operator $a$ in SQLite table `synthesis_operator_stats` inside `.unigov/evolution.db`:
     $$\text{UCT}(a) = \bar{R}_a + c\sqrt{\frac{\ln N}{n_a + 1}}, \quad N = \max\!\left(2, \sum_j n_j\right), \quad c = 1.0$$
     Prioritize unvisited operators ($n_a = 0$) first; reward $R_a = \max(0.0, 1.0 - \mathcal{L}(h))$ if candidate passes all gates else $0.0$. Cap at `max_candidates_per_run <= 3`.
   - **Pareto Filter + Normalized MDL Loss:** Keep Pareto non-dominated candidates over $(\text{pass\_rate}, \text{retrieval\_recall}, -\Delta_{\text{lines}}, -\text{latency\_ms})$, then minimize:
     $$\mathcal{L}(h) = \Big[(1 - \text{pass\_rate}(h)) + 0.05 \cdot \frac{\text{latency\_ms}(h)}{\max(\text{latency\_ms}(h_0), 1)}\Big] + 0.15 \cdot \Big(0.5\,\frac{D_{\text{AST}}(T_0, T_h)}{0.20} + 0.5\,\frac{\Delta_{\text{lines}}(h)}{25}\Big)$$
     with `zlib`-compressed AST MDL ratio $\frac{\text{len}(\text{zlib}(\text{ast.dump}(T_h)))}{\max(\text{len}(\text{zlib}(\text{ast.dump}(T_0))), 1)}$ recorded in `CandidateComplexityReport` as tie-breaker.
3. **Anti-Overfitting, Generalization & Goodhart Defense (`src/uniforge/candidate_proposer.py`):**
   - **AST Structural Divergence Bound (KL-analog on Multiset):** Let $N(T)$ be a **multiset (`Counter`)** of `(ast_node_type, depth_bucket)` signatures, with small-file denominator floor `40`:
     $$D_{\text{AST}}(T_0, T_h) = \frac{|N(T_0) \triangle N(T_h)|}{\max(|N(T_0)|, 40)} \le 0.20$$
   - **Empirical Dev vs. Holdout Generalization Gate:** Partition cluster/suite checks into $\mathcal{D}_{\text{dev}}$ and disjoint $\mathcal{D}_{\text{hold}}$ ($\ge 20\%$ or $\ge 1$ distinct episode signature per cluster + submodular max-coverage selection over `UFBMSuiteRunner` held-out tasks), enforcing:
     $$\text{Gap}(h) = \text{PassRate}(h, \mathcal{D}_{\text{dev}}) - \text{PassRate}(h, \mathcal{D}_{\text{hold}}) \le 0.05, \quad \text{PassRate}(h, \mathcal{D}_{\text{hold}}) \ge \text{PassRate}(h_0, \mathcal{D}_{\text{hold}})$$
   - **Cyclomatic & Structural Caps:** `candidate_cyclomatic <= 15`, cyclomatic delta `<= +3`, AST nesting depth `<= 8`, max line length `<= 200` chars.
   - **Silent Behavior Deletion Invariant:** Public `def`/`async def`/`class` symbol counts and `assert` counts must not drop below baseline; no function body gutted to `pass`/`...`/constant-only return.

---

## 2. Engineering Architecture & 11-Pillar DAG Preservation
1. **Shared Staging Funnel (`src/uniforge/candidate_proposer.py`):**
   - Extract `_stage_and_evaluate_candidates(...)` so `propose_for_target`, `propose_from_candidate`, and `propose_from_clusters` all share the exact same `tempfile.TemporaryDirectory` -> `bwrap` check -> `EvolutionOrchestrator.propose_and_evaluate_paired(n_trials >= 10)` -> `UFBMSuiteRunner` DB receipt pipeline.
   - **`EvidenceItem` Ordering Fix (`src/uniforge/evolution_orchestrator.py`):** Inside `propose_and_evaluate_paired()`, when `evidence_items` is empty and `stat_report.runner_execution_id` is present (`source_tag == "UF_BM_SUITE_RUNNER"`), build the `EvidenceItem` directly from `stat_report` (`evidence_id=stat_report.runner_execution_id`, `command="UFBMSuiteRunner.run_paired_trials"`, `revision_id=cand_sha256[:12]`, `passed=stat_report.promote_allowed`, `fresh=True`) *before* calling `self.propose_and_evaluate(...)`.
   - `propose_from_candidate(...)`: Supports `--candidate-file` OR single-file unified diff `--patch-file`. Strict in-memory parser: requires **exactly 1** file diff, verifies `--- a/<rel_target>` and `+++ b/<rel_target>` match `--target` (or extracts `target_file` when `--target` is omitted), and requires 100% exact context-line + line-number matching (no fuzzy offsets), `0 < changed_lines <= 25`, `n_trials >= 10`.
   - `propose_from_clusters(...)`: Reads `.unigov/learning/reflexive_episodes.db`, ranks `(rule, file_path)` via Ochiai × Decay Salience × Blast-Radius, and routes top targets through the candidate funnel.
2. **CLI Integration (`src/uniforge/cli_subapps/evolve.py`):**
   - `uniforge evolve propose [--target <file>] [--candidate-file <path> | --patch-file <path>] [--n-trials 10] [--json]`
   - `uniforge evolve propose-clusters [--recurrence 2] [--max-targets 1] [--n-trials 10] [--json]`
   - Preserves `packages/unigov` and `packages/uniskill` 0-import from `uniforge` (11-pillar DAG intact).

---

## 3. Fail-Closed AppSec & Governance Controls (`evolution.py` + `candidate_proposer.py`)
1. **Confinement, `O_NOFOLLOW` + `S_ISREG` & Input Hygiene:** Open `--candidate-file` / `--patch-file` with `os.O_RDONLY | os.O_NOFOLLOW`, verify `stat.S_ISREG(st.st_mode)` (blocking FIFOs/devices/sockets), validate path via `resolve_confined_path(..., reject_hardlinks=True)`, enforce `<= 256 KB` size cap, UTF-8 only, and reject Trojan Source Bidi/zero-width Unicode (`U+202A..U+202E`, `U+2066..U+2069`, `U+200B..U+200D`) and null bytes.
2. **Differential AST Safety (`AntiRogueSentinel`):**
   - Keep `AntiRogueSentinel`'s existing critical execution blocklist (`eval`, `exec`, `__import__`, `compile`, `subprocess`, `ctypes`, `os`, `sys`, etc.) **whole-file**.
   - Enforce the expanded gadget/module blocklist (`getattr`, `setattr`, `delattr`, `globals`, `locals`, `vars`, `open`, `breakpoint`, `input`, `__builtins__`, `__subclasses__`, `__globals__`, `__code__`, `__mro__`, `pathlib`, `io`, `tempfile`, `multiprocessing`, `threading`, `signal`, `gc`, `inspect`, `mmap`, `fcntl`, `resource`, `ssl`, `socketserver`, `webbrowser`) **strictly on newly added/modified AST nodes (`cand_nodes - orig_nodes`)** so existing files that import `pathlib` or `io` at the top are not falsely broken.
3. **Mandatory `bwrap` + Unconditional DB Receipt + Non-Auto-Apply:**
   - External/LLM candidates MUST run inside `bwrap` (`--unshare-net --unshare-pid --unshare-ipc --unshare-uts --die-with-parent --new-session`, isolated `HOME`, `PYTHONDONTWRITEBYTECODE=1`, `timeout <= 10s`) AND `EvolutionOrchestrator.check_isolation()` must return `verified=True`; zero host `ast.parse` fallback for external candidates.
   - `SandboxEvolutionEngine.approve_and_apply()` enforces `self.ledger.verify_runner_receipt(proposal.runner_execution_id, candidate_sha256=proposal.candidate_sha256)` unconditionally by default (`require_runner_receipt: bool = True`, only relaxed via explicit `allow_synthetic_unverified=True` in unit tests), and rejects automated/LLM actor names (`""`, `"auto"`, `"system"`, `"agent"`, `"bot"`, `"llm"`, `"ai"`, `"model"`, `"claude"`, `"gemini"`, `"gpt"`, `"codex"`).
   - Maximum proposer terminal state: `EvolutionStatus.PENDING_APPROVAL`.

---

## 4. Verification Strategy
- Extend `tests/test_stage_s1_self_evolution.py` with:
  1. **Ochiai + Decay + Blast-Radius ranking test:** Demotes immutable/high-blast-untested modules and ranks failing target module highest.
  2. **AppSec negative controls:** Multi-file diff, header spoofing, fuzzy offset, `O_NOFOLLOW`/FIFO/oversized file, Trojan Bidi, newly added reflection (`getattr`/`__subclasses__`), silent behavior deletion, and `>20%` AST divergence are all **blocked**; pre-existing `pathlib` import in baseline file is **allowed**.
  3. **Goodhart / Overfitting & MDL Occam tests:** Overfitted patch (`PassRate(dev)=1.0, PassRate(hold)=0.0`) rejected by generalization gap `> 0.05`; smaller MDL patch strictly outranks larger equal-pass-rate patch; small-file (`< 40` AST nodes) 3-line fix is **not** falsely rejected.
  4. **Full E2E funnel:** Valid external bug-fix (`<= 25` lines) passes `bwrap` + `UFBMSuiteRunner` DB receipt -> `PENDING_APPROVAL` -> human `approve --actor shoeb` -> `rollback --actor shoeb` restores exact SHA-256.
  5. `ruff`, `pytest`, `tests/test_pillar_gates.py`, and live `uniforge evolve propose-clusters` smoke.
