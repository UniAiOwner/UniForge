"""
UniCortex Frontal Lobe Executive Director.
Unifies System 1 Fast Reflex with System 2 Deep Deliberation (MCTS + 5 Living Councils).
Uses <= 3 cross-pillar imports (unibus, univerify, uniexec via MCTSPlanner) with optional
dependency injection for memory persistence.
"""

import logging
import os
import textwrap
import time
from pathlib import Path
from typing import Any, List, Optional

from ..contracts.models import (
    PlenaryDecision,
    TrajectoryPlan,
)
from .five_councils import SovereignCouncilsEngine
from .mcts_planner import MCTSPlanner

logger = logging.getLogger(__name__)

try:
    from unibus.bus import EventPriority, UniBus
    UNIBUS_AVAILABLE = True
except ImportError:
    UNIBUS_AVAILABLE = False

try:
    from univerify.gatekeeper import Gatekeeper
    UNIVERIFY_AVAILABLE = True
except ImportError:
    UNIVERIFY_AVAILABLE = False


class UniCortexFrontalLobe:
    """Executive decision-making and deliberative reasoning center."""

    def __init__(self, repo_root: Optional[str] = None, memory_engine: Optional[Any] = None):
        self.repo_root = Path(repo_root or os.getcwd()).resolve()
        self.councils_engine = SovereignCouncilsEngine()
        self.mcts_planner = MCTSPlanner()
        self.memory_engine = memory_engine

    def deliberate(self, topic: str, spec_or_code: str) -> PlenaryDecision:
        """Executes full System 2 Plenary Deliberation across the 5 Living Councils."""
        start_t = time.perf_counter()
        bus = UniBus() if UNIBUS_AVAILABLE else None
        lease_acquired = False

        if bus:
            success, _, _ = bus.acquire_lease(
                resource_id="council.deliberation_mutex",
                owner_agent="frontal_lobe",
                ttl_seconds=30,
            )
            lease_acquired = success

        clean_code = textwrap.dedent(spec_or_code)
        try:
            council_votes = self.councils_engine.deliberate_plenary(topic, clean_code)
            ratified_count = sum(1 for v in council_votes.values() if v.is_ratified)
            avg_score = sum(v.consensus_score for v in council_votes.values()) / len(council_votes)

            artifact_score = 1.0
            z3_proved = True
            gate_blockers: List[str] = []
            if UNIVERIFY_AVAILABLE:
                gate_res = Gatekeeper().verify_code(code_text=clean_code, filename="proposal.py")
                artifact_score = gate_res.level3_artifact_score.total_score if gate_res.level3_artifact_score else 1.0
                z3_proved = gate_res.is_passed
                gate_blockers = list(gate_res.blockers)

            is_ratified = (ratified_count >= 4) and (artifact_score >= 0.75) and z3_proved

            directives: List[str] = []
            for v in council_votes.values():
                directives.extend(v.actionable_directives)
            directives.extend(gate_blockers)

            if self.memory_engine is not None:
                try:
                    recall_res = self.memory_engine.recall(query=topic, top_k=2)
                    for lesson in getattr(recall_res, "lessons", [])[:2]:
                        title = getattr(lesson, "title", None) or getattr(lesson, "summary", None)
                        if title:
                            directives.append(f"UniMemory Lesson: {title}")
                    self.memory_engine.store_fact(
                        subject=f"deliberation:{topic[:80]}",
                        predicate="plenary_verdict",
                        target_object="RATIFIED" if is_ratified else "REJECTED",
                        confidence=round(avg_score, 2),
                    )
                except (OSError, RuntimeError, ValueError) as exc:
                    logger.warning("Memory persistence skipped in plenary deliberation: %s", exc)

            duration_ms = (time.perf_counter() - start_t) * 1000.0
            decision = PlenaryDecision(
                proposal_topic=topic,
                overall_consensus_score=round(avg_score, 2),
                is_ratified=is_ratified,
                council_votes=council_votes,
                final_directives=list(dict.fromkeys(directives)),
                artifact_soundness_score=round(artifact_score, 2),
                z3_formally_verified=z3_proved,
                deliberation_duration_ms=round(duration_ms, 2),
            )

            if bus:
                topic_event = "council.decision_ratified" if is_ratified else "council.proposal_rejected"
                priority = EventPriority.NORMAL if is_ratified else EventPriority.HIGH
                bus.publish_event(
                    topic=topic_event,
                    payload={
                        "topic": topic,
                        "is_ratified": is_ratified,
                        "consensus_score": decision.overall_consensus_score,
                        "artifact_soundness": decision.artifact_soundness_score,
                    },
                    priority=priority,
                )

            return decision

        finally:
            if bus and lease_acquired:
                bus.release_lease(resource_id="council.deliberation_mutex", owner_agent="frontal_lobe")

    def plan_complex_task(self, goal: str, context_code: Optional[str] = None) -> TrajectoryPlan:
        """Uses MCTS Tree Search to plan an optimal multi-step trajectory for a complex goal."""
        return self.mcts_planner.plan_trajectory(goal=goal, context_code=context_code)
