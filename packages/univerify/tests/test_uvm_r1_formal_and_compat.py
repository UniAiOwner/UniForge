"""
UVM-R1 Unit, Regression & Adversarial Tests for Formal Proof Engine & UVM-19 Compatibility.
"""

from pathlib import Path
import sys
from typing import Any

import pytest

from univerify.formal import (
    BinOp,
    BoolConst,
    CmpOp,
    IntConst,
    ProofObligation,
    RankingTerminationProver,
    VarRef,
    Z3SolverAdapter,
)
from univerify.gatekeeper import Gatekeeper
from univerify.models import InvariantViolation
from univerify.z3_prover import FormalZ3Prover


# ---------------------------------------------------------------------------
# 1. Formal Proof Contract & Solver Adapter Tests
# ---------------------------------------------------------------------------

def test_empty_assumptions_unconditional_property_proven():
    """UAC-03: Empty assumptions allowed for genuinely unconditional properties (x - x == 0)."""
    ob = ProofObligation(
        obligation_id="UNCONDITIONAL-IDENTITY",
        obligation_type="custom",
        description="x - x == 0 holds unconditionally",
        variables={"x": "int"},
        assumptions=[],
        property_expr=CmpOp(
            op="==",
            left=BinOp(op="-", left=VarRef(name="x"), right=VarRef(name="x")),
            right=IntConst(value=0),
        ),
    )
    res = Z3SolverAdapter.check_obligation(ob)
    assert res.is_satisfied
    assert res.proof_status == "PROVEN"
    assert res.solver_outcome == "UNSAT"
    assert res.obligation_digest == ob.model_digest
    assert res.solver_version is not None


def test_contradictory_assumptions_rejected_as_invalid_vacuous():
    """UAC-02: Contradictory assumptions (x > 10 AND x < 0) must return INVALID, never PROVEN."""
    ob = ProofObligation(
        obligation_id="VACUOUS-TEST",
        obligation_type="custom",
        description="False claim under contradictory assumptions",
        variables={"x": "int"},
        assumptions=[
            CmpOp(op=">", left=VarRef(name="x"), right=IntConst(value=10)),
            CmpOp(op="<", left=VarRef(name="x"), right=IntConst(value=0)),
        ],
        property_expr=CmpOp(op="==", left=VarRef(name="x"), right=IntConst(value=999)),
    )
    res = Z3SolverAdapter.check_obligation(ob)
    assert not res.is_satisfied
    assert res.proof_status == "INVALID"
    assert "Vacuous" in res.mathematical_rationale


def test_sat_counterexample_extracted_and_preserved():
    """UAC-04: SAT violation query returns REFUTED with usable counterexample."""
    ob = ProofObligation(
        obligation_id="POSITIVE-CHECK",
        obligation_type="custom",
        description="x > 0 when x >= -5",
        variables={"x": "int"},
        assumptions=[CmpOp(op=">=", left=VarRef(name="x"), right=IntConst(value=-5))],
        property_expr=CmpOp(op=">", left=VarRef(name="x"), right=IntConst(value=0)),
    )
    res = Z3SolverAdapter.check_obligation(ob)
    assert not res.is_satisfied
    assert res.proof_status == "REFUTED"
    assert res.solver_outcome == "SAT"
    assert res.counter_example is not None
    assert res.counter_example["x"] <= 0


def test_malformed_expression_returns_invalid():
    """UAC-06: Undeclared variable or type mismatch returns INVALID."""
    ob = ProofObligation(
        obligation_id="BAD-EXPR",
        obligation_type="custom",
        description="Undeclared variable y",
        variables={"x": "int"},
        assumptions=[],
        property_expr=CmpOp(op="==", left=VarRef(name="y"), right=IntConst(value=1)),
    )
    res = Z3SolverAdapter.check_obligation(ob)
    assert not res.is_satisfied
    assert res.proof_status == "INVALID"
    assert res.solver_outcome == "NOT_RUN"


