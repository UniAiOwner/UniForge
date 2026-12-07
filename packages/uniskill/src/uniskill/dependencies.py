"""WS-09: Deterministic Skill Dependency Graph & Version Resolution."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from uniskill.contracts.manifest import SkillManifest
from uniskill.trust import _parse_semver_tuple, _satisfies_version_constraint


class DependencyEdge(BaseModel):
    parent_skill: str
    child_skill: str
    version_constraint: str


class DependencyResolutionReport(BaseModel):
    valid: bool
    resolved_versions: Dict[str, str] = Field(default_factory=dict)
    topological_order: List[str] = Field(default_factory=list)
    edges: List[DependencyEdge] = Field(default_factory=list)
    cycles: List[List[str]] = Field(default_factory=list)
    conflicts: List[str] = Field(default_factory=list)
    missing: List[str] = Field(default_factory=list)


def resolve_skill_dependencies(
    *,
    root_skill_ids: List[str],
    available_manifests: Dict[str, List[SkillManifest]],
    pinned_versions: Optional[Dict[str, str]] = None,
    max_depth: int = 16,
    max_nodes: int = 128,
) -> DependencyResolutionReport:
    """Resolves direct & transitive dependencies, pins, cycles, and version conflicts."""
    pins = dict(pinned_versions or {})
    constraints_by_skill: Dict[str, List[Tuple[str, str]]] = {}
    missing: List[str] = []
    conflicts: List[str] = []
    edges: List[DependencyEdge] = []
    selected: Dict[str, SkillManifest] = {}

    def _pick_version(skill_id: str, required_by: str, constraint: str) -> Optional[SkillManifest]:
        candidates = available_manifests.get(skill_id, [])
        if not candidates:
            missing.append(f"{skill_id} (required by {required_by}: {constraint})")
            return None

        sorted_cands = sorted(
            candidates,
            key=lambda m: _parse_semver_tuple(m.version),
            reverse=True,
        )
        if skill_id in pins:
            pinned_ver = pins[skill_id]
            for m in sorted_cands:
                if m.version == pinned_ver:
                    if not _satisfies_version_constraint(m.version, constraint):
                        conflicts.append(
                            f"Pinned {skill_id}=={pinned_ver} violates {required_by}'s constraint '{constraint}'."
                        )
                        return None
                    return m
            missing.append(f"{skill_id}=={pinned_ver} (pinned)")
            return None

        for m in sorted_cands:
            if _satisfies_version_constraint(m.version, constraint):
                return m
        conflicts.append(f"No version of '{skill_id}' satisfies '{constraint}' (required by {required_by}).")
        return None

    queue: List[Tuple[str, str, str]] = [(sid, "<root>", ">=0.0.0") for sid in sorted(set(root_skill_ids))]
    visited_pairs: set[Tuple[str, str, str]] = set()

    while queue:
        sid, req_by, constraint = queue.pop(0)
        if (sid, req_by, constraint) in visited_pairs:
            continue
        visited_pairs.add((sid, req_by, constraint))

        constraints_by_skill.setdefault(sid, []).append((req_by, constraint))
        chosen = _pick_version(sid, req_by, constraint)
        if chosen is None:
            continue

        if sid in selected and selected[sid].version != chosen.version:
            # Verify previously selected version also satisfies all constraints
            prev = selected[sid]
            if not all(_satisfies_version_constraint(prev.version, c) for _, c in constraints_by_skill[sid]):
                conflicts.append(
                    f"Version conflict for '{sid}': {prev.version} vs {chosen.version} ({constraints_by_skill[sid]})."
                )
                continue
        else:
            # Check all accumulated constraints against chosen
            if not all(_satisfies_version_constraint(chosen.version, c) for _, c in constraints_by_skill[sid]):
                conflicts.append(
                    f"Version conflict for '{sid}': constraints {constraints_by_skill[sid]} are incompatible."
                )
                continue
            selected[sid] = chosen

        for dep in chosen.dependencies:
            edges.append(
                DependencyEdge(
                    parent_skill=sid,
                    child_skill=dep.skill_id,
                    version_constraint=dep.version_constraint,
                )
            )
            queue.append((dep.skill_id, sid, dep.version_constraint))

    # Cycle detection & topological order (dependencies before dependents)
    adj: Dict[str, List[str]] = {sid: [] for sid in selected}
    for e in edges:
        if e.parent_skill in adj and e.child_skill in selected and e.child_skill not in adj[e.parent_skill]:
            adj[e.parent_skill].append(e.child_skill)

    state: Dict[str, int] = {}
    cycles: List[List[str]] = []
    topo: List[str] = []

    def _dfs(node: str, path: List[str]) -> None:
        if len(path) > max_depth:
            conflicts.append(f"Dependency graph exceeded max_depth={max_depth} at '{node}'.")
            return
        state[node] = 1
        for child in sorted(adj.get(node, [])):
            if state.get(child) == 1:
                cycles.append(path[path.index(child) :] + [child])
            elif state.get(child, 0) == 0:
                _dfs(child, path + [child])
        state[node] = 2
        topo.append(node)

    if len(selected) > max_nodes:
        conflicts.append(f"Dependency graph exceeded max_nodes={max_nodes} ({len(selected)} nodes).")

    for sid in sorted(selected):
        if state.get(sid, 0) == 0:
            _dfs(sid, [sid])

    valid = not missing and not conflicts and not cycles
    return DependencyResolutionReport(
        valid=valid,
        resolved_versions={k: selected[k].version for k in sorted(selected)},
        topological_order=topo if valid else [],
        edges=edges,
        cycles=cycles,
        conflicts=conflicts,
        missing=missing,
    )
