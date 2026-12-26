# `univerify.formal`

Typed formal proof obligation ASTs, Z3 SMT solver adapter, and conservative ranking-function termination prover (`UVM-R1`).

## Modules

| File | Responsibility |
|---|---|
| [`__init__.py`](__init__.py) | Exports AST node types, `ProofObligation`, `SolverConfiguration`, `canonical_sha256`, `ExpressionCompileError`, `Z3SolverAdapter`, `RankingTerminationProver`, `verify_python_loops_soundly` |
| [`models.py`](models.py) | Typed expression AST (`VarRef`, `IntConst`, `RealConst`, `BoolConst`, `UnaryOp`, `BinOp`, `CmpOp`, `BoolOp`), `SolverConfiguration`, `ProofObligation` (auto-computes `model_digest`), `canonical_sha256` |
| [`solver.py`](solver.py) | `Z3SolverAdapter` (`check_obligation`, `z3_version`), `ExpressionCompileError` |
| [`termination.py`](termination.py) | `RankingTerminationProver` (`prove_ranking_function`, `prove_bounded_counter_model`) and `verify_python_loops_soundly` (conservative Python AST loop extractor) |

## Proof Semantics & Invariants

`Z3SolverAdapter.check_obligation` enforces sound SMT semantics:

1. **Input validation**: Rejects undeclared variables, type mismatches, non-finite `RealConst` (`NaN`/`Inf`), and booleans in `IntConst` -> `proof_status="INVALID"`, `solver_outcome="NOT_RUN"`.
2. **Vacuity rejection**: When `assumptions` are non-empty, checks `And(assumptions)` satisfiability first. Contradictory assumptions (`UNSAT`) return `proof_status="INVALID"`, never vacuous `PROVEN`.
3. **Negated property check**: Checks `And(assumptions) ∧ Not(property_expr)` under `timeout_ms`:
   - `z3.unsat` -> `PROVEN` (`is_satisfied=True`)
   - `z3.sat` -> `REFUTED` (`is_satisfied=False`, extracts typed `counter_example`)
   - `z3.unknown` / timeout -> `INCOMPLETE` (`is_satisfied=False`)

## Honest Limitations

- `verify_python_loops_soundly` only proves `for i in range(...)` loops with constant integer bounds/steps and `while` loops matching an explicit linear countdown counter pattern (`R(c) = c`). General `while` loops or complex control flow return `INCOMPLETE` (never `PROVEN`).
- Requires `z3-solver>=4.13.0` at import time.
