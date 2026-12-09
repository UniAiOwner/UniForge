"""
Unit tests for UniVerify Gatekeeper Facade
"""

import pytest
from univerify.gatekeeper import Gatekeeper


def test_gatekeeper_rejects_code_with_suppress():
    gk = Gatekeeper()
    bad_code = """
    package com.uniai

    @Suppress("UNCHECKED_CAST")
    fun compute(): String = "test"
    """
    res = gk.verify_code(bad_code, filename="Test.kt")
    assert not res.is_passed
    assert res.overall_verdict == "REJECTED"
    assert any("LAW-000-ZERO-SUPPRESS" in b for b in res.blockers)


def test_gatekeeper_ratifies_sound_code():
    gk = Gatekeeper()
    clean_code = """
\"\"\"
Provides secure token parsing.
\"\"\"
def parse_token(token: str) -> str:
    assert token, "Token must be non-empty"
    return token.strip()
"""
    res = gk.verify_code(clean_code, filename="token_parser.py")
    assert res.is_passed
    assert res.overall_verdict == "RATIFIED"
    assert len(res.blockers) == 0


def test_gatekeeper_loop_safety_proven():
    gk = Gatekeeper()
    res = gk.verify_loop_safety(max_iterations=50)
    assert res.is_passed
    assert res.overall_verdict == "RATIFIED"
    assert res.level1_invariants is None
    assert res.level3_artifact_score is None
    assert "Level 1: Invariant Guard: NOT_RUN" in res.to_readable_summary()


def test_gatekeeper_bounds_safety_proven():
    gk = Gatekeeper()
    res = gk.verify_bounds_safety(buffer_size=512, min_index=0, max_index=511)
    assert res.is_passed
    assert res.overall_verdict == "RATIFIED"
    assert res.level1_invariants is None
    assert res.level3_artifact_score is None


def test_gatekeeper_bounds_safety_rejected_on_overflow():
    gk = Gatekeeper()
    res = gk.verify_bounds_safety(buffer_size=512, min_index=0, max_index=512)
    assert not res.is_passed
    assert res.overall_verdict == "REJECTED"
    assert len(res.blockers) > 0


def test_gatekeeper_unbounded_while_true_rejected():
    gk = Gatekeeper()
    code = '''def infinite_worker() -> int:
    """Run forever without a break condition."""
    while True:
        x = 1
    return x
'''
    res = gk.verify_code(code, filename="worker.py")
    assert not res.is_passed
    assert res.overall_verdict == "REJECTED"
    assert any("Z3" in b or "loop" in b.lower() for b in res.blockers)


def test_gatekeeper_bounded_while_true_ratified():
    gk = Gatekeeper()
    code = '''def bounded_worker(limit: int) -> int:
    """Run until break condition is hit."""
    count = 0
    while True:
        count += 1
        if count >= limit:
            break
    return count
'''
    res = gk.verify_code(code, filename="worker.py")
    assert res.is_passed
    assert res.overall_verdict == "RATIFIED"


def test_gatekeeper_python_law_000_and_acc_001_rejected():
    gk = Gatekeeper()
    suppress_code = '''def suppressed(x: int) -> int:
    """Return input value."""
    return x  # type: ignore
'''
    res_sup = gk.verify_code(suppress_code, filename="suppressed.py")
    assert not res_sup.is_passed
    assert any("LAW-000-ZERO-SUPPRESS" in b for b in res_sup.blockers)

    float_code = '''def calc_total(price: float) -> float:
    """Calculate total currency price."""
    return price
'''
    res_acc = gk.verify_code(float_code, filename="billing.py")
    assert not res_acc.is_passed
    assert any("LAW-ACC-001-INTEGER-PAISE" in b for b in res_acc.blockers)

