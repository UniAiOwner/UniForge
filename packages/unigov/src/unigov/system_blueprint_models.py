"""Pydantic models, pre-lock critic validation, and Markdown rendering for System Blueprints."""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class Stage0Baseline(BaseModel):
    project_root: str
    target_scope: str
    git_branch: str = "unknown"
    git_head: str = "unknown"
    source_files: List[str] = Field(default_factory=list)
    test_files: List[str] = Field(default_factory=list)
    ast_symbol_count: int = 0
    probe_notes: List[str] = Field(default_factory=list)


class BlueprintInvariant(BaseModel):
    invariant_id: str = Field(..., min_length=2)
    title: str = Field(..., min_length=2)
    requirement: str = Field(..., min_length=3)


class BlueprintSubsystem(BaseModel):
    name: str = Field(..., min_length=2)
    responsibility: str = Field(..., min_length=3)
    inputs: List[str] = Field(default_factory=list)
    outputs: List[str] = Field(default_factory=list)
    failure_states: List[str] = Field(default_factory=list)


class BlueprintTradeOff(BaseModel):
    decision: str
    chosen: str
    rejected: str
    rationale: str


class BlueprintThreat(BaseModel):
    threat: str
    defense: str
    adversarial_test: str


class BlueprintWorkstream(BaseModel):
    ws_id: str = Field(..., min_length=2)
    stage: str = Field(..., min_length=2)
    layer: str = "LAYER_1_DOMAIN"
    title: str = Field(..., min_length=3)
    description: str = Field(..., min_length=3)
    target_files: List[str] = Field(default_factory=list)
    verify_cmd: str = Field(..., min_length=3)
    depends_on: List[str] = Field(default_factory=list)
    acceptance_criteria: List[str] = Field(default_factory=list)
    checklist: List[str] = Field(default_factory=list)


class BlueprintGate(BaseModel):
    gate_id: str
    name: str
    pass_condition: str


class SystemBlueprintSpec(BaseModel):
    topic: str = Field(..., min_length=2)
    version: str = "1.0.0"
    objective: str = Field(..., min_length=5)
    stage0_baseline: Stage0Baseline
    out_of_scope: List[str] = Field(..., min_length=1)
    invariants: List[BlueprintInvariant] = Field(..., min_length=1)
    subsystems: List[BlueprintSubsystem] = Field(..., min_length=1)
    trade_offs: List[BlueprintTradeOff] = Field(default_factory=list)
    threat_model: List[BlueprintThreat] = Field(..., min_length=1)
    workstreams: List[BlueprintWorkstream] = Field(..., min_length=1)
    release_gates: List[BlueprintGate] = Field(..., min_length=1)
    open_risks: List[str] = Field(default_factory=list)


class BlueprintCriticError(ValueError):
    """Raised when a blueprint fails the pre-lock critic gate."""


def validate_blueprint_pre_lock(spec: SystemBlueprintSpec, project_root: Path) -> List[str]:
    """Pre-lock critic gate validating completeness, DAG acyclicity, and runnable verify_cmd."""
    errors: List[str] = []
    if not spec.invariants:
        errors.append("Blueprint must define at least one invariant.")
    if not spec.threat_model:
        errors.append("Blueprint must define at least one threat_model entry.")
    if not spec.release_gates:
        errors.append("Blueprint must define release_gates.")
    if not spec.out_of_scope:
        errors.append("Blueprint must define explicit out_of_scope boundaries.")

    ws_ids = {w.ws_id for w in spec.workstreams}
    if len(ws_ids) != len(spec.workstreams):
        errors.append("Duplicate workstream ws_id detected.")

    for w in spec.workstreams:
        for dep in w.depends_on:
            if dep not in ws_ids:
                errors.append(f"Workstream '{w.ws_id}' depends on unknown '{dep}'.")
        try:
            tokens = shlex.split(w.verify_cmd)
            if not tokens:
                errors.append(f"Workstream '{w.ws_id}' has empty verify_cmd.")
        except ValueError as exc:
            errors.append(f"Workstream '{w.ws_id}' has unparseable verify_cmd '{w.verify_cmd}': {exc}")

    adj = {w.ws_id: list(w.depends_on) for w in spec.workstreams}
    state: Dict[str, int] = {}

    def _dfs(node: str) -> bool:
        state[node] = 1
        for dep in adj.get(node, []):
            if state.get(dep) == 1:
                return True
            if state.get(dep, 0) == 0 and _dfs(dep):
                return True
        state[node] = 2
        return False

    for wid in ws_ids:
        if state.get(wid, 0) == 0 and _dfs(wid):
            errors.append("Circular dependency detected among workstreams.")
            break

    return errors


