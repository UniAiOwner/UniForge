# UniForge 3.0 — Stage S1: Mathematically Grounded Self-Evolution, Plan Learning & Governance Plan (Hardened)

**Target Rating:** **9.5 – 10 / 10** across AI Science, Production Engineering, and AppSec/Governance.

---

## 1. AI Theorems, Algorithms & Quantitative Formulas (Scientific Substrate)
1. **Structural Mistake Clustering & Decay Salience (`packages/unigov/src/unigov/reflexive_learner.py`):**
   - Extract canonical structural frames: `(exception_type, module_symbol, normalized_message_template)` after scrubbing `/tmp/...`, line numbers (`:123`), hex/memory addresses (`0x[0-9a-f]+`), UUIDs, parameterized test IDs (`\[.*?\]`), and timestamps.
   - Cluster via Jaccard token-shingle similarity $J(A, B) = \frac{|A \cap B|}{|A \cup B|} \ge 0.70$ and rank clusters via **Exponential Time-Decay Salience**:
     $$S(c, t) = \sum_{e \in c} w_{\text{sev}}(e) \cdot \exp\bigl(-\lambda (t - t_e)\bigr), \quad \lambda = \frac{\ln 2}{14\text{ days}}$$
   - **Minimum Promotion Threshold:** Require cluster size $|c| \ge 3$ and $S(c, t) \ge 2.0$ before emitting candidate evolution triggers.
2. **Skill & Repair Strategy Selection (`src/uniforge/learning_pipeline.py` & `packages/uniskill/src/uniskill/learning_telemetry.py`):**
   - Model each skill/repair arm with a **Beta-Bernoulli Multi-Armed Bandit** ($\alpha_i = 1 + \text{wins}_i$, $\beta_i = 1 + \text{failures}_i$) using **Thompson Sampling** ($\theta_i \sim \text{Beta}(\alpha_i, \beta_i)$) + **UCB1** ($\hat{\mu}_i + \sqrt{\frac{2 \ln N}{n_i}}$).
   - **Auto-Demotion / Quarantine Rule:** Compute **Wilson Score 95% Lower Bound** $W_{0.95}^-(\text{wins}_i, n_i)$; if $n_i \ge 5$ and $W_{0.95}^- < 0.50$, automatically flag/quarantine the skill in `skill_quarantine_state`.
3. **Approved Plan & Invariant Retrieval (`src/uniforge/plan_learner.py` & `packages/uniskill/src/uniskill/learner.py`):**
   - Parse `PLANNING/**/*.md` and `dev_logs.txt` into strict `DistilledLesson` records:
     `{invariant_id, trigger_condition, required_action, verification_cmd, source_path, line_range, lesson_sha256, status}`.
   - **Deduplication & Temporal Supersession:** Deduplicate per `lesson_sha256` (NEVER whole-file `dev_logs.txt` hash, so appending never re-emits old lessons); skip `DEPRECATED` / `REJECTED` / `SUPERSEDED` blocks; apply **Temporal Supersession** (newer `Date:` / plan revision overrides older conflicting `invariant_id`).
   - Rank matching rules against target code via **BM25 + Reciprocal Rank Fusion (`RRF, k=60`)** over `ProjectDigitalTwin` entities.
   - Validate extracted `verification_cmd` against an allowlisted command prefix (rejecting shell metacharacters / untrusted prompt injections).
4. **Trust-Region Candidate Synthesis & Holdout Generalization (`src/uniforge/candidate_proposer.py` + `src/uniforge/uf_bm_runner.py`):**
   - **Explicit Trust-Region Bounds (TRPO-inspired):** `max_files_touched <= 1`, `max_changed_lines <= 25`, `max_candidates_per_run <= 3`, `per_trial_timeout_sec <= 10.0`.
   - **Disjoint Trigger vs Holdout Evaluation:** Run staged candidate inside `bwrap` (isolated `HOME` & `.unigov`, disabled `.git/hooks`, zero network) across:
     - Trigger rule / failing check (`must improve`), AND
     - Disjoint **Holdout Suite** (`N >= 10` distinct paired tasks in `UFBMSuiteRunner.run_paired_trials()`): require $\Delta \text{HoldoutPassRate} \ge 0.0$, paired bootstrap 95% CI lower bound $> 0$, Holm-Bonferroni $p \le 0.05$, and fixed noise floor $\epsilon$.

---

## 2. Track A — Governance, Unforgeable Provenance & Multi-Hunk Rollback (`security-appsec`)
1. **Unforgeable DB-Backed `UFBMSuiteRunner` Receipts (`src/uniforge/evolution_orchestrator.py` + `src/uniforge/uf_bm_runner.py`):**
   - `UFBMEvaluationResult` (`frozen=True`) defaults `source_tag = "SYNTHETIC_UNVERIFIED"` across BOTH `propose_and_evaluate()` (raw metrics) and `propose_and_evaluate_paired()` (raw trials).
   - `UFBMSuiteRunner.run_paired_trials(baseline_root, candidate_root)` writes an attested `runner_execution_id` receipt into `.unigov/evolution.db` bound to `(baseline_tree_sha256, candidate_sha256, eval_suite_sha256)`.
   - `approve_and_promote()` verifies that DB receipt directly (zero boolean bypasses in production; optional `allow_synthetic_unverified=True` restricted strictly to explicit test flags and logged).
