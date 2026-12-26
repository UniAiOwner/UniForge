"""UniForge <-> AiForge Two-Key Scientific Dialogue Orchestrator."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from uniforge.mcp_bridge import UniForgeMcpBridge
from uniforge.uniacf_bridge import UniACFWorkflowSession


@dataclass(frozen=True)
class VerificationCheck:
    passed: bool
    uqi_score: float
    failure_kind: str = "NONE"  # NONE | BUDGET_EXCEEDED | LOCKED_INVARIANT_VIOLATION | TEST_FAILURE | LOW_UQI
    summary: str = ""


@dataclass(frozen=True)
class DialogueRunSummary:
    conversation_id: str
    final_act: str
    accepted: bool
    turns_executed: int
    transcript_path: str
    transcript: list[dict[str, Any]] = field(default_factory=list)
    uniacf_objective_id: str | None = None
    uniacf_db_path: str | None = None


class DialogueOrchestrator:
    """Runs bounded multi-turn scientific dialogue between UniForge and AiForge over live MCP."""

    def __init__(
        self,
        *,
        project_root: Path,
        bridge: UniForgeMcpBridge | None = None,
        mcp_command: list[str] | None = None,
        env_overrides: dict[str, str] | None = None,
    ) -> None:
        self.project_root = Path(project_root).resolve()
        self.bridge = bridge or UniForgeMcpBridge()
        self.mcp_command = mcp_command
        self.env_overrides = env_overrides

    def run_dialogue(
        self,
        *,
        title: str,
        objective: str,
        verifier: Callable[[dict[str, Any], int], VerificationCheck],
        ram_budget_mb: int = 64,
        latency_budget_ms: int = 25,
        max_turns: int = 4,
        uniacf_governed: bool = True,
    ) -> DialogueRunSummary:
        conv_id = f"dlg-{uuid.uuid4().hex[:10]}"
        bounded_turns = max(1, min(max_turns, 5))
        transcript: list[dict[str, Any]] = []
        seen_hashes: list[str] = []
        acf_session = (
            UniACFWorkflowSession.start(project_root=self.project_root, title=title, objective_text=objective)
            if uniacf_governed
            else None
        )

        incoming_act = "PROPOSE"
        failure_kind = "NONE"
        tests_passed = False
        uqi_score = 0.0
        last_afir_draft: dict[str, Any] | None = None
        last_unigov_tasks: list[dict[str, Any]] | None = None
        final_act = "REJECT"

        for turn in range(1, bounded_turns + 1):
            res = self.bridge.call_tool(
                "aiforge_dialogue_step",
                {
                    "conversation_id": conv_id,
                    "turn": turn,
                    "incoming_act": incoming_act,
                    "title": title,
                    "objective": objective,
                    "ram_budget_mb": ram_budget_mb,
                    "latency_budget_ms": latency_budget_ms,
                    "failure_kind": failure_kind,
                    "seen_hashes": seen_hashes,
                    "tests_passed": tests_passed,
                    "uqi_score": uqi_score,
                    "last_afir_draft": last_afir_draft,
                    "last_unigov_tasks": last_unigov_tasks,
                },
                command=self.mcp_command,
                env_overrides=self.env_overrides,
            )
            if not res.ok or res.payload is None:
                transcript.append({"turn": turn, "sender": "uniforge", "speech_act": "REJECT", "error": res.error})
                final_act = "REJECT"
                break

            packet = res.payload
            transcript.append(packet)
            seen_hashes = list(packet.get("seen_hashes", seen_hashes))
            if packet.get("afir_draft"):
                last_afir_draft = dict(packet["afir_draft"])
            if packet.get("unigov_tasks"):
                last_unigov_tasks = list(packet["unigov_tasks"])
            ai_act = str(packet.get("speech_act", "REJECT"))

            if ai_act in ("ACCEPT", "REJECT"):
                final_act = ai_act
                break

            # UniForge independent engineering & empirical gate
            check = verifier(packet, turn)
            if acf_session is not None:
                acf_session.record_turn(turn=turn, uqi_score=check.uqi_score)
            transcript.append(
                {
                    "turn": turn,
                    "sender": "uniforge",
                    "speech_act": "EVIDENCE_REPORT" if check.passed else "CHALLENGE",
                    "passed": check.passed,
                    "uqi_score": check.uqi_score,
                    "failure_kind": check.failure_kind,
                    "summary": check.summary,
                }
            )
            if check.passed and bool(packet.get("formal_proven", False)):
                incoming_act = "EVIDENCE_REPORT"
                tests_passed = True
                uqi_score = check.uqi_score
                failure_kind = "NONE"
            else:
                incoming_act = "CHALLENGE"
                tests_passed = False
                uqi_score = check.uqi_score
                failure_kind = check.failure_kind if check.failure_kind != "NONE" else "TEST_FAILURE"

        out_dir = self.project_root / ".uniforge" / "dialogues"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"{conv_id}.json"
        out_file.write_text(json.dumps(transcript, indent=2) + "\n", encoding="utf-8")
        if acf_session is not None:
            acf_session.finish(
                accepted=(final_act == "ACCEPT"),
                artifact={"conversation_id": conv_id, "final_act": final_act, "turns": len(transcript)},
                summary=f"Dialogue {conv_id} finished with {final_act}",
            )

        return DialogueRunSummary(
            conversation_id=conv_id,
            final_act=final_act,
            accepted=(final_act == "ACCEPT"),
            turns_executed=len([t for t in transcript if t.get("sender") == "aiforge"]),
            transcript_path=str(out_file),
            transcript=transcript,
            uniacf_objective_id=acf_session.objective_id if acf_session else None,
            uniacf_db_path=str(acf_session.db_path) if acf_session else None,
        )
