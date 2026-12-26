"""Wave 1 Invariant Tests: `univerify.evidence.canonicalization`, `formal.solver`, `formal.termination`."""

from __future__ import annotations

import pytest

from univerify.evidence.canonicalization import canonical_json_bytes, canonical_sha256
from univerify.formal.models import (
    BinOp,
    BoolConst,
    CmpOp,
    IntConst,
    ProofObligation,
    RealConst,
    SolverConfiguration,
    VarRef,
)
from univerify.formal.solver import Z3SolverAdapter
from univerify.formal.termination import RankingTerminationProver


def test_canonical_json_bytes_and_sha256_are_key_order_invariant() -> None:
    a = {"b": 2, "a": [1, {"z": True, "y": False}]}
    b = {"a": [1, {"y": False, "z": True}], "b": 2}
    assert canonical_json_bytes(a) == canonical_json_bytes(b)
    assert canonical_sha256(a) == canonical_sha256(b)
    with pytest.raises(ValueError):
        canonical_json_bytes({"bad": float("nan")})


def test_z3_solver_adapter_rejects_vacuous_and_proves_valid_obligation() -> None:
    vacuous = ProofObligation(
        obligation_id="VAC-1",
        obligation_type="arithmetic",
        description="Contradictory assumptions must not prove trivially",
        variables={"x": "int"},
        assumptions=[
            CmpOp(op=">", left=VarRef(name="x"), right=IntConst(value=5)),
            CmpOp(op="<", left=VarRef(name="x"), right=IntConst(value=2)),
        ],
        property_expr=CmpOp(op="==", left=VarRef(name="x"), right=IntConst(value=99)),
        solver_configuration=SolverConfiguration(solver_version=Z3SolverAdapter.z3_version(), timeout_ms=1000),
    )
    res_vac = Z3SolverAdapter.check_obligation(vacuous)
    assert res_vac.is_satisfied is False
    assert res_vac.proof_status == "INVALID"

    nan_ob = ProofObligation(
        obligation_id="NAN-1",
        obligation_type="arithmetic",
        description="Non-finite float constant rejected",
        variables={"x": "real"},
        assumptions=[],
        property_expr=CmpOp(op=">=", left=VarRef(name="x"), right=RealConst(value=float("inf"))),
        solver_configuration=SolverConfiguration(solver_version=Z3SolverAdapter.z3_version(), timeout_ms=1000),
    )
    res_nan = Z3SolverAdapter.check_obligation(nan_ob)
    assert res_nan.is_satisfied is False

    valid = ProofObligation(
        obligation_id="VALID-1",
        obligation_type="arithmetic",
        description="Non-negative balance stays non-negative after positive credit",
        variables={"bal": "int", "credit": "int"},
        assumptions=[
            CmpOp(op=">=", left=VarRef(name="bal"), right=IntConst(value=0)),
            CmpOp(op=">", left=VarRef(name="credit"), right=IntConst(value=0)),
        ],
        property_expr=CmpOp(
            op=">",
            left=BinOp(op="+", left=VarRef(name="bal"), right=VarRef(name="credit")),
            right=IntConst(value=0),
        ),
        solver_configuration=SolverConfiguration(solver_version=Z3SolverAdapter.z3_version(), timeout_ms=1000),
    )
    res_ok = Z3SolverAdapter.check_obligation(valid)
    assert res_ok.is_satisfied is True
    assert res_ok.proof_status == "PROVEN"


def test_ranking_termination_prover_proves_strict_decreasing_loop() -> None:
    res = RankingTerminationProver.prove_ranking_function(
        obligation_id="TERM-DEC-1",
        initial_rank=VarRef(name="n0"),
        rank_curr=VarRef(name="n"),
        rank_next=VarRef(name="n_next"),
        variables={"n0": "int", "n": "int", "n_next": "int"},
        assumptions=[CmpOp(op=">=", left=VarRef(name="n0"), right=IntConst(value=0))],
        guard_expr=CmpOp(op=">", left=VarRef(name="n"), right=IntConst(value=0)),
        transition_expr=CmpOp(
            op="==",
            left=VarRef(name="n_next"),
            right=BinOp(op="-", left=VarRef(name="n"), right=IntConst(value=1)),
        ),
    )
    assert res.is_satisfied is True
    assert res.proof_status == "PROVEN"

    bad_bool = BoolConst(value=True)
    assert bad_bool.value is True
