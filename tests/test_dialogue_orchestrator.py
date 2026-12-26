"""Live cross-repo integration test: UniForge DialogueOrchestrator <-> AiForge MCP."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from uniforge.dialogue_orchestrator import DialogueOrchestrator, VerificationCheck
from uniforge.mcp_bridge import DEFAULT_AIFORGE_ROOT


def _aiforge_mcp_available() -> bool:
    if (DEFAULT_AIFORGE_ROOT / "src" / "aiforge" / "mcp_server.py").is_file():
        return True
    return (
        importlib.util.find_spec("aiforge") is not None
        and importlib.util.find_spec("aiforge.mcp_server") is not None
    )


@pytest.mark.skipif(
    not _aiforge_mcp_available(),
    reason="External AiForge repo / aiforge.mcp_server not available",
)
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


def test_uniforge_dialogue_orchestrator_with_stdio_mcp_server(tmp_path: Path) -> None:
    server_script = tmp_path / "dialogue_mcp_server.py"
    server_script.write_text(
        """import json
import sys

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    req_id = msg.get("id")
    if req_id is None:
        continue
    method = msg.get("method")
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {}}
    elif method == "tools/call":
        args = msg.get("params", {}).get("arguments", {})
        turn = int(args.get("turn", 1))
        incoming_act = args.get("incoming_act", "PROPOSE")
        if incoming_act == "EVIDENCE_REPORT" and args.get("tests_passed"):
            act = "ACCEPT"
        elif turn == 1:
            act = "PROPOSE"
        else:
            act = "REVISE"
        packet = {
            "turn": turn,
            "sender": "aiforge",
            "speech_act": act,
            "formal_proven": True,
            "seen_hashes": list(args.get("seen_hashes", [])) + [f"hash-{turn}"],
            "afir_draft": {"turn": turn, "title": args.get("title")},
            "unigov_tasks": [{"task_id": f"T-{turn}"}],
        }
        result = {"content": [{"type": "text", "text": json.dumps(packet)}], "isError": False}
    else:
        result = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result}) + "\\n")
    sys.stdout.flush()
""",
        encoding="utf-8",
    )

    def verifier(_packet: dict, turn: int) -> VerificationCheck:
        if turn == 1:
            return VerificationCheck(passed=False, uqi_score=9.5, failure_kind="BUDGET_EXCEEDED", summary="RAM too high")
        return VerificationCheck(passed=True, uqi_score=9.58, failure_kind="NONE", summary="All checks passed")

    orch = DialogueOrchestrator(project_root=tmp_path, mcp_command=[sys.executable, str(server_script)])
    summary = orch.run_dialogue(
        title="Causal Hybrid Router",
        objective="Route queries offline with causal confounder guard",
        verifier=verifier,
        ram_budget_mb=64,
        max_turns=4,
        uniacf_governed=False,
    )

    assert summary.accepted is True
    assert summary.final_act == "ACCEPT"
    assert summary.turns_executed == 3
    assert Path(summary.transcript_path).exists()