def test_solver_timeout_returns_incomplete(monkeypatch):
    """UAC-05: Solver UNKNOWN / timeout must return INCOMPLETE, never PROVEN."""
    import z3

    monkeypatch.setattr(z3.Solver, "check", lambda self: z3.unknown)
    ob = ProofObligation(
        obligation_id="TIMEOUT-TEST",
        obligation_type="custom",
        description="Simulated solver timeout",
        variables={"x": "int"},
        assumptions=[],
        property_expr=BoolConst(value=True),
        timeout_ms=10,
    )
    res = Z3SolverAdapter.check_obligation(ob)
    assert not res.is_satisfied
    assert res.proof_status == "INCOMPLETE"
    assert res.solver_outcome == "UNKNOWN"


def test_obligation_digest_is_deterministic():
    kwargs = dict(
        obligation_id="DET-1",
        obligation_type="custom",
        description="Determinism",
        variables={"a": "int"},
        assumptions=[CmpOp(op=">=", left=VarRef(name="a"), right=IntConst(value=0))],
        property_expr=CmpOp(op=">=", left=VarRef(name="a"), right=IntConst(value=0)),
    )
    ob1 = ProofObligation(**kwargs)
    ob2 = ProofObligation(**kwargs)
    assert ob1.model_digest == ob2.model_digest
    assert len(ob1.model_digest) == 64


# ---------------------------------------------------------------------------
# 2. Ranking Termination & Adversarial Loop Regression (UVM-01, UVM-02)
# ---------------------------------------------------------------------------

def test_non_decreasing_ranking_function_refuted():
    """ADV-07: Ranking function where R(next) >= R(curr) must be REFUTED."""
    res = RankingTerminationProver.prove_ranking_function(
        obligation_id="NON-DECREASING",
        description="Invalid ranking where c_next == c",
        variables={"c": "int", "c_next": "int"},
        assumptions=[CmpOp(op=">=", left=VarRef(name="c"), right=IntConst(value=0))],
        initial_rank=VarRef(name="c"),
        rank_curr=VarRef(name="c"),
        rank_next=VarRef(name="c_next"),
        guard_expr=CmpOp(op=">", left=VarRef(name="c"), right=IntConst(value=0)),
        transition_expr=CmpOp(op="==", left=VarRef(name="c_next"), right=VarRef(name="c")),
    )
    assert not res.is_satisfied
    assert res.proof_status == "REFUTED"


def test_uvm01_invalid_zero_or_negative_loop_parameters_not_proven():
    """UVM-01: Zero/negative max_iterations or step must NOT be PROVEN."""
    res = FormalZ3Prover.prove_loop_termination(max_iterations=0, decrement_step=1)
    assert not res.is_satisfied
    assert res.proof_status == "REFUTED"

    res_neg = FormalZ3Prover.prove_loop_termination(max_iterations=10, decrement_step=-1)
    assert not res_neg.is_satisfied
    assert res_neg.proof_status == "REFUTED"


def test_uvm02_nested_return_in_while_true_rejected():
    """UVM-02 / ADV-02: `while True:` with `return` inside nested `def inner()` must NOT pass."""
    gk = Gatekeeper()
    code = '''def infinite_loop(x: int) -> int:
    """Docstring."""
    while True:
        def inner() -> int:
            return 1
    return 0
'''
    res = gk.verify_code(code, filename="loop.py")
    assert not res.is_passed
    assert res.overall_verdict == "REJECTED"
    assert any(p.proof_status == "REFUTED" for p in res.level2_z3_proofs)


def test_uvm02_unreachable_if_false_break_rejected():
    """ADV-03: `while True: if False: break` must NOT pass."""
    gk = Gatekeeper()
    code = '''def dead_break() -> int:
    """Unreachable break."""
    while True:
        if False:
            break
    return 0
'''
    res = gk.verify_code(code, filename="dead_break.py")
    assert not res.is_passed
    assert any(p.proof_status == "REFUTED" for p in res.level2_z3_proofs)


def test_unsupported_while_cond_returns_incomplete_not_proven():
    """UAC-08: Arbitrary `while cond:` without supported ranking extraction returns INCOMPLETE."""
    gk = Gatekeeper()
    code = '''def collatz_like(n: int) -> int:
    """Arbitrary loop."""
    while n > 1:
        n = n // 2 if n % 2 == 0 else 3 * n + 1
    return n
'''
    res = gk.verify_code(code, filename="collatz.py")
    assert not res.is_passed
    assert any(p.proof_status == "INCOMPLETE" for p in res.level2_z3_proofs)


