"""
Unit Test Suite for UniCortex Frontal Lobe & Deliberation Engine.
Verifies MCTS tree planning, individual council invariants, and plenary consensus.
"""

import sys
import textwrap
from pathlib import Path

# Add parent directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deliberation.models import CouncilRole
from deliberation.mcts_planner import MCTSPlanner
from deliberation.sovereign_councils import SovereignCouncilsEngine
from deliberation.frontal_lobe import UniCortexFrontalLobe


def test_mcts_planner_expansion_and_trajectory():
    """Verify MCTS planner searches tree and synthesizes a valid trajectory."""
    planner = MCTSPlanner(max_depth=3, num_simulations=6)
    plan = planner.plan_trajectory(goal="Refactor authentication to Argon2id with RTR")
    assert len(plan.steps) > 0
    assert plan.overall_value > 0.0
    assert plan.plan_id.startswith("plan-")


def test_council_data_and_hardware_law_acc_001():
    """Verify Data & Hardware Council rejects Float/Double money in invoices."""
    engine = SovereignCouncilsEngine()
    bad_code = """
    class InvoiceCalculator {
        val totalAmount: Double = 100.50
    }
    """
    vote = engine.evaluate_data_and_hardware("Invoice Accounting", bad_code)
    assert vote.is_ratified is False
    assert any("Integer Paise" in c for c in vote.critiques)


def test_council_security_law_000_suppress():
    """Verify Security & AppSec Council rejects @Suppress under Law-000."""
    engine = SovereignCouncilsEngine()
    bad_code = """
    @Suppress("UNCHECKED_CAST")
    fun castObject(obj: Any): String = obj as String
    """
    vote = engine.evaluate_security_and_appsec("Type Casting", bad_code)
    assert vote.is_ratified is False
    assert any("@Suppress" in c for c in vote.critiques)


def test_council_surfaces_sub_48dp_touch():
    """Verify Surfaces & Interaction Council flags touch targets smaller than 48dp."""
    engine = SovereignCouncilsEngine()
    bad_code = """
    IconButton(
        modifier = Modifier.size(32.dp),
        onClick = {}
    )
    """
    vote = engine.evaluate_surfaces_and_interaction("Cart Button", bad_code)
    assert any("48dp" in c for c in vote.critiques)


def test_council_devils_advocate_parsimony():
    """Verify Devil's Advocate flags excessive manager/factory boilerplate."""
    engine = SovereignCouncilsEngine()
    overengineered = """
    class AbstractUserManagerFactoryManager {
        fun createManagerFactory(): UserManagerFactory = UserManagerFactory()
    }
    """
    vote = engine.evaluate_devils_advocate_and_risk("User Auth", overengineered)
    assert any("Parsimony" in d for d in vote.actionable_directives)


def test_frontal_lobe_plenary_clean_proposal_ratified():
    """Verify clean compliant proposal passes plenary deliberation and receives RATIFIED verdict."""
    lobe = UniCortexFrontalLobe()
    clean_proposal = textwrap.dedent("""
    from pydantic import BaseModel, Field

    class TransactionRecord(BaseModel):
        transaction_id: str = Field(description="Unique UUID")
        account_id: str = Field(description="Account identifier")
        amount_paise: int = Field(ge=0, description="Integer paise amount")
        is_credit: bool = Field(description="Credit or debit indicator")

    def process_transaction(current_balance_paise: int, tx: TransactionRecord) -> int:
        assert current_balance_paise >= 0, "Account balance must be non-negative"
        if tx.is_credit:
            return current_balance_paise + tx.amount_paise
        else:
            if tx.amount_paise > current_balance_paise:
                raise ValueError("Insufficient funds for debit")
            return current_balance_paise - tx.amount_paise
    """)
    decision = lobe.deliberate(topic="Clean Ledger Transaction Engine", spec_or_code=clean_proposal)
    assert decision.is_ratified is True
    assert decision.overall_consensus_score >= 0.75
    assert decision.artifact_soundness_score >= 0.75
    assert len(decision.council_votes) == 5


def test_frontal_lobe_rejects_unbounded_loop_and_python_suppress():
    """Verify Gatekeeper blocks unbounded while True loops and # type: ignore in plenary deliberation."""
    lobe = UniCortexFrontalLobe()
    bad_loop = textwrap.dedent("""
    def hang_forever(x: int) -> int:
        \"\"\"Infinite worker.\"\"\"
        while True:
            x += 1
        return x
    """)
    dec = lobe.deliberate(topic="Unbounded Loop Proposal", spec_or_code=bad_loop)
    assert dec.is_ratified is False
    assert dec.z3_formally_verified is False

    suppressed = textwrap.dedent("""
    def bypass(x: int) -> int:
        \"\"\"Bypass type checker.\"\"\"
        try:
            return x  # type: ignore
        except Exception:
            return 0
    """)
    dec_sup = lobe.deliberate(topic="Type Ignore Bypass", spec_or_code=suppressed)
    assert dec_sup.is_ratified is False
    assert dec_sup.z3_formally_verified is False


def test_mcts_goal_aware_and_cli_file_json(tmp_path):
    """Verify MCTSPlanner generates goal-aware actions and CLI supports --file --json."""
    import json
    import os
    from typer.testing import CliRunner
    from deliberation.cli import app
    from deliberation.mcts_planner import MCTSPlanner

    planner = MCTSPlanner(max_depth=2, num_simulations=4)
    plan = planner.plan_trajectory("Enforce JWT auth token TTL", context_code="assert 1 + 1 == 2")
    assert len(plan.steps) >= 1
    if os.environ.get("UNIEXEC_LIVE_CGROUP_PARENT"):
        assert plan.is_sound is True
        assert any(s.sandbox_verified for s in plan.steps)
    assert any("Token TTL" in s.action.description or "Domain Contracts" in s.action.description for s in plan.steps)

    spec_file = tmp_path / "proposal.py"
    spec_file.write_text(textwrap.dedent("""
    def add_paise(a: int, b: int) -> int:
        \"\"\"Add integer paise values safely.\"\"\"
        assert a >= 0 and b >= 0
        try:
            return a + b
        except Exception:
            raise
    """), encoding="utf-8")

    res = CliRunner().invoke(app, ["convene", "Safe Paise Math", "--file", str(spec_file), "--json"])
    assert res.exit_code == 0
    data = json.loads(res.stdout)
    assert data["is_ratified"] is True