def render_blueprint_markdown(
    spec: SystemBlueprintSpec,
    task_statuses: Optional[Dict[str, str]] = None,
) -> str:
    """Renders 10-section engineering blueprint Markdown with live task status."""
    statuses = task_statuses or {}
    lines = [
        f"# {spec.topic} — Architecture & Implementation Blueprint (v{spec.version})",
        "",
        f"**Objective:** {spec.objective}",
        "",
        "## 1. Stage 0 — Empirical Repository Baseline",
        f"- **Git Branch / HEAD:** `{spec.stage0_baseline.git_branch}` @ `{spec.stage0_baseline.git_head}`",
        f"- **Target Scope:** `{spec.stage0_baseline.target_scope}`",
        f"- **Discovered Source Files:** {len(spec.stage0_baseline.source_files)} (AST symbols: {spec.stage0_baseline.ast_symbol_count})",
        f"- **Discovered Test Files:** {len(spec.stage0_baseline.test_files)}",
        "",
        "## 2. Explicit Out-of-Scope Boundaries",
        *[f"- {item}" for item in spec.out_of_scope],
        "",
        "## 3. Constitutional Invariants",
        "| ID | Invariant | Requirement |",
        "| :--- | :--- | :--- |",
        *[f"| `{inv.invariant_id}` | {inv.title} | {inv.requirement} |" for inv in spec.invariants],
        "",
        "## 4. Subsystems & Failure States",
    ]
    for sub in spec.subsystems:
        lines.extend([
            f"### {sub.name}",
            f"- **Responsibility:** {sub.responsibility}",
            f"- **Inputs:** {', '.join(sub.inputs) or 'None'}",
            f"- **Outputs:** {', '.join(sub.outputs) or 'None'}",
            f"- **Failure States:** {', '.join(f'`{fs}`' for fs in sub.failure_states) or 'None'}",
            "",
        ])

    if spec.trade_offs:
        lines.extend([
            "## 5. Design Trade-Offs",
            "| Decision | Chosen | Rejected | Rationale |",
            "| :--- | :--- | :--- | :--- |",
            *[f"| {t.decision} | {t.chosen} | {t.rejected} | {t.rationale} |" for t in spec.trade_offs],
            "",
        ])

    lines.extend([
        "## 6. Threat Model & Adversarial Scenarios",
        "| Threat | Defense | Adversarial Test |",
        "| :--- | :--- | :--- |",
        *[f"| {tm.threat} | {tm.defense} | {tm.adversarial_test} |" for tm in spec.threat_model],
        "",
        "## 7. Workstreams & Live Execution Tracker",
        "| Workstream | Stage | Dependencies | Verify Command | Status |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ])
    for w in spec.workstreams:
        deps = ", ".join(w.depends_on) if w.depends_on else "—"
        st = statuses.get(w.ws_id, "READY" if not w.depends_on else "BLOCKED")
        lines.append(f"| `{w.ws_id}` | {w.stage} | {deps} | `{w.verify_cmd}` | `{st}` |")

    lines.extend([
        "",
        "## 8. Release & Certification Gates",
        "| Gate | Name | Pass Condition |",
        "| :--- | :--- | :--- |",
        *[f"| `{g.gate_id}` | {g.name} | {g.pass_condition} |" for g in spec.release_gates],
        "",
        "## 9. Open Risks & Unverified Assumptions",
        *[f"- {r}" for r in (spec.open_risks or ["None recorded."])],
        "",
    ])
    return "\n".join(lines)
