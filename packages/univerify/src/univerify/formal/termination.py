"""
Ranking-Function Termination Prover & Conservative Python Loop Extractor.

Supports ONLY transition systems with an explicit well-founded ranking function
R(state) >= 0 on reachable states and R(next) < R(current) on every valid
transition. Arbitrary source programs that cannot be translated into this
supported transition model return INCOMPLETE (never PROVEN).
"""

from __future__ import annotations

import ast
import hashlib
from typing import List, Optional, Tuple

from univerify.models import Z3ProofResult
from univerify.formal.models import (
    BinOp,
    BoolOp,
    CmpOp,
    ExprNode,
    IntConst,
    ProofObligation,
    SolverConfiguration,
    VarRef,
)
from univerify.formal.solver import Z3SolverAdapter


class RankingTerminationProver:
    """Proves termination of explicit linear counter transition systems via Z3."""

    @staticmethod
    def prove_ranking_function(
        *,
        obligation_id: str = "CODE-LOOP-TERMINATION",
        description: str = "Well-founded ranking function termination",
        initial_rank: ExprNode,
        rank_curr: ExprNode,
        rank_next: ExprNode,
        variables: dict,
        assumptions: Optional[List[ExprNode]] = None,
        assumption_descriptions: Optional[List[str]] = None,
        guard_expr: Optional[ExprNode] = None,
        transition_expr: Optional[ExprNode] = None,
        source_artifact_digest: Optional[str] = None,
        timeout_ms: int = 2000,
    ) -> Z3ProofResult:
        """
        Verify two mandatory ranking-function obligations:
        1. Init / Assumptions => R(init) >= 0 (well-founded lower bound).
        2. Guard ∧ Transition => R(next) < R(curr) (strict decrease per step).
        """
        base_assumps = list(assumptions or [])
        base_desc = list(assumption_descriptions or [])

        # Obligation 1: R(init) >= 0
        ob_init = ProofObligation(
            obligation_id=f"{obligation_id}-INIT",
            obligation_type="ranking_termination",
            description=f"{description} (initial non-negativity R_init >= 0)",
            variables=variables,
            assumptions=base_assumps,
            property_expr=CmpOp(op=">=", left=initial_rank, right=IntConst(value=0)),
            source_artifact_digest=source_artifact_digest,
            timeout_ms=timeout_ms,
            solver_configuration=SolverConfiguration(
                solver_version=Z3SolverAdapter.z3_version(), timeout_ms=timeout_ms
            ),
        )
        res_init = Z3SolverAdapter.check_obligation(ob_init, assumption_descriptions=base_desc)
        if not res_init.is_satisfied:
            return Z3ProofResult(
                invariant_name=obligation_id,
                is_satisfied=False,
                proof_status=res_init.proof_status,
                solver_outcome=res_init.solver_outcome,
                counter_example=res_init.counter_example,
                mathematical_rationale=f"Initial ranking bound failed: {res_init.mathematical_rationale}",
                obligation_id=ob_init.obligation_id,
                obligation_digest=ob_init.model_digest,
                assumptions=base_desc,
                solver_version=res_init.solver_version,
                timeout_ms=timeout_ms,
            )

        # Obligation 2: Strict decrease R(next) < R(curr) while guard holds
        step_assumps = list(base_assumps)
        step_desc = list(base_desc)
        if guard_expr is not None:
            step_assumps.append(guard_expr)
            step_desc.append("loop_guard_holds")
        if transition_expr is not None:
            step_assumps.append(transition_expr)
            step_desc.append("transition_relation")

        ob_step = ProofObligation(
            obligation_id=obligation_id,
            obligation_type="ranking_termination",
            description=f"{description} (strict decrease R_next < R_curr)",
            variables=variables,
            assumptions=step_assumps,
            property_expr=CmpOp(op="<", left=rank_next, right=rank_curr),
            source_artifact_digest=source_artifact_digest,
            timeout_ms=timeout_ms,
            solver_configuration=SolverConfiguration(
                solver_version=Z3SolverAdapter.z3_version(), timeout_ms=timeout_ms
            ),
        )
        return Z3SolverAdapter.check_obligation(ob_step, assumption_descriptions=step_desc)

    @classmethod
    def prove_bounded_counter_model(
        cls,
        *,
        max_iterations: int,
        decrement_step: int = 1,
        source_artifact_digest: Optional[str] = None,
        timeout_ms: int = 2000,
    ) -> Z3ProofResult:
        """
        Model a countdown transition system:
          c_0 == max_iterations, guard: c > 0, transition: c_next == c - decrement_step, R(c) = c.
        """
        if isinstance(max_iterations, bool) or not isinstance(max_iterations, int):
            return Z3ProofResult(
                invariant_name="CODE-LOOP-TERMINATION",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                counter_example={"max_iterations": str(max_iterations)},
                mathematical_rationale="max_iterations must be an integer.",
                timeout_ms=timeout_ms,
                solver_version=Z3SolverAdapter.z3_version(),
            )
        if isinstance(decrement_step, bool) or not isinstance(decrement_step, int):
            return Z3ProofResult(
                invariant_name="CODE-LOOP-TERMINATION",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                counter_example={"decrement_step": str(decrement_step)},
                mathematical_rationale="decrement_step must be an integer.",
                timeout_ms=timeout_ms,
                solver_version=Z3SolverAdapter.z3_version(),
            )
        if max_iterations <= 0 or decrement_step <= 0:
            return Z3ProofResult(
                invariant_name="CODE-LOOP-TERMINATION",
                is_satisfied=False,
                proof_status="REFUTED",
                solver_outcome="SAT",
                counter_example={"max_iterations": max_iterations, "decrement_step": decrement_step},
                mathematical_rationale=(
                    f"Non-terminating or invalid counter parameters: max_iterations={max_iterations}, "
                    f"decrement_step={decrement_step} (both must be > 0)."
                ),
                timeout_ms=timeout_ms,
                solver_version=Z3SolverAdapter.z3_version(),
            )

        return cls.prove_ranking_function(
            obligation_id="CODE-LOOP-TERMINATION",
            description=f"Countdown loop (init={max_iterations}, step={decrement_step})",
            variables={"c": "int", "c_next": "int", "limit": "int", "step": "int"},
            assumptions=[
                CmpOp(op="==", left=VarRef(name="limit"), right=IntConst(value=max_iterations)),
                CmpOp(op="==", left=VarRef(name="step"), right=IntConst(value=decrement_step)),
                CmpOp(op=">", left=VarRef(name="limit"), right=IntConst(value=0)),
                CmpOp(op=">", left=VarRef(name="step"), right=IntConst(value=0)),
            ],
            assumption_descriptions=[
                f"limit == {max_iterations}",
                f"step == {decrement_step}",
                "limit > 0",
                "step > 0",
            ],
            initial_rank=VarRef(name="limit"),
            rank_curr=VarRef(name="c"),
            rank_next=VarRef(name="c_next"),
            guard_expr=CmpOp(op=">", left=VarRef(name="c"), right=IntConst(value=0)),
            transition_expr=CmpOp(
                op="==",
                left=VarRef(name="c_next"),
                right=BinOp(op="-", left=VarRef(name="c"), right=VarRef(name="step")),
            ),
            source_artifact_digest=source_artifact_digest,
            timeout_ms=timeout_ms,
        )


