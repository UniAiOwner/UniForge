"""Phase 8 (WS-17 & WS-18): Multi-Agent Skill Orchestration & Adaptive Benchmarking."""
from __future__ import annotations

import posixpath
from typing import Any, Dict, List, Optional, Set, Tuple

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
    owns_files: List[str] = Field(default_factory=list)
    do_not_edit: List[str] = Field(default_factory=list)
    test_command: Optional[str] = None
    lease_ids: List[str] = Field(default_factory=list)


class MultiAgentOrchestrationPlan(BaseModel):
    task_id: str
    valid: bool
    assignments: List[AgentSkillAssignment] = Field(default_factory=list)
    unassigned_skills: List[str] = Field(default_factory=list)
    conflicts: List[str] = Field(default_factory=list)


def _normalize_rel_path(path: str) -> str:
    cleaned = posixpath.normpath(path.replace("\\", "/").strip())
    return cleaned.lstrip("./") if cleaned not in ("", ".") else cleaned


def validate_disjoint_file_ownership(assignments: List[AgentSkillAssignment]) -> List[str]:
    """Verify no two assignments claim overlapping owns_files or violate their own do_not_edit."""
    conflicts: List[str] = []
    owner_by_file: Dict[str, str] = {}

    for assignment in assignments:
        forbidden = {_normalize_rel_path(p) for p in assignment.do_not_edit if p and p.strip()}
        for raw_path in assignment.owns_files:
            if not raw_path or not raw_path.strip():
                continue
            norm = _normalize_rel_path(raw_path)
            if norm in forbidden:
                conflicts.append(
                    f"Ownership violation for {assignment.agent_id}: '{norm}' is in both owns_files and do_not_edit"
                )
            prev_owner = owner_by_file.get(norm)
            if prev_owner is not None and prev_owner != assignment.agent_id:
                conflicts.append(
                    f"File ownership overlap on '{norm}': claimed by both {prev_owner} and {assignment.agent_id}"
                )
            else:
                owner_by_file[norm] = assignment.agent_id

    return conflicts


def bind_ownership_leases(
    plan: MultiAgentOrchestrationPlan,
    bus: Optional[Any] = None,
    base_level: int = 1,
    ttl_seconds: int = 120,
) -> MultiAgentOrchestrationPlan:
    """Validate disjoint ownership and acquire leveled UniBus leases with atomic rollback on conflict."""
    conflicts = validate_disjoint_file_ownership(plan.assignments)
    if conflicts:
        return plan.model_copy(
            update={
                "valid": False,
                "conflicts": list(dict.fromkeys([*plan.conflicts, *conflicts])),
            }
        )

    if bus is None:
        from unibus.bus import UniBus
        bus = UniBus()

    acquired_all: List[Tuple[str, str]] = []
    updated_assignments: List[AgentSkillAssignment] = []

    for assignment in plan.assignments:
        sorted_paths = sorted({_normalize_rel_path(p) for p in assignment.owns_files if p and p.strip()})
        held_levels: List[int] = []
        assignment_leases: List[str] = []

        for idx, norm_path in enumerate(sorted_paths):
            level = base_level + idx
            resource_id = f"file:{norm_path}"
            ok, _rec, reason = bus.acquire_leveled_lease(
                resource_id,
                assignment.agent_id,
                level=level,
                held_levels=held_levels,
                ttl_seconds=ttl_seconds,
                metadata={"task_id": plan.task_id, "skill_id": assignment.skill_id},
            )
            if not ok:
                for prev_res, prev_owner in reversed(acquired_all):
                    bus.release_lease(prev_res, owner_agent=prev_owner)
                cleared = [a.model_copy(update={"lease_ids": []}) for a in plan.assignments]
                return plan.model_copy(
                    update={
                        "valid": False,
                        "assignments": cleared,
                        "conflicts": [
                            *plan.conflicts,
                            f"Lease conflict on '{resource_id}' for {assignment.agent_id}: {reason}",
                        ],
                    }
                )
            held_levels.append(level)
            assignment_leases.append(resource_id)
            acquired_all.append((resource_id, assignment.agent_id))

        updated_assignments.append(assignment.model_copy(update={"lease_ids": assignment_leases}))

    return plan.model_copy(
        update={
            "valid": True,
            "assignments": updated_assignments,
        }
    )


def release_ownership_leases(
    plan: MultiAgentOrchestrationPlan,
    bus: Optional[Any] = None,
) -> int:
    """Release all ownership leases held by assignments in the plan."""
    if bus is None:
        from unibus.bus import UniBus
        bus = UniBus()

    released_count = 0
    for assignment in plan.assignments:
        for lease_id in assignment.lease_ids:
            if bus.release_lease(lease_id, owner_agent=assignment.agent_id):
                released_count += 1
    return released_count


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