# ---------------------------------------------------------------------------
# 3. Bounds, Numeric Edge Cases, and FSM Proofs (UVM-14, UVM-15)
# ---------------------------------------------------------------------------

def test_buffer_bounds_invalid_min_gt_max():
    """UAC-09 / ADV-08: min_access_index > max_access_index must return INVALID."""
    res = FormalZ3Prover.prove_buffer_index_bounds(buffer_size=100, min_access_index=50, max_access_index=10)
    assert not res.is_satisfied
    assert res.proof_status == "INVALID"


def test_touch_target_rejects_nan_and_inf():
    """UAC-11 / ADV-06: NaN and Inf dimensions must return INVALID without raising Z3Exception."""
    res_nan = FormalZ3Prover.prove_touch_target_bounds(float("nan"), 48.0)
    assert not res_nan.is_satisfied
    assert res_nan.proof_status == "INVALID"

    res_inf = FormalZ3Prover.prove_touch_target_bounds(float("inf"), 48.0)
    assert not res_inf.is_satisfied
    assert res_inf.proof_status == "INVALID"


def test_paise_overflow_refuted_and_bool_rejected():
    res_ovf = FormalZ3Prover.prove_paise_overflow_safety(base_amount=2**62, multiplier=4, addition=0)
    assert not res_ovf.is_satisfied
    assert res_ovf.proof_status == "REFUTED"

    bad_bool: Any = True
    res_bool = FormalZ3Prover.prove_paise_overflow_safety(base_amount=bad_bool, multiplier=1)
    assert not res_bool.is_satisfied
    assert res_bool.proof_status == "INVALID"


def test_ledger_net_balance_non_negative_rationale():
    """UVM-15: Accurate rationale when sum_debits - sum_credits == expected < 0 with require_non_negative=True."""
    res = FormalZ3Prover.prove_ledger_net_balance(
        debits=[5000], credits=[8000], expected_net_balance=-3000, require_non_negative=True
    )
    assert not res.is_satisfied
    assert res.proof_status == "REFUTED"
    assert "non-negativity" in res.mathematical_rationale
    assert "!=" not in res.mathematical_rationale


def test_fsm_transition_uses_z3_solver_outcome():
    """UVM-14 / UAC-10: FSM verification uses Z3 and records solver_outcome."""
    res = FormalZ3Prover.prove_state_machine_transition(
        ["A", "B"], "A", "B", {"A": ["B"], "B": ["A"]}
    )
    assert res.is_satisfied
    assert res.proof_status == "PROVEN"
    assert res.solver_outcome == "UNSAT"
    assert res.obligation_digest is not None


# ---------------------------------------------------------------------------
# 4. UVM-19 Cross-Package Compatibility Regression
# ---------------------------------------------------------------------------

def test_uvm19_invariant_violation_rule_id_and_rule_name_normalization():
    v1 = InvariantViolation(rule_name="LAW-000", severity="CRITICAL")
    assert v1.rule_id == "LAW-000"
    assert v1.rule_name == "LAW-000"

    v2 = InvariantViolation(rule_id="LAW-ACC-001", severity="CRITICAL")
    assert v2.rule_id == "LAW-ACC-001"
    assert v2.rule_name == "LAW-ACC-001"


def test_uvm19_live_univerify_port_handles_violation_without_attribute_error():
    pytest.importorskip("uniskill")
    repo_root = Path(__file__).resolve().parents[3]
    root_src = str(repo_root / "src")
    if root_src not in sys.path:
        sys.path.insert(0, root_src)

    from uniforge.skill_runtime import LiveUniVerifyPort
    from uniskill.ecosystem import ExecutionResponseContract, VerificationStatus

    port = LiveUniVerifyPort()
    exec_resp = ExecutionResponseContract(
        executed=True,
        exit_code=0,
        stdout="x = eval('1+1')\n",
        stderr="",
    )
    res = port.verify_outcome(
        correlation_id="corr-uvm19",
        skill_id="test-skill",
        skill_version="1.0.0",
        execution_response=exec_resp,
    )
    assert res.status == VerificationStatus.VERIFIED_FAIL
    assert "UNSAFE-DYNAMIC-EXEC" in res.summary
    assert res.independent is True