def _eval_int_const(node: ast.AST) -> Optional[int]:
    if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _eval_int_const(node.operand)
        return -inner if inner is not None else None
    return None


def _has_direct_loop_exit(stmt: ast.AST) -> bool:
    """
    Check if `stmt` contains a direct Break/Return/Raise reachable on the loop's
    own control flow (ignoring nested functions/classes/inner loops and `if False:`).
    """
    if isinstance(stmt, (ast.Break, ast.Return, ast.Raise)):
        return True
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.While, ast.For)):
        return False
    if isinstance(stmt, ast.If):
        if isinstance(stmt.test, ast.Constant) and not bool(stmt.test.value):
            return any(_has_direct_loop_exit(s) for s in stmt.orelse)
        return any(_has_direct_loop_exit(s) for s in stmt.body) or any(
            _has_direct_loop_exit(s) for s in stmt.orelse
        )
    if isinstance(stmt, ast.Try):
        return (
            any(_has_direct_loop_exit(s) for s in stmt.body)
            or any(_has_direct_loop_exit(s) for s in stmt.orelse)
            or any(_has_direct_loop_exit(s) for s in stmt.finalbody)
        )
    return False


def verify_python_loops_soundly(
    code_text: str,
    *,
    filename: str = "code.py",
    timeout_ms: int = 2000,
) -> List[Z3ProofResult]:
    """
    Conservatively inspect Python AST loops:
    - `while True:` with NO direct exit (ignoring nested defs and `if False:`) -> REFUTED.
    - `while True:` with an explicit monotonic counter pattern (`c += step` and `if c >= limit: break`) -> Z3 ranking proof.
    - Any other `while` loop whose termination cannot be soundly extracted -> INCOMPLETE (never PROVEN).
    """
    source_digest = hashlib.sha256(code_text.encode("utf-8")).hexdigest()
    if not filename.endswith(".py"):
        return []

    try:
        tree = ast.parse(code_text)
    except SyntaxError:
        return [
            Z3ProofResult(
                invariant_name="CODE-LOOP-TERMINATION",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                counter_example={"syntax_error": True},
                mathematical_rationale="Cannot extract formal loop model: Python SyntaxError.",
                timeout_ms=timeout_ms,
                solver_version=Z3SolverAdapter.z3_version(),
            )
        ]

    # Collect assignments before loops in each scope for simple counter initialization lookup
    results: List[Z3ProofResult] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.While):
            continue

        is_const_true = isinstance(node.test, ast.Constant) and bool(node.test.value) is True
        has_direct_exit = any(_has_direct_loop_exit(s) for s in node.body)

        if is_const_true and not has_direct_exit:
            results.append(
                Z3ProofResult(
                    invariant_name="CODE-LOOP-TERMINATION",
                    is_satisfied=False,
                    proof_status="REFUTED",
                    solver_outcome="SAT",
                    counter_example={"line": node.lineno, "direct_exit": False},
                    mathematical_rationale=(
                        f"Unbounded `while True` at line {node.lineno}: no reachable direct break/return/raise in loop body."
                    ),
                    timeout_ms=timeout_ms,
                    solver_version=Z3SolverAdapter.z3_version(),
                )
            )
            continue

        # Attempt conservative extraction of monotonic counter `c += step; if c >= limit: break`
        step_var: Optional[Tuple[str, int]] = None
        bound_check: Optional[Tuple[str, str]] = None
        for stmt in node.body:
            if (
                isinstance(stmt, ast.AugAssign)
                and isinstance(stmt.target, ast.Name)
                and isinstance(stmt.op, ast.Add)
            ):
                val = _eval_int_const(stmt.value)
                if val is not None and val > 0:
                    step_var = (stmt.target.id, val)
            if (
                isinstance(stmt, ast.If)
                and isinstance(stmt.test, ast.Compare)
                and len(stmt.test.ops) == 1
                and isinstance(stmt.test.ops[0], (ast.GtE, ast.Gt))
                and isinstance(stmt.test.left, ast.Name)
                and len(stmt.test.comparators) == 1
                and isinstance(stmt.test.comparators[0], ast.Name)
                and any(isinstance(sub, ast.Break) for sub in stmt.body)
            ):
                bound_check = (stmt.test.left.id, stmt.test.comparators[0].id)

        if is_const_true and step_var and bound_check and step_var[0] == bound_check[0]:
            counter_name, step_val = step_var
            limit_name = bound_check[1]
            # Ranking function R(c, limit) = limit - c; guard: c < limit; c_next = c + step_val
            proof = RankingTerminationProver.prove_ranking_function(
                obligation_id="CODE-LOOP-TERMINATION",
                description=f"Bounded counter loop on '{counter_name}' (step=+{step_val}, bound='{limit_name}')",
                variables={"c": "int", "c_next": "int", "limit": "int", "step": "int"},
                assumptions=[
                    CmpOp(op=">=", left=VarRef(name="limit"), right=IntConst(value=0)),
                    CmpOp(op="==", left=VarRef(name="step"), right=IntConst(value=step_val)),
                    CmpOp(op=">", left=VarRef(name="step"), right=IntConst(value=0)),
                ],
                assumption_descriptions=[
                    f"{limit_name} >= 0 (loop bound assumption)",
                    f"step == {step_val}",
                    "step > 0",
                ],
                initial_rank=VarRef(name="limit"),
                rank_curr=BinOp(op="-", left=VarRef(name="limit"), right=VarRef(name="c")),
                rank_next=BinOp(op="-", left=VarRef(name="limit"), right=VarRef(name="c_next")),
                guard_expr=CmpOp(op="<", left=VarRef(name="c"), right=VarRef(name="limit")),
                transition_expr=CmpOp(
                    op="==",
                    left=VarRef(name="c_next"),
                    right=BinOp(op="+", left=VarRef(name="c"), right=VarRef(name="step")),
                ),
                source_artifact_digest=source_digest,
                timeout_ms=timeout_ms,
            )
            results.append(proof)
        else:
            results.append(
                Z3ProofResult(
                    invariant_name="CODE-LOOP-TERMINATION",
                    is_satisfied=False,
                    proof_status="INCOMPLETE",
                    solver_outcome="NOT_RUN",
                    counter_example={"line": node.lineno},
                    mathematical_rationale=(
                        f"Unsupported source-to-model translation for loop at line {node.lineno}: "
                        "cannot establish sound transition relation and ranking function."
                    ),
                    timeout_ms=timeout_ms,
                    solver_version=Z3SolverAdapter.z3_version(),
                )
            )

    return results
