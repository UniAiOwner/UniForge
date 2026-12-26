"""Tests for 5 Living Councils, MCTS Planner, and UniCortexFrontalLobe."""

from councils.deliberation.five_councils import SovereignCouncilsEngine
from councils.deliberation.frontal_lobe import UniCortexFrontalLobe
from councils.deliberation.mcts_planner import MCTSPlanner


def test_five_councils_ratifies_clean_spec_and_rejects_float_money() -> None:
    engine = SovereignCouncilsEngine()
    clean_code = "def compute_total(paise: int) -> int:\n    assert paise >= 0\n    return paise\n"
    votes = engine.deliberate_plenary("Clean Ledger", clean_code)
    assert len(votes) == 5
    assert all(v.is_ratified for v in votes.values())

    bad_code = "val price: Double = 10.5\n@Suppress(\"ALL\")\nval x = eval('1')\n"
    bad_votes = engine.deliberate_plenary("Bad Ledger", bad_code)
    assert not bad_votes["DATA_AND_HARDWARE"].is_ratified
    assert not bad_votes["SECURITY_AND_APPSEC"].is_ratified


def test_mcts_planner_produces_sound_trajectory() -> None:
    planner = MCTSPlanner(max_depth=2, num_simulations=4)
    plan = planner.plan_trajectory("Verify ledger integer paise bounds")
    assert plan.steps
    assert plan.overall_value > 0.0


def test_frontal_lobe_deliberate_returns_plenary_decision() -> None:
    fl = UniCortexFrontalLobe(".")
    clean_code = (
        "def verify_paise(amount: int) -> int:\n"
        "    if amount < 0:\n"
        "        raise ValueError('Negative paise')\n"
        "    assert amount >= 0\n"
        "    return amount\n"
    )
    decision = fl.deliberate("Ledger Validation", clean_code)
    assert decision.proposal_topic == "Ledger Validation"
    assert len(decision.council_votes) == 5
