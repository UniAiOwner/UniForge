"""
UniVerify Level 2: Formal Z3 SMT Mathematical Code Verifier
==========================================================
Backed by `univerify.formal` (`ProofObligation`, `Z3SolverAdapter`,
`RankingTerminationProver`) enforcing:
- Assumption consistency checking (contradictory assumptions -> INVALID).
- Empty assumptions permitted for unconditional properties.
- Strict SAT / UNSAT / UNKNOWN / Timeout normalization.
- Zero vacuous proofs.
"""

from __future__ import annotations

import importlib.util
import math
from typing import Any, Dict, List, Optional

if importlib.util.find_spec("z3") is None:
    raise ImportError("z3-solver is a required runtime dependency for FormalZ3Prover")

from univerify.models import Z3ProofResult
from univerify.formal.models import (
    BinOp,
    BoolOp,
    CmpOp,
    IntConst,
    ProofObligation,
    RealConst,
    SolverConfiguration,
    VarRef,
)
from univerify.formal.solver import Z3SolverAdapter
from univerify.formal.termination import RankingTerminationProver


def _is_real_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _is_finite_number(val: Any) -> bool:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return False
    return math.isfinite(float(val))


class FormalZ3Prover:
    """
    Formal mathematical verification engine powered by Z3 SMT Solver.
    Every proof binds its obligation digest, assumptions, solver version, and timeout.
    """

    @staticmethod
    def prove_obligation(
        obligation: ProofObligation,
        *,
        assumption_descriptions: Optional[List[str]] = None,
    ) -> Z3ProofResult:
        """Verify an arbitrary typed ProofObligation through Z3SolverAdapter."""
        return Z3SolverAdapter.check_obligation(
            obligation, assumption_descriptions=assumption_descriptions
        )

    @staticmethod
    def prove_loop_termination(
        max_iterations: int,
        decrement_step: int = 1,
        break_condition_guaranteed: bool = True,
        timeout_ms: int = 2000,
    ) -> Z3ProofResult:
        """
        Verify termination of an explicit countdown transition model via ranking
        function R(c) = c. Does NOT prove arbitrary source code termination.
        """
        if not break_condition_guaranteed:
            return Z3ProofResult(
                invariant_name="CODE-LOOP-TERMINATION",
                is_satisfied=False,
                proof_status="REFUTED",
                solver_outcome="SAT",
                counter_example={"break_condition": False},
                mathematical_rationale="Loop termination condition is not guaranteed to trigger.",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )
        return RankingTerminationProver.prove_bounded_counter_model(
            max_iterations=max_iterations,
            decrement_step=decrement_step,
            timeout_ms=timeout_ms,
        )

    @staticmethod
    def prove_buffer_index_bounds(
        buffer_size: int,
        min_access_index: int,
        max_access_index: int,
        timeout_ms: int = 2000,
    ) -> Z3ProofResult:
        """
        Formally prove that all integer indices `idx` in
        [min_access_index, max_access_index] satisfy 0 <= idx < buffer_size.
        """
        if not (_is_real_int(buffer_size) and _is_real_int(min_access_index) and _is_real_int(max_access_index)):
            return Z3ProofResult(
                invariant_name="CODE-ARRAY-BOUNDS-SAFETY",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                counter_example={
                    "buffer_size": str(buffer_size),
                    "min_index": str(min_access_index),
                    "max_index": str(max_access_index),
                },
                mathematical_rationale="Buffer bounds inputs must be integers (not booleans or floats).",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        if min_access_index > max_access_index:
            return Z3ProofResult(
                invariant_name="CODE-ARRAY-BOUNDS-SAFETY",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                counter_example={
                    "buffer_size": buffer_size,
                    "min_index": min_access_index,
                    "max_index": max_access_index,
                },
                mathematical_rationale=(
                    f"Invalid index range: min_access_index ({min_access_index}) > max_access_index ({max_access_index})."
                ),
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        if buffer_size <= 0:
            return Z3ProofResult(
                invariant_name="CODE-ARRAY-BOUNDS-SAFETY",
                is_satisfied=False,
                proof_status="REFUTED",
                solver_outcome="SAT",
                counter_example={
                    "buffer_size": buffer_size,
                    "min_index": min_access_index,
                    "max_index": max_access_index,
                },
                mathematical_rationale=f"Index out of bounds: buffer_size ({buffer_size}) must be > 0.",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        ob = ProofObligation(
            obligation_id="CODE-ARRAY-BOUNDS-SAFETY",
            obligation_type="buffer_bounds",
            description=f"All indices in [{min_access_index}, {max_access_index}] satisfy 0 <= idx < {buffer_size}",
            variables={"idx": "int", "size": "int"},
            assumptions=[
                CmpOp(op="==", left=VarRef(name="size"), right=IntConst(value=buffer_size)),
                CmpOp(op=">=", left=VarRef(name="idx"), right=IntConst(value=min_access_index)),
                CmpOp(op="<=", left=VarRef(name="idx"), right=IntConst(value=max_access_index)),
            ],
            property_expr=BoolOp(
                op="and",
                args=[
                    CmpOp(op=">=", left=VarRef(name="idx"), right=IntConst(value=0)),
                    CmpOp(op="<", left=VarRef(name="idx"), right=VarRef(name="size")),
                ],
            ),
            timeout_ms=timeout_ms,
            solver_configuration=SolverConfiguration(
                solver_version=Z3SolverAdapter.z3_version(), timeout_ms=timeout_ms
            ),
        )
        return Z3SolverAdapter.check_obligation(
            ob,
            assumption_descriptions=[
                f"size == {buffer_size}",
                f"idx >= {min_access_index}",
                f"idx <= {max_access_index}",
            ],
        )

    @staticmethod
    def prove_state_machine_transition(
        valid_states: List[str],
        current_state: str,
        target_state: str,
        allowed_transitions: Dict[str, List[str]],
        timeout_ms: int = 2000,
    ) -> Z3ProofResult:
        """
        Encode FSM states and transition relation in Z3 and verify that
        (current_state -> target_state) belongs to the allowed transition relation.
        """
        if not valid_states:
            return Z3ProofResult(
                invariant_name="AGENT-FSM-TRANSITION-SAFETY",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                mathematical_rationale="valid_states must be non-empty.",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        state_to_id = {s: idx for idx, s in enumerate(valid_states)}
        if current_state not in state_to_id:
            return Z3ProofResult(
                invariant_name="AGENT-FSM-TRANSITION-SAFETY",
                is_satisfied=False,
                proof_status="REFUTED",
                solver_outcome="NOT_RUN",
                counter_example={"illegal_current_state": current_state},
                mathematical_rationale=f"Current state '{current_state}' is not a registered valid state.",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )
        if target_state not in state_to_id:
            return Z3ProofResult(
                invariant_name="AGENT-FSM-TRANSITION-SAFETY",
                is_satisfied=False,
                proof_status="REFUTED",
                solver_outcome="NOT_RUN",
                counter_example={"illegal_target_state": target_state},
                mathematical_rationale=f"Target state '{target_state}' is not a registered valid state.",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        edge_clauses = []
        for src, dsts in allowed_transitions.items():
            if src not in state_to_id:
                continue
            for dst in dsts:
                if dst not in state_to_id:
                    continue
                edge_clauses.append(
                    BoolOp(
                        op="and",
                        args=[
                            CmpOp(op="==", left=VarRef(name="curr"), right=IntConst(value=state_to_id[src])),
                            CmpOp(op="==", left=VarRef(name="nxt"), right=IntConst(value=state_to_id[dst])),
                        ],
                    )
                )

        if not edge_clauses:
            return Z3ProofResult(
                invariant_name="AGENT-FSM-TRANSITION-SAFETY",
                is_satisfied=False,
                proof_status="REFUTED",
                solver_outcome="SAT",
                counter_example={"from": current_state, "to": target_state, "allowed": []},
                mathematical_rationale=f"Illegal transition from '{current_state}' to '{target_state}' (no valid edges).",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        ob = ProofObligation(
            obligation_id="AGENT-FSM-TRANSITION-SAFETY",
            obligation_type="fsm_transition",
            description=f"FSM transition '{current_state}' -> '{target_state}' is in allowed_transitions",
            variables={"curr": "int", "nxt": "int"},
            assumptions=[
                CmpOp(op="==", left=VarRef(name="curr"), right=IntConst(value=state_to_id[current_state])),
                CmpOp(op="==", left=VarRef(name="nxt"), right=IntConst(value=state_to_id[target_state])),
            ],
            property_expr=BoolOp(op="or", args=edge_clauses),
            timeout_ms=timeout_ms,
            solver_configuration=SolverConfiguration(
                solver_version=Z3SolverAdapter.z3_version(), timeout_ms=timeout_ms
            ),
        )
        res = Z3SolverAdapter.check_obligation(
            ob,
            assumption_descriptions=[f"curr == {current_state}", f"nxt == {target_state}"],
        )
        if not res.is_satisfied and res.proof_status == "REFUTED":
            res.counter_example = {
                "from": current_state,
                "to": target_state,
                "allowed": allowed_transitions.get(current_state, []),
            }
            res.mathematical_rationale = (
                f"Illegal transition from '{current_state}' to '{target_state}'! "
                f"Allowed: {allowed_transitions.get(current_state, [])}"
            )
        return res

    @staticmethod
    def prove_paise_overflow_safety(
        base_amount: int,
        multiplier: int = 1,
        addition: int = 0,
        timeout_ms: int = 2000,
    ) -> Z3ProofResult:
        """
        Prove via Z3 that Law ACC-001 integer paise arithmetic (base * multiplier + addition)
        fits within signed 64-bit integer bounds [-2^63, 2^63 - 1].
        """
        if not (_is_real_int(base_amount) and _is_real_int(multiplier) and _is_real_int(addition)):
            return Z3ProofResult(
                invariant_name="LAW-ACC-001-INTEGER-PAISE-OVERFLOW-SAFETY",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                mathematical_rationale="Paise arithmetic requires exact integer inputs (no floats or booleans).",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        MAX_INT64 = 9223372036854775807
        MIN_INT64 = -9223372036854775808

        ob = ProofObligation(
            obligation_id="LAW-ACC-001-INTEGER-PAISE-OVERFLOW-SAFETY",
            obligation_type="arithmetic_overflow",
            description=f"({base_amount} * {multiplier} + {addition}) fits within signed 64-bit int bounds",
            variables={"base": "int", "mult": "int", "add": "int", "res": "int"},
            assumptions=[
                CmpOp(op="==", left=VarRef(name="base"), right=IntConst(value=base_amount)),
                CmpOp(op="==", left=VarRef(name="mult"), right=IntConst(value=multiplier)),
                CmpOp(op="==", left=VarRef(name="add"), right=IntConst(value=addition)),
                CmpOp(
                    op="==",
                    left=VarRef(name="res"),
                    right=BinOp(
                        op="+",
                        left=BinOp(op="*", left=VarRef(name="base"), right=VarRef(name="mult")),
                        right=VarRef(name="add"),
                    ),
                ),
            ],
            property_expr=BoolOp(
                op="and",
                args=[
                    CmpOp(op="<=", left=VarRef(name="res"), right=IntConst(value=MAX_INT64)),
                    CmpOp(op=">=", left=VarRef(name="res"), right=IntConst(value=MIN_INT64)),
                ],
            ),
            timeout_ms=timeout_ms,
            solver_configuration=SolverConfiguration(
                solver_version=Z3SolverAdapter.z3_version(), timeout_ms=timeout_ms
            ),
        )
        return Z3SolverAdapter.check_obligation(
            ob,
            assumption_descriptions=[
                f"base == {base_amount}",
                f"mult == {multiplier}",
                f"add == {addition}",
                "res == base * mult + add",
            ],
        )

    @staticmethod
    def prove_touch_target_bounds(
        width_dp: float,
        height_dp: float,
        timeout_ms: int = 2000,
    ) -> Z3ProofResult:
        """
        Prove via Z3 that UI touch target dimensions satisfy WCAG 2.2 / Material 3
        minimum 48x48 dp bounds. Rejects NaN/Inf/bool as INVALID.
        """
        if not (_is_finite_number(width_dp) and _is_finite_number(height_dp)):
            return Z3ProofResult(
                invariant_name="UI-TOUCH-TARGET-48DP-BOUNDS",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                counter_example={"width_dp": str(width_dp), "height_dp": str(height_dp)},
                mathematical_rationale="Touch target dimensions must be finite numeric values (NaN/Inf/bool rejected).",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        ob = ProofObligation(
            obligation_id="UI-TOUCH-TARGET-48DP-BOUNDS",
            obligation_type="touch_bounds",
            description=f"Touch target {float(width_dp):.1f}x{float(height_dp):.1f} dp satisfies >= 48.0x48.0 dp",
            variables={"w": "real", "h": "real"},
            assumptions=[
                CmpOp(op="==", left=VarRef(name="w"), right=RealConst(value=float(width_dp))),
                CmpOp(op="==", left=VarRef(name="h"), right=RealConst(value=float(height_dp))),
            ],
            property_expr=BoolOp(
                op="and",
                args=[
                    CmpOp(op=">=", left=VarRef(name="w"), right=RealConst(value=48.0)),
                    CmpOp(op=">=", left=VarRef(name="h"), right=RealConst(value=48.0)),
                ],
            ),
            timeout_ms=timeout_ms,
            solver_configuration=SolverConfiguration(
                solver_version=Z3SolverAdapter.z3_version(), timeout_ms=timeout_ms
            ),
        )
        return Z3SolverAdapter.check_obligation(
            ob,
            assumption_descriptions=[f"w == {float(width_dp)}", f"h == {float(height_dp)}"],
        )

    @staticmethod
    def prove_double_entry_balance(
        debits: List[int],
        credits: List[int],
        timeout_ms: int = 2000,
    ) -> Z3ProofResult:
        """
        Prove via Z3 that sum(debits) == sum(credits) in integer paise.
        """
        if not all(_is_real_int(x) for x in debits) or not all(_is_real_int(x) for x in credits):
            return Z3ProofResult(
                invariant_name="LEDGER-DOUBLE-ENTRY-EQUALITY",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                mathematical_rationale="Double-entry ledger amounts must be exact integers (paise).",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        sum_debits = sum(debits)
        sum_credits = sum(credits)

        ob = ProofObligation(
            obligation_id="LEDGER-DOUBLE-ENTRY-EQUALITY",
            obligation_type="ledger_balance",
            description=f"Total debits ({sum_debits} paise) == total credits ({sum_credits} paise)",
            variables={"debits_sum": "int", "credits_sum": "int"},
            assumptions=[
                CmpOp(op="==", left=VarRef(name="debits_sum"), right=IntConst(value=sum_debits)),
                CmpOp(op="==", left=VarRef(name="credits_sum"), right=IntConst(value=sum_credits)),
            ],
            property_expr=CmpOp(op="==", left=VarRef(name="debits_sum"), right=VarRef(name="credits_sum")),
            timeout_ms=timeout_ms,
            solver_configuration=SolverConfiguration(
                solver_version=Z3SolverAdapter.z3_version(), timeout_ms=timeout_ms
            ),
        )
        res = Z3SolverAdapter.check_obligation(
            ob,
            assumption_descriptions=[f"debits_sum == {sum_debits}", f"credits_sum == {sum_credits}"],
        )
        if not res.is_satisfied and res.proof_status == "REFUTED":
            diff = abs(sum_debits - sum_credits)
            res.counter_example = {
                "total_debits": sum_debits,
                "total_credits": sum_credits,
                "drift_paise": diff,
            }
            res.mathematical_rationale = (
                f"Double-entry imbalance detected! Debits={sum_debits}, Credits={sum_credits}, Diff={diff} paise."
            )
        return res

    @staticmethod
    def prove_ledger_net_balance(
        debits: List[int],
        credits: List[int],
        expected_net_balance: int,
        require_non_negative: bool = False,
        timeout_ms: int = 2000,
    ) -> Z3ProofResult:
        """
        Prove via Z3 that sum(debits) - sum(credits) == expected_net_balance
        and optionally that the net balance is non-negative.
        """
        if (
            not all(_is_real_int(x) for x in debits)
            or not all(_is_real_int(x) for x in credits)
            or not _is_real_int(expected_net_balance)
        ):
            return Z3ProofResult(
                invariant_name="LEDGER-NET-BALANCE-INVARIANT",
                is_satisfied=False,
                proof_status="INVALID",
                solver_outcome="NOT_RUN",
                mathematical_rationale="Ledger net balance inputs must be exact integers (paise).",
                solver_version=Z3SolverAdapter.z3_version(),
                timeout_ms=timeout_ms,
            )

        sum_debits = sum(debits)
        sum_credits = sum(credits)
        actual_net = sum_debits - sum_credits

        prop_args = [
            CmpOp(
                op="==",
                left=BinOp(op="-", left=VarRef(name="debits_sum"), right=VarRef(name="credits_sum")),
                right=VarRef(name="net_balance"),
            )
        ]
        if require_non_negative:
            prop_args.append(CmpOp(op=">=", left=VarRef(name="net_balance"), right=IntConst(value=0)))

        ob = ProofObligation(
            obligation_id="LEDGER-NET-BALANCE-INVARIANT",
            obligation_type="ledger_balance",
            description=(
                f"Debits ({sum_debits}) - Credits ({sum_credits}) == {expected_net_balance} paise"
                + (" and net >= 0" if require_non_negative else "")
            ),
            variables={"debits_sum": "int", "credits_sum": "int", "net_balance": "int"},
            assumptions=[
                CmpOp(op="==", left=VarRef(name="debits_sum"), right=IntConst(value=sum_debits)),
                CmpOp(op="==", left=VarRef(name="credits_sum"), right=IntConst(value=sum_credits)),
                CmpOp(op="==", left=VarRef(name="net_balance"), right=IntConst(value=expected_net_balance)),
            ],
            property_expr=BoolOp(op="and", args=prop_args),
            timeout_ms=timeout_ms,
            solver_configuration=SolverConfiguration(
                solver_version=Z3SolverAdapter.z3_version(), timeout_ms=timeout_ms
            ),
        )
        res = Z3SolverAdapter.check_obligation(
            ob,
            assumption_descriptions=[
                f"debits_sum == {sum_debits}",
                f"credits_sum == {sum_credits}",
                f"net_balance == {expected_net_balance}",
            ],
        )
        if not res.is_satisfied and res.proof_status == "REFUTED":
            res.counter_example = {
                "total_debits": sum_debits,
                "total_credits": sum_credits,
                "expected_net_balance": expected_net_balance,
                "actual_net": actual_net,
            }
            if actual_net != expected_net_balance:
                res.mathematical_rationale = (
                    f"Ledger net balance mismatch: {sum_debits} - {sum_credits} = {actual_net} != {expected_net_balance}."
                )
            elif require_non_negative and actual_net < 0:
                res.mathematical_rationale = (
                    f"Ledger non-negativity violated: net balance {actual_net} < 0 with require_non_negative=True."
                )
        return res
