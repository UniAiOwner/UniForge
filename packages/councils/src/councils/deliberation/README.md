# `councils.deliberation`

System 2 deliberative reasoning layer combining the 5 Living Councils, Monte Carlo Tree Search (UCT) planning, and the `UniCortexFrontalLobe` executive coordinator.

## Files

- [`__init__.py`](__init__.py) — Exports `MCTSPlanner`, `SovereignCouncilsEngine`, `UniCortexFrontalLobe`.
- [`five_councils.py`](five_councils.py) — Implements `SovereignCouncilsEngine`.
- [`mcts_planner.py`](mcts_planner.py) — Implements `MCTSNode` and `MCTSPlanner`.
- [`frontal_lobe.py`](frontal_lobe.py) — Implements `UniCortexFrontalLobe`.

## Components & Invariants

### `SovereignCouncilsEngine` ([`five_councils.py`](five_councils.py))
Evaluates a `topic` and `spec_or_code` across five specialized councils (`deliberate_plenary`), each ratifying at `consensus_score >= 0.75`:
1. **Architecture & Domain** (`evaluate_architecture_and_domain`): Penalizes high class density (`> 6`) and wildcard imports (`import *`).
2. **Surfaces & Interaction** (`evaluate_surfaces_and_interaction`): Penalizes sub-`48.dp` Compose touch targets and hardcoded `1080`/`1920` dimensions.
3. **Data & Hardware** (`evaluate_data_and_hardware`): Enforces Law ACC-001 (flags `Float`/`Double` monetary fields) and forbids `fallbackToDestructiveMigration`.
4. **Security & AppSec** (`evaluate_security_and_appsec`): Enforces Law-000 (flags `@Suppress`, `@file:Suppress`, `# type: ignore`, `# noqa`), `eval`/`exec`, and `usesCleartextTraffic="true"`.
5. **Devil's Advocate & Risk** (`evaluate_devils_advocate_and_risk`): Checks abstraction density (`Factory`/`Manager` > 3) and missing `try:`/`catch`/`assert` error boundaries.

### `MCTSPlanner` ([`mcts_planner.py`](mcts_planner.py))
Runs UCT (`uct_score` with default `exploration_constant=1.414`, `max_depth=4`, `num_simulations=12`) over candidate `MCTSAction` trajectories, caching simulation results in `_sim_cache`. When `uniexec` is available, candidate patches are evaluated in `UniExec` (`VERIFIED_LOCAL`); `TrajectoryPlan.is_sound` requires `overall_value >= 0.70`.

### `UniCortexFrontalLobe` ([`frontal_lobe.py`](frontal_lobe.py))
Coordinates `deliberate()` and `plan_complex_task()`:
- Acquires/releases `council.deliberation_mutex` on `UniBus` (when `unibus` is installed) and publishes `council.decision_ratified` or `council.proposal_rejected`.
- Runs `univerify.gatekeeper.Gatekeeper().verify_code()` (when `univerify` is installed).
- Requires `ratified_count >= 4`, `artifact_score >= 0.75`, and `z3_proved == True` for plenary ratification.
- Optionally queries/persists lessons and verdicts via an injected `memory_engine` (`recall`, `store_fact`).

## Honest Limitations

- `SovereignCouncilsEngine` uses deterministic regex/string heuristics rather than an AST parser or LLM; complex semantic defects outside those patterns will not lower council scores.
- If `unibus` or `univerify` are not installed, `UniCortexFrontalLobe` degrades by skipping bus mutex/events or `Gatekeeper` checks (`artifact_score=1.0`, `z3_proved=True`).
