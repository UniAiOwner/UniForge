"""P9.2: Typed Application Screen Graph & Navigation Validation Engine."""

from __future__ import annotations

import re
from collections import deque
from typing import Dict, List, Set

from pydantic import BaseModel, ConfigDict, Field

from ui_designer.core.application_contract import ApplicationContract

_ROUTE_ARG_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


class ScreenGraphReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    valid: bool
    start_screen_id: str
    start_route: str
    reachable_screen_ids: List[str] = Field(default_factory=list)
    unreachable_screen_ids: List[str] = Field(default_factory=list)
    cycles: List[List[str]] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)


class ScreenGraphEngine:
    """Validates reachability, route arguments, targets, and navigation cycles."""

    def validate(self, contract: ApplicationContract) -> ScreenGraphReport:
        by_id = {s.screen_id: s for s in contract.screens}
        errors: List[str] = []

        adj: Dict[str, List[str]] = {sid: [] for sid in by_id}
        for s in contract.screens:
            for tgt in s.navigation_targets:
                if tgt not in by_id:
                    errors.append(f"Unknown target '{tgt}' from '{s.screen_id}'")
                elif tgt not in adj[s.screen_id]:
                    adj[s.screen_id].append(tgt)

        for edge in contract.navigation_edges:
            if edge.from_screen_id not in by_id or edge.to_screen_id not in by_id:
                errors.append(f"Invalid edge {edge.from_screen_id} -> {edge.to_screen_id}")
                continue
            if edge.to_screen_id not in adj[edge.from_screen_id]:
                adj[edge.from_screen_id].append(edge.to_screen_id)
            target_route = by_id[edge.to_screen_id].route
            route_args = set(_ROUTE_ARG_RE.findall(target_route))
            declared_args = {a.name for a in edge.arguments}
            missing = sorted(route_args - declared_args)
            if missing:
                errors.append(f"Edge '{edge.action_id}' missing route arguments: {', '.join(missing)}")

        # BFS reachability from start_screen_id
        visited: Set[str] = set()
        q: deque[str] = deque([contract.start_screen_id])
        while q:
            curr = q.popleft()
            if curr in visited:
                continue
            visited.add(curr)
            for nxt in adj.get(curr, []):
                if nxt not in visited:
                    q.append(nxt)

        reachable = [s.screen_id for s in contract.screens if s.screen_id in visited]
        unreachable = [s.screen_id for s in contract.screens if s.screen_id not in visited]
        if unreachable:
            errors.append(f"Unreachable screens from '{contract.start_screen_id}': {', '.join(unreachable)}")

        # Detect cycles (ordinary bidirectional/hub-and-spoke navigation cycles are allowed and recorded)
        cycles: List[List[str]] = []
        color: Dict[str, int] = {sid: 0 for sid in by_id}
        stack: List[str] = []

        def _dfs(node: str) -> None:
            color[node] = 1
            stack.append(node)
            for nxt in adj.get(node, []):
                if color[nxt] == 1:
                    idx = stack.index(nxt)
                    cycles.append(stack[idx:] + [nxt])
                elif color[nxt] == 0:
                    _dfs(nxt)
            stack.pop()
            color[node] = 2

        for sid in by_id:
            if color[sid] == 0:
                _dfs(sid)

        return ScreenGraphReport(
            valid=(len(errors) == 0),
            start_screen_id=contract.start_screen_id,
            start_route=by_id[contract.start_screen_id].route,
            reachable_screen_ids=reachable,
            unreachable_screen_ids=unreachable,
            cycles=cycles,
            errors=errors,
        )
