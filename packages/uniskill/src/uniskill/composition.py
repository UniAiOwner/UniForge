"""WS-10: Deterministic Multi-Skill Composition Planner."""
from __future__ import annotations

from typing import Dict, List, Optional, Set

from pydantic import BaseModel, Field

from uniskill.contracts.manifest import SkillManifest
from uniskill.dependencies import DependencyResolutionReport, resolve_skill_dependencies


class SkillIOContract(BaseModel):
    skill_id: str
    inputs: Set[str] = Field(default_factory=set)
    outputs: Set[str] = Field(default_factory=set)
    assumptions: Dict[str, str] = Field(default_factory=dict)


class RetryPolicy(BaseModel):
    max_retries: int = Field(default=1, ge=0)
    fail_fast: bool = True


class CompositionNode(BaseModel):
    node_id: str
    skill_id: str
    version: str
    layer_index: int
    io_contract: SkillIOContract
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)


class CompositionEdge(BaseModel):
    from_node: str
    to_node: str
    handoff_keys: List[str] = Field(default_factory=list)


class CompositionPlan(BaseModel):
    plan_id: str
    task_id: str
    valid: bool
    nodes: List[CompositionNode] = Field(default_factory=list)
    edges: List[CompositionEdge] = Field(default_factory=list)
    execution_layers: List[List[str]] = Field(default_factory=list)
    dependency_report: DependencyResolutionReport
    conflicts: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)


def build_composition_plan(
    *,
    plan_id: str,
    task_id: str,
    root_skill_ids: List[str],
    available_manifests: Dict[str, List[SkillManifest]],
    io_contracts: Optional[Dict[str, SkillIOContract]] = None,
    initial_inputs: Optional[Set[str]] = None,
    pinned_versions: Optional[Dict[str, str]] = None,
) -> CompositionPlan:
    """Builds and validates a reproducible multi-skill DAG composition plan."""
    dep_report = resolve_skill_dependencies(
        root_skill_ids=root_skill_ids,
        available_manifests=available_manifests,
        pinned_versions=pinned_versions,
    )
    errors: List[str] = []
    conflicts: List[str] = list(dep_report.conflicts)

    if not dep_report.valid:
        if dep_report.missing:
            errors.append(f"Missing dependencies: {dep_report.missing}")
        if dep_report.cycles:
            errors.append(f"Circular dependencies detected: {dep_report.cycles}")
        if dep_report.conflicts:
            errors.append(f"Version conflicts: {dep_report.conflicts}")
        return CompositionPlan(
            plan_id=plan_id,
            task_id=task_id,
            valid=False,
            dependency_report=dep_report,
            conflicts=conflicts,
            errors=errors,
        )

    contracts = io_contracts or {}
    # Detect conflicting assumptions across resolved skills
    seen_assumptions: Dict[str, tuple[str, str]] = {}
    for sid in dep_report.topological_order:
        c = contracts.get(sid, SkillIOContract(skill_id=sid))
        for key, val in sorted(c.assumptions.items()):
            if key in seen_assumptions and seen_assumptions[key][1] != val:
                other_sid, other_val = seen_assumptions[key]
                conflicts.append(
                    f"Conflicting assumption on '{key}': '{other_sid}'={other_val} vs '{sid}'={val}"
                )
            else:
                seen_assumptions[key] = (sid, val)

    # Compute layer_index for each skill (parallelizable skills share same layer_index)
    deps_map: Dict[str, Set[str]] = {sid: set() for sid in dep_report.topological_order}
    for e in dep_report.edges:
        if e.parent_skill in deps_map and e.child_skill in deps_map:
            deps_map[e.parent_skill].add(e.child_skill)

    layer_of: Dict[str, int] = {}
    for sid in dep_report.topological_order:
        if not deps_map[sid]:
            layer_of[sid] = 0
        else:
            layer_of[sid] = 1 + max(layer_of[c] for c in deps_map[sid])

    max_layer = max(layer_of.values(), default=-1)
    execution_layers: List[List[str]] = [[] for _ in range(max_layer + 1)]
    nodes: List[CompositionNode] = []
    node_id_for: Dict[str, str] = {}

    for sid in sorted(dep_report.topological_order, key=lambda s: (layer_of[s], s)):
        nid = f"node:{sid}@{dep_report.resolved_versions[sid]}"
        node_id_for[sid] = nid
        execution_layers[layer_of[sid]].append(nid)
        nodes.append(
            CompositionNode(
                node_id=nid,
                skill_id=sid,
                version=dep_report.resolved_versions[sid],
                layer_index=layer_of[sid],
                io_contract=contracts.get(sid, SkillIOContract(skill_id=sid)),
            )
        )

    # Validate data handoffs layer by layer
    available_keys: Set[str] = set(initial_inputs or set())
    edges: List[CompositionEdge] = []
    for layer in execution_layers:
        produced_this_layer: Set[str] = set()
        for nid in layer:
            sid = nid.split(":", 1)[1].split("@", 1)[0]
            c = contracts.get(sid, SkillIOContract(skill_id=sid))
            missing_inputs = sorted(c.inputs - available_keys)
            if missing_inputs:
                errors.append(f"Skill '{sid}' missing required handoff inputs: {missing_inputs}")
            for dep_sid in sorted(deps_map[sid]):
                dep_c = contracts.get(dep_sid, SkillIOContract(skill_id=dep_sid))
                handoff = sorted(dep_c.outputs & c.inputs)
                edges.append(
                    CompositionEdge(
                        from_node=node_id_for[dep_sid],
                        to_node=nid,
                        handoff_keys=handoff,
                    )
                )
            produced_this_layer.update(c.outputs)
        available_keys.update(produced_this_layer)

    if conflicts:
        errors.extend(conflicts)

    return CompositionPlan(
        plan_id=plan_id,
        task_id=task_id,
        valid=len(errors) == 0,
        nodes=nodes,
        edges=edges,
        execution_layers=execution_layers,
        dependency_report=dep_report,
        conflicts=conflicts,
        errors=errors,
    )
