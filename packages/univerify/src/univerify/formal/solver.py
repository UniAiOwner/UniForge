"""
Centralized Z3 Solver Adapter for UniVerify 2.0.

Enforces:
1. Obligation & expression validation (rejects NaN/Inf, unknown vars, type errors -> INVALID).
2. Explicit assumption-consistency check (empty assumptions allowed; UNSAT assumptions -> INVALID vacuous).
3. Violation query A ∧ ¬P (UNSAT -> PROVEN, SAT -> REFUTED + counterexample, UNKNOWN/timeout -> INCOMPLETE).
4. Bounded solver timeout and Z3Exception containment.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional
import z3

from univerify.models import Z3ProofResult
from univerify.formal.models import (
    BinOp,
    BoolConst,
    BoolOp,
    CmpOp,
    ExprNode,
    IntConst,
    ProofObligation,
    RealConst,
    UnaryOp,
    VarRef,
    VarSort,
)


class ExpressionCompileError(ValueError):
    """Raised when a proof obligation expression is malformed or ill-typed."""


def _z3_value_to_python(val: z3.ExprRef) -> Any:
    if z3.is_true(val):
        return True
    if z3.is_false(val):
        return False
    if z3.is_int_value(val):
        return val.as_long()
    if z3.is_rational_value(val):
        num = val.numerator_as_long()
        den = val.denominator_as_long()
        return num / den if den != 1 else float(num)
    return str(val)


class Z3SolverAdapter:
    """Safe, timeout-bounded Z3 SMT adapter with vacuity rejection."""

    @staticmethod
    def z3_version() -> str:
        return z3.get_version_string()

    @classmethod
    def _compile_expr(
        cls,
        node: ExprNode,
        z3_vars: Dict[str, z3.ExprRef],
        var_sorts: Dict[str, VarSort],
    ) -> z3.ExprRef:
        if isinstance(node, VarRef):
            if node.name not in z3_vars:
                raise ExpressionCompileError(f"Undeclared variable '{node.name}' in expression.")
            return z3_vars[node.name]
        if isinstance(node, IntConst):
            return z3.IntVal(node.value)
        if isinstance(node, RealConst):
            if math.isnan(node.value) or math.isinf(node.value):
                raise ExpressionCompileError(f"Non-finite RealConst '{node.value}' is invalid.")
            return z3.RealVal(str(node.value))
        if isinstance(node, BoolConst):
            return z3.BoolVal(node.value)
        if isinstance(node, UnaryOp):
            inner = cls._compile_expr(node.operand, z3_vars, var_sorts)
            if node.op == "not":
                if not z3.is_bool(inner):
                    raise ExpressionCompileError("Unary 'not' requires a boolean operand.")
                return z3.Not(inner)
            if node.op == "neg":
                if z3.is_bool(inner):
                    raise ExpressionCompileError("Unary 'neg' cannot apply to boolean operand.")
                return -inner
        if isinstance(node, BinOp):
            left = cls._compile_expr(node.left, z3_vars, var_sorts)
            right = cls._compile_expr(node.right, z3_vars, var_sorts)
            if z3.is_bool(left) or z3.is_bool(right):
                raise ExpressionCompileError(f"Arithmetic operator '{node.op}' cannot apply to booleans.")
            if node.op == "+":
                return left + right
            if node.op == "-":
                return left - right
            if node.op == "*":
                return left * right
        if isinstance(node, CmpOp):
            left = cls._compile_expr(node.left, z3_vars, var_sorts)
            right = cls._compile_expr(node.right, z3_vars, var_sorts)
            if z3.is_bool(left) or z3.is_bool(right):
                if node.op not in ("==", "!="):
                    raise ExpressionCompileError(f"Ordered comparison '{node.op}' invalid for booleans.")
            if node.op == "==":
                return left == right
            if node.op == "!=":
                return left != right
            if node.op == "<":
                return left < right
            if node.op == "<=":
                return left <= right
            if node.op == ">":
                return left > right
            if node.op == ">=":
                return left >= right
        if isinstance(node, BoolOp):
            compiled = [cls._compile_expr(a, z3_vars, var_sorts) for a in node.args]
            for c in compiled:
                if not z3.is_bool(c):
                    raise ExpressionCompileError(f"Boolean operator '{node.op}' requires boolean arguments.")
            return z3.And(*compiled) if node.op == "and" else z3.Or(*compiled)
        raise ExpressionCompileError(f"Unsupported AST node: {type(node).__name__}")

    @classmethod
    def check_obligation(
        cls,
        obligation: ProofObligation,
        *,
        assumption_descriptions: Optional[List[str]] = None,
    ) -> Z3ProofResult:
        """
        Execute the formal verification contract:
        1. Compile variables, assumptions A, and property P.
        2. Check satisfiability of A (if non-empty). UNSAT(A) -> INVALID (vacuous).
        3. Check satisfiability of A ∧ ¬P.
           - UNSAT -> PROVEN
           - SAT -> REFUTED (with counterexample)
           - UNKNOWN -> INCOMPLETE
        """
        solver_ver = cls.z3_version()
        timeout_ms = obligation.timeout_ms
        assump_desc = assumption_descriptions or [f"A[{i}]" for i in range(len(obligation.assumptions))]

        try:
            z3_vars: Dict[str, z3.ExprRef] = {}
            for name, sort in obligation.variables.items():
                if sort == "int":
                    z3_vars[name] = z3.Int(name)
                elif sort == "real":
                    z3_vars[name] = z3.Real(name)
                elif sort == "bool":
                    z3_vars[name] = z3.Bool(name)

            compiled_assumptions: List[z3.ExprRef] = []
            for a in obligation.assumptions:
                expr = cls._compile_expr(a, z3_vars, obligation.variables)
                if not z3.is_bool(expr):
                    raise ExpressionCompileError("Every assumption must evaluate to a boolean formula.")
                compiled_assumptions.append(expr)

            compiled_prop = cls._compile_expr(obligation.property_expr, z3_vars, obligation.variables)
            if not z3.is_bool(compiled_prop):
                raise ExpressionCompileError("Target property_expr must evaluate to a boolean formula.")

            # Step 2: Assumption consistency check (only when assumptions are present)
            if compiled_assumptions:
                assump_solver = z3.Solver()
                assump_solver.set("timeout", timeout_ms)
                for expr in compiled_assumptions:
                    assump_solver.add(expr)
                assump_check = assump_solver.check()
                if assump_check == z3.unsat:
                    return Z3ProofResult(
                        invariant_name=obligation.obligation_id,
                        is_satisfied=False,
                        proof_status="INVALID",
                        solver_outcome="UNSAT",
                        counter_example=None,
                        mathematical_rationale=(
                            "Vacuous proof rejected: assumptions A are mutually contradictory (UNSAT)."
                        ),
                        obligation_id=obligation.obligation_id,
                        obligation_digest=obligation.model_digest,
                        assumptions=assump_desc,
                        solver_version=solver_ver,
                        timeout_ms=timeout_ms,
                    )
                if assump_check == z3.unknown:
                    return Z3ProofResult(
                        invariant_name=obligation.obligation_id,
                        is_satisfied=False,
                        proof_status="INCOMPLETE",
                        solver_outcome="UNKNOWN",
                        counter_example=None,
                        mathematical_rationale=(
                            f"Solver returned UNKNOWN while checking assumption consistency (timeout={timeout_ms}ms)."
                        ),
                        obligation_id=obligation.obligation_id,
                        obligation_digest=obligation.model_digest,
                        assumptions=assump_desc,
                        solver_version=solver_ver,
                        timeout_ms=timeout_ms,
                    )

            # Step 3: Violation query A ∧ ¬P
            solver = z3.Solver()
            solver.set("timeout", timeout_ms)
            for expr in compiled_assumptions:
                solver.add(expr)
            solver.add(z3.Not(compiled_prop))

            smt2_text = solver.to_smt2()
            check = solver.check()
            if check == z3.unsat:
                return Z3ProofResult(
                    invariant_name=obligation.obligation_id,
                    is_satisfied=True,
                    proof_status="PROVEN",
                    solver_outcome="UNSAT",
                    counter_example=None,
                    mathematical_rationale=f"PROVEN: {obligation.description} (A ∧ ¬P is UNSAT).",
                    smt2_assertions=smt2_text,
                    obligation_id=obligation.obligation_id,
                    obligation_digest=obligation.model_digest,
                    assumptions=assump_desc,
                    solver_version=solver_ver,
                    timeout_ms=timeout_ms,
                )
            if check == z3.sat:
                model = solver.model()
                cex = {name: _z3_value_to_python(model.eval(var, model_completion=True)) for name, var in z3_vars.items()}
                return Z3ProofResult(
                    invariant_name=obligation.obligation_id,
                    is_satisfied=False,
                    proof_status="REFUTED",
                    solver_outcome="SAT",
                    counter_example=cex,
                    mathematical_rationale=f"REFUTED: Counterexample found for {obligation.description}.",
                    smt2_assertions=smt2_text,
                    obligation_id=obligation.obligation_id,
                    obligation_digest=obligation.model_digest,
                    assumptions=assump_desc,
                    solver_version=solver_ver,
                    timeout_ms=timeout_ms,
                )

            return Z3ProofResult(
                invariant_name=obligation.obligation_id,
                is_satisfied=False,
                proof_status="INCOMPLETE",
                solver_outcome="UNKNOWN",
                counter_example=None,
                mathematical_rationale=(
                    f"INCOMPLETE: Solver returned UNKNOWN for {obligation.obligation_id} (timeout={timeout_ms}ms)."
                ),
                obligation_id=obligation.obligation_id,
                obligation_digest=obligation.model_digest,
                assumptions=assump_desc,
                solver_version=solver_ver,
                timeout_ms=timeout_ms,
            )

        except (ExpressionCompileError, z3.Z3Exception, ValueError, TypeError) as exc:
            return Z3ProofResult(
                invariant_name=obligation.obligation_id,
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                counter_example=None,
                mathematical_rationale=f"INVALID obligation/expression: {exc}",
                obligation_id=obligation.obligation_id,
                obligation_digest=obligation.model_digest,
                assumptions=assump_desc,
                solver_version=solver_ver,
                timeout_ms=timeout_ms,
            )
