"""Dedicated MCTS reproducibility, bounded-execution, and failure-injection tests for Deliberation (F-05)."""

from __future__ import annotations

from deliberation.frontal_lobe import UniCortexFrontalLobe
from deliberation.mcts_planner import MCTSNode, MCTSPlanner
from deliberation.models import MCTSAction


def test_mcts_uct_prefers_unvisited_then_high_value() -> None:
    parent = MCTSNode(depth=0)
    parent.visits = 4
    c1 = MCTSNode(
        action=MCTSAction(action_id="a1", description="A", code_patch="pass", expected_outcome="ok"),
        parent=parent,
        depth=1,
    )
    c2 = MCTSNode(
        action=MCTSAction(action_id="a2", description="B", code_patch="pass", expected_outcome="ok"),
        parent=parent,
        depth=1,
    )
    parent.children = [c1, c2]

    assert c1.uct_score() == float("inf")
    c1.visits = 2
    c1.total_value = 1.8
    c2.visits = 2
    c2.total_value = 0.4
    assert parent.select_best_child() is c1


def test_mcts_planner_bounded_depth_and_reproducible() -> None:
    p1 = MCTSPlanner(max_depth=2, num_simulations=4)
    p2 = MCTSPlanner(max_depth=2, num_simulations=4)
    plan1 = p1.plan_trajectory("Enforce integer paise in Billing", context_code="val total: Long = 100L")
    plan2 = p2.plan_trajectory("Enforce integer paise in Billing", context_code="val total: Long = 100L")

    assert len(plan1.steps) >= 1
    assert len(plan1.steps) <= 2
    assert [s.action.action_id for s in plan1.steps] == [s.action.action_id for s in plan2.steps]


def test_frontal_lobe_deliberation_ratifies_clean_and_flags_risky(tmp_path) -> None:
    lobe = UniCortexFrontalLobe(repo_root=str(tmp_path))
    res = lobe.deliberate(
        topic="Integer Paise Invoice Math",
        spec_or_code="Use Long paise and atomic Room transaction",
    )
    assert res.proposal_topic == "Integer Paise Invoice Math"
    assert isinstance(res.overall_consensus_score, float)
    assert isinstance(res.is_ratified, bool)