2. **Harden `AntiRogueSentinel`, `approve_and_apply()` & Multi-Hunk Rollback (`packages/unigov/src/unigov/evolution.py`):**
   - **Self-Protection (`IMMUTABLE_PATTERNS`):** Lock all governance, confinement, and evolution files: `path_confinement.py`, `evolution_orchestrator.py`, `learning_pipeline.py`, `uf_bm_runner.py`, `candidate_proposer.py`, `plan_learner.py`, `assurance_gate.py`, `promotion_tx.py`, `promotion_engine.py`, `learner.py`, `learning_lifecycle.py`, `reflexive_learner.py`, `executor_verify.py`, `task_engine.py`, `evolve.py`, `evolution_and_cartography.py`, `unigov/kms.py`, `unibus/transport.py`, `pyproject.toml`, `uv.lock`, `.unigov/`, `.github/`, and package `__init__.py` paths.
   - **AST Safety:** Expand `FORBIDDEN_AST_MODULES` (`os`, `shutil`, `socket`, `urllib`, `http`, `sys`, `builtins`, `runpy`, `pickle`, `marshal`, `pty`, `code`, `codeop`, `ctypes`, `subprocess`, `importlib`) and inspect `decorator_list` across `ast.Name`, `ast.Attribute`, and `ast.Call` for `pytest.mark.skip`/`xfail`, `unittest.skip`/`skipIf`/`expectedFailure`, and inline `pytest.skip(...)`.
   - **Persist Assurance & Reject Placeholder Actors:** Store `assurance_passed`, `assurance_evidence_id`, and `candidate_sha256` on `evolution_proposals`; `approve_and_apply()` rejects placeholder actors (`""`, `"auto"`, `"system"`, `"agent"`, `"bot"`) and rejects unassured proposals (backward-compatible CLI flag `--actor` auto-runs `EvidenceAssuranceGate` or verifies `--evidence-id`; update both `src/uniforge/cli_subapps/evolve.py` and `packages/unigov/src/unigov/cli_commands/evolution_and_cartography.py`).
   - **Exact Snapshot Apply & Rollback + Append-Only `evolution_audit_log`:** Store `original_content` + `candidate_content` in `evolution_proposals` (with `ALTER TABLE` migration for existing `evolution.db`), verify `current_sha == proposal.original_sha256` on apply and fail-closed `current_sha == proposal.candidate_sha256` on rollback (never clobbering manual post-apply edits!), and add `evolution_audit_log` protected by SQLite `BEFORE UPDATE` / `BEFORE DELETE` `ABORT` triggers (never `INSERT OR REPLACE` wiping history).
3. **Eliminate RAM-Only `SkillLearningPipeline.promote_skill()` (`src/uniforge/learning_pipeline.py`):**
   - Fail closed if `db_path` / `canonical_root` are absent unless `allow_ephemeral=True` is passed explicitly in unit tests.
   - Bridge verified `EvidenceAssuranceGate` results + `DurablePromotionEngine` to persist lessons to disk and `.unigov/state.db`.

---

## 3. Track C — Production Runtime Wiring, DAG Compliance & Negative-Control Gates (`python-engineering`)
1. **Repo-Local Telemetry & Failure Hooks (`executor_verify.py`, `task_engine.py`):**
   - Always pass `storage_dir = work_root / ".unigov" / "learning"` to `ReflexiveLearner` so repo-local `.unigov/learning/reflexive_episodes.db` populates during real runs.
   - Hook `executor_verify.py` (all failure gates + `DONE` pass) and `task_engine.py` using `_record_verification_outcome(work_root, skill_id=..., outcome=...)` with explicit `skill_id` resolution (task metadata or deterministic `"unigov:executor_verify"` / `"uniforge:task_engine"` fallback) and structured `logger.warning` on error.
   - Keep `packages/uniskill/` 0-import from `unigov`/`uniforge` (preserving the 11-pillar DAG); keep heavy `EvidenceAssuranceGate` orchestration in `src/uniforge/evolution_orchestrator.py`.
2. **CLI Commands (`src/uniforge/cli_subapps/evolve.py`):**
   - `uniforge evolve propose --target <file> [--metric ...] [--repo ...] [--json]`
   - `uniforge evolve learn-plans [--repo ...] [--db-path ...] [--json]`
   - `uniforge evolve approve <id> --actor <name> [--evidence-id ...] [--repo ...]`
   - `uniforge evolve rollback <id> --actor <name> [--repo ...]`
   - `uniforge evolve telemetry [--repo ...] [--json]` (unified view of `skill_outcome_telemetry`, `evolution_audit_log`, `learning_proposals`, and `reflexive_episodes.db`).
3. **Mandatory Negative-Control & Live Verification Suite:**
   1. Spoofed `source_tag="UF_BM_SUITE_RUNNER"` without a `.unigov/evolution.db` `UFBMSuiteRunner` receipt is **blocked**.
   2. Candidate patch deleting logic or adding `@pytest.mark.skip` / `sys` / `os` is **blocked** by holdout regression + `AntiRogueSentinel`.
   3. Appending a new session to `dev_logs.txt` does **not** re-emit old `lesson_sha256` entries.
   4. Manual edit to live file after `approve_and_apply()` causes `rollback()` to **fail-closed** (`restored=False`), and multi-hunk apply+rollback preserves full file SHA-256.
   5. Normalization purity test proves recurring bugs at different line numbers merge into 1 cluster while distinct bugs in the same file stay separate.
   6. Live CLI smoke on `UniForge 3.0`: `uniforge evolve learn-plans`, `uniforge evolve propose`, `uniforge evolve telemetry` + `pytest` across all evolution/learning/pillar-gate suites (`0` errors).
