"""Phase 8 (WS-17 & WS-18): Multi-Agent Skill Orchestration & Adaptive Benchmarking."""
from __future__ import annotations

from typing import Dict, List, Optional, Set

from pydantic import BaseModel, Field

from uniskill.discovery import RegisteredSkillCandidate, RoutingDecision, TaskProfile, discover_and_route_skills


class AgentCapabilityProfile(BaseModel):
    agent_id: str
    role: str
    supported_capabilities: Set[str] = Field(default_factory=set)
    max_concurrent_tasks: int = 1


class AgentSkillAssignment(BaseModel):
    agent_id: str
    skill_id: str
    version: str
    capabilities_assigned: List[str] = Field(default_factory=list)


class MultiAgentOrchestrationPlan(BaseModel):
    task_id: str
    valid: bool
    assignments: List[AgentSkillAssignment] = Field(default_factory=list)
    unassigned_skills: List[str] = Field(default_factory=list)
    conflicts: List[str] = Field(default_factory=list)


def assign_skills_to_agents(
    *,
    task_id: str,
    routing: RoutingDecision,
    agents: List[AgentCapabilityProfile],
) -> MultiAgentOrchestrationPlan:
    """WS-17: Deterministically assigns selected skills to capable agents with isolation checks."""
    assignments: List[AgentSkillAssignment] = []
    unassigned: List[str] = []
    agent_load: Dict[str, int] = {a.agent_id: 0 for a in agents}

    for sel in routing.selected_skills:
        matched_agent: Optional[AgentCapabilityProfile] = None
        for ag in sorted(agents, key=lambda a: (agent_load[a.agent_id], a.agent_id)):
            if agent_load[ag.agent_id] >= ag.max_concurrent_tasks:
                continue
            if set(sel.matched_capabilities).issubset(ag.supported_capabilities) or (
                set(sel.matched_capabilities) & ag.supported_capabilities
            ):
                matched_agent = ag
                break
        if matched_agent is None:
            unassigned.append(sel.skill_id)
        else:
            agent_load[matched_agent.agent_id] += 1
            assignments.append(
                AgentSkillAssignment(
                    agent_id=matched_agent.agent_id,
                    skill_id=sel.skill_id,
                    version=sel.version,
                    capabilities_assigned=list(sel.matched_capabilities),
                )
            )

    return MultiAgentOrchestrationPlan(
        task_id=task_id,
        valid=(len(unassigned) == 0 and len(assignments) > 0),
        assignments=assignments,
        unassigned_skills=unassigned,
    )


class SkillBenchmarkMetrics(BaseModel):
    skill_id: str
    version: str
    accuracy: float = Field(..., ge=0.0, le=1.0)
    reliability: float = Field(..., ge=0.0, le=1.0)
    avg_latency_ms: float = Field(..., ge=0.0)
    failure_rate: float = Field(..., ge=0.0, le=1.0)
    sample_count: int = Field(..., ge=0)


def adaptive_route_with_benchmarks(
    *,
    profile: TaskProfile,
    candidates: List[RegisteredSkillCandidate],
    benchmarks: Dict[str, SkillBenchmarkMetrics],
    allowed_permissions: Optional[Set[str]] = None,
    min_samples_for_adaptive: int = 5,
) -> RoutingDecision:
    """WS-18: Risk- and benchmark-aware routing that preserves deterministic trust/policy gates."""
    adjusted: List[RegisteredSkillCandidate] = []
    for c in candidates:
        bm = benchmarks.get(f"{c.manifest.skill_id}@{c.manifest.version}")
        if bm is not None and bm.sample_count >= min_samples_for_adaptive:
            calibrated_rate = round(max(0.0, min(1.0, (bm.accuracy * 0.5) + (bm.reliability * 0.5) - (bm.failure_rate * 0.25))), 4)
            adjusted.append(c.model_copy(update={"historical_success_rate": calibrated_rate}))
        else:
            # Insufficient benchmark evidence -> deterministic baseline fallback
            adjusted.append(c)

    return discover_and_route_skills(
        profile=profile,
        candidates=adjusted,
        allowed_permissions=allowed_permissions,
    )
