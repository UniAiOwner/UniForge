"""Live cross-repo integration test: UniForge DialogueOrchestrator <-> AiForge MCP."""

from __future__ import annotations

import sys
from pathlib import Path

from uniforge.dialogue_orchestrator import DialogueOrchestrator, VerificationCheck


def test_live_uniforge_aiforge_scientific_dialogue_with_challenge_and_accept(tmp_path: Path) -> None:
    from uniforge.mcp_bridge import DEFAULT_AIFORGE_ROOT

    aiforge_root = DEFAULT_AIFORGE_ROOT
    aiforge_python = aiforge_root / ".venv" / "bin" / "python"
    if not aiforge_python.exists():
        aiforge_python = Path(sys.executable)

    cmd = [str(aiforge_python), "-m", "aiforge.mcp_server"]
    env = {
        "AIFORGE_DB_PATH": str(tmp_path / "dlg_aiforge.db"),
        "PYTHONPATH": str(aiforge_root / "src"),
    }

    def verifier(_packet: dict, turn: int) -> VerificationCheck:
        # Turn 1 intentionally challenges budget; Turn 2 passes empirical check
        if turn == 1:
            return VerificationCheck(passed=False, uqi_score=9.5, failure_kind="BUDGET_EXCEEDED", summary="RAM too high")
        return VerificationCheck(passed=True, uqi_score=9.58, failure_kind="NONE", summary="All checks passed")

    orch = DialogueOrchestrator(project_root=tmp_path, mcp_command=cmd, env_overrides=env)
    summary = orch.run_dialogue(
        title="Causal Hybrid Router",
        objective="Route queries offline with causal confounder guard",
        verifier=verifier,
        ram_budget_mb=64,
        max_turns=4,
    )

    assert summary.accepted is True
    assert summary.final_act == "ACCEPT"
    assert summary.turns_executed == 3  # PROPOSE -> REVISE -> ACCEPT
    assert Path(summary.transcript_path).exists()
    assert summary.uniacf_objective_id is not None
    assert summary.uniacf_db_path is not None
    assert Path(summary.uniacf_db_path).exists()

    from uniforge.uniacf_bridge import list_uniacf_objectives

    objectives = list_uniacf_objectives(tmp_path)
    assert len(objectives) == 1
    assert objectives[0]["objective_id"] == summary.uniacf_objective_id
    assert objectives[0]["status"] == "COMPLETED"
