"""Tests for 3-lens harsh plan gate, AST fake-production detector, and CLI --harsh-gate."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from councils.cli import app
from councils.contracts.models import HarshLensRole
from councils.deliberation.five_councils import (
    SovereignCouncilsEngine,
    detect_fake_production_patterns,
    evaluate_three_lens_harsh_audit,
)
from councils.deliberation.frontal_lobe import gate_plan_execution


def test_detect_fake_production_patterns_flags_imports_calls_and_defs() -> None:
    bad_code = (
        "from unittest.mock import MagicMock\n"
        "from mypkg import use_mock\n"
        "def fake_charge(paise: int) -> int:\n"
        "    m = MagicMock()\n"
        "    use_mock(m)\n"
        "    return paise\n"
    )
    findings = detect_fake_production_patterns(bad_code, file_path="src/billing/service.py")
    rule_ids = {f.rule_id for f in findings}
    assert "PY-FAKE-PROD-001" in rule_ids
    assert "PY-FAKE-PROD-002" in rule_ids
    assert "PY-FAKE-PROD-003" in rule_ids


def test_detect_fake_production_patterns_excludes_tests_type_checking_strings_and_protocols() -> None:
    code_with_allowed_constructs = (
        "from typing import TYPE_CHECKING, Callable, Protocol\n"
        "if TYPE_CHECKING:\n"
        "    from unittest.mock import MagicMock\n"
        "class GatewayPort(Protocol):\n"
        "    def charge(self, paise: int) -> bool: ...\n"
        "def process_order(paise: int, gateway: Callable[[int], bool]) -> bool:\n"
        "    doc = 'MagicMock() def fake_order(): pass'\n"
        "    return bool(doc) and gateway(paise)\n"
    )
    assert detect_fake_production_patterns(code_with_allowed_constructs, file_path="src/orders.py") == []

    bad_in_test = (
        "from unittest.mock import MagicMock\n"
        "def fake_helper():\n"
        "    return MagicMock()\n"
    )
    assert detect_fake_production_patterns(bad_in_test, file_path="tests/test_orders.py") == []
    assert detect_fake_production_patterns(bad_in_test, file_path="pkg/orders_test.py") == []


def test_evaluate_security_and_appsec_rejects_fake_prod() -> None:
    engine = SovereignCouncilsEngine()
    vote = engine.evaluate_security_and_appsec(
        "Billing Service",
        "from unittest.mock import MagicMock\ndef mock_gateway():\n    return MagicMock()\n",
        file_path="src/billing.py",
    )
    assert not vote.is_ratified
    assert any("PY-FAKE-PROD-" in c for c in vote.critiques)


def test_three_lens_harsh_audit_and_gate_fix_loop() -> None:
    flawed_plan = "Store amount: Float = 12.5 and skip verification."
    lenses = evaluate_three_lens_harsh_audit("Payment Plan", flawed_plan, domain_context="payment")
    assert len(lenses) == 3
    assert {l.lens for l in lenses} == {
        HarshLensRole.SECURITY_AND_DATA,
        HarshLensRole.UX_AND_PSYCHOLOGY,
        HarshLensRole.DOMAIN_OPERATOR,
    }

    fail_res = gate_plan_execution("Payment Plan", flawed_plan, domain_context="payment")
    assert not fail_res.passed
    assert fail_res.final_score_10 < 9.5
    assert fail_res.rounds_used == 1
    assert fail_res.blockers

    def _fix(plan: str, fixes: list[str]) -> str:
        assert fixes
        return (
            "Store amount in integer paise (Long) with fail-closed validation, "
            "transaction rollback, and pytest verification."
        )

    pass_res = gate_plan_execution(
        "Payment Plan",
        flawed_plan,
        domain_context="payment",
        fix_callback=_fix,
        max_rounds=3,
    )
    assert pass_res.passed
    assert pass_res.final_score_10 >= 9.5
    assert pass_res.rounds_used == 2


def test_cli_deliberate_harsh_gate(tmp_path: Path) -> None:
    runner = CliRunner()
    bad_file = tmp_path / "bad_plan.md"
    bad_file.write_text("val total: Double = 99.9\n@Suppress('ALL')\n", encoding="utf-8")
    res_fail = runner.invoke(app, ["deliberate", "Bad Plan", "--file", str(bad_file), "--harsh-gate"])
    assert res_fail.exit_code == 1
    assert "BLOCKER:" in res_fail.output

    good_file = tmp_path / "good_plan.md"
    good_file.write_text(
        "Implement integer paise ledger with fail-closed validation, rollback, and pytest verification.",
        encoding="utf-8",
    )
    res_pass = runner.invoke(app, ["deliberate", "Good Plan", "--file", str(good_file), "--harsh-gate"])
    assert res_pass.exit_code == 0
    assert "Passed: True" in res_pass.output
