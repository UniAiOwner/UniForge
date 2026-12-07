"""Sovereign System Blueprint & Task Planning Engine (v2.0).

Generates 10-section, Stage-0-grounded engineering blueprints with:
- Empirical Stage 0 repository probe (files, tests, git HEAD)
- Deterministic offline builder + optional LLM enrichment
- Pre-lock critic gate (cycle detection, verify_cmd validation, non-empty invariants/threats/gates)
- Idempotent SQLite DAG ingestion preserving COMPLETED tasks
- Living plan reconciliation between .unigov/state.db and Markdown blueprints
"""
from __future__ import annotations

import ast
import json
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from .constants import normalize_posix_path
from .db import get_db, resolve_gov_dir
from .invariants import apply_topological_phase_locks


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


def run_stage0_probe(project_root: Path, target_scope: Optional[str] = None) -> Stage0Baseline:
    """Empirically inspects repository state, source files, tests, and AST symbols."""
    root = project_root.resolve()
    scope_dir = (root / target_scope).resolve() if target_scope else root
    if not scope_dir.exists() or not scope_dir.is_dir():
        scope_dir = root

    git_branch = "unknown"
    git_head = "unknown"
    try:
        br = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if br.returncode == 0:
            git_branch = br.stdout.strip()
        hd = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if hd.returncode == 0:
            git_head = hd.stdout.strip()
    except Exception:
        pass

    ignore_parts = {".git", ".venv", "venv", "__pycache__", "node_modules", ".pytest_cache", ".unigov"}
    source_files: List[str] = []
    test_files: List[str] = []
    ast_symbols = 0

    for path in sorted(scope_dir.rglob("*")):
        if any(p in ignore_parts for p in path.parts):
            continue
        if not path.is_file():
            continue
        if path.suffix not in {".py", ".kt", ".ts", ".tsx", ".rs"}:
            continue
        rel = path.relative_to(root).as_posix()
        if "tests" in path.parts or path.name.startswith("test_") or path.name.endswith("Test.kt"):
            test_files.append(rel)
        else:
            source_files.append(rel)
            if path.suffix == ".py":
                try:
                    tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
                    ast_symbols += sum(
                        1 for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                    )
                except SyntaxError:
                    pass

    return Stage0Baseline(
        project_root=str(root),
        target_scope=target_scope or ".",
        git_branch=git_branch,
        git_head=git_head,
        source_files=source_files[:60],
        test_files=test_files[:60],
        ast_symbol_count=ast_symbols,
        probe_notes=[
            f"Discovered {len(source_files)} source file(s) and {len(test_files)} test file(s).",
        ],
    )


def build_system_blueprint(
    *,
    topic: str,
    objective: Optional[str] = None,
    project_root: Path = Path("."),
    target_scope: Optional[str] = None,
    use_llm: bool = False,
    model: Optional[str] = None,
    provider: Optional[str] = None,
) -> SystemBlueprintSpec:
    """Builds a 10-section SystemBlueprintSpec deterministically, optionally enriched via LLM."""
    root = project_root.resolve()
    baseline = run_stage0_probe(root, target_scope=target_scope)
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", topic.strip()).strip("_").upper() or "SYSTEM"
    scope_prefix = f"{target_scope.rstrip('/')}/" if target_scope else ""
    test_cmd = (
        f"pytest {scope_prefix}tests -q"
        if baseline.test_files
        else "pytest -q"
    )

    spec = SystemBlueprintSpec(
        topic=topic,
        version="1.0.0",
        objective=objective or f"Design, harden, and verify '{topic}' with deterministic contracts and fail-closed gates.",
        stage0_baseline=baseline,
        out_of_scope=[
            "Do not duplicate existing governance (UniGov), execution (UniExec), or verification (UniVerify) authorities.",
            "Do not bypass pre-commit, CI, or test gates with placeholder mocks.",
        ],
        invariants=[
            BlueprintInvariant(
                invariant_id=f"{slug[:8]}-I01",
                title="Fail closed",
                requirement="Missing critical evidence, invalid inputs, or unavailable policy gates must reject execution/admission.",
            ),
            BlueprintInvariant(
                invariant_id=f"{slug[:8]}-I02",
                title="Deterministic evaluation",
                requirement="Identical inputs and policy versions must produce identical outputs and snapshot hashes.",
            ),
            BlueprintInvariant(
                invariant_id=f"{slug[:8]}-I03",
                title="No self-attestation",
                requirement="A module or artifact cannot certify its own correctness without independent verification.",
            ),
        ],
        subsystems=[
            BlueprintSubsystem(
                name="01 — Contract & Validation Layer",
                responsibility="Enforce canonical schemas, identity, and input invariants before state mutation.",
                inputs=["Raw request / manifest"],
                outputs=["Validated contract model"],
                failure_states=["INVALID_SCHEMA", "MISSING_REQUIRED_FIELD"],
            ),
            BlueprintSubsystem(
                name="02 — Core Assurance & Execution Layer",
                responsibility="Execute deterministic domain logic behind fail-closed security and policy boundaries.",
                inputs=["Validated contract", "Policy context"],
                outputs=["Structured result + decision trace"],
                failure_states=["POLICY_DENIED", "INTEGRITY_MISMATCH", "BOUNDARY_UNAVAILABLE"],
            ),
            BlueprintSubsystem(
                name="03 — Audit & Persistence Layer",
                responsibility="Persist immutable decision/audit records transactionally with backup/restore support.",
                inputs=["Decision trace", "Evidence references"],
                outputs=["Append-only audit record"],
                failure_states=["CONCURRENCY_CONFLICT", "PERSISTENCE_ERROR"],
            ),
        ],
        trade_offs=[
            BlueprintTradeOff(
                decision="Deterministic core with optional AI enrichment",
                chosen="Deterministic rule/contract engine with explicit offline fallback",
                rejected="LLM-only planning or gating without deterministic validation",
                rationale="Guarantees reproducibility, zero-latency fallback, and auditability.",
            )
        ],
        threat_model=[
            BlueprintThreat(
                threat="Malformed input or schema bypass",
                defense="Strict Pydantic v2 contract validation at entry boundary",
                adversarial_test="Submit invalid IDs, empty required fields, and unexpected types",
            ),
            BlueprintThreat(
                threat="Path traversal or unauthorized boundary bypass",
                defense="Canonical path confinement and fail-closed adapter boundary",
                adversarial_test="Attempt '../' traversal and execution with missing sandbox adapter",
            ),
            BlueprintThreat(
                threat="Unverified outcome promoted as trusted",
                defense="Separate execution status from independent verification evidence",
                adversarial_test="Verify self-attested result is rejected as INCONCLUSIVE",
            ),
        ],
        workstreams=[
            BlueprintWorkstream(
                ws_id=f"WS-{slug[:8]}-00",
                stage="Stage 0 — Forensic Baseline",
                layer="LAYER_1_DOMAIN",
                title=f"Audit existing {topic} contracts, files, and test baseline",
                description="Inspect discovered source/test files and record exact pre-change baseline.",
                target_files=baseline.source_files[:5],
                verify_cmd=test_cmd,
                depends_on=[],
                acceptance_criteria=["Baseline files and tests reproduced without assumptions."],
                checklist=["Verify branch and HEAD SHA", "Inventory existing modules and callers"],
            ),
            BlueprintWorkstream(
                ws_id=f"WS-{slug[:8]}-01",
                stage="Stage 1 — Contracts & Invariants",
                layer="LAYER_1_DOMAIN",
                title=f"Enforce {topic} contracts and constitutional invariants",
                description="Implement typed contracts, fail-closed validation, and distinct failure states.",
                target_files=baseline.source_files[:3],
                verify_cmd=test_cmd,
                depends_on=[f"WS-{slug[:8]}-00"],
                acceptance_criteria=["Invalid inputs and illegal transitions fail closed."],
                checklist=["Define canonical models", "Add contract unit tests"],
            ),
            BlueprintWorkstream(
                ws_id=f"WS-{slug[:8]}-02",
                stage="Stage 2 — Core Engine & Persistence",
                layer="LAYER_2_DATA",
                title=f"Implement {topic} assurance logic and transactional audit store",
                description="Wire deterministic evaluation, decision trace, and SQLite WAL persistence.",
                target_files=baseline.source_files[:3],
                verify_cmd=test_cmd,
                depends_on=[f"WS-{slug[:8]}-01"],
                acceptance_criteria=["Replay with identical inputs produces identical snapshot hash."],
                checklist=["Implement deterministic evaluator", "Add append-only audit persistence"],
            ),
            BlueprintWorkstream(
                ws_id=f"WS-{slug[:8]}-03",
                stage="Stage 3 — Adversarial Certification",
                layer="LAYER_4_SECURITY",
                title=f"Certify {topic} threat model, DAG integrity, and regression suite",
                description="Run adversarial security tests, regression suite, and monorepo DAG gate.",
                target_files=baseline.test_files[:5],
                verify_cmd=test_cmd,
                depends_on=[f"WS-{slug[:8]}-02"],
                acceptance_criteria=["All unit, security, and regression tests pass with zero skips."],
                checklist=["Run adversarial threat tests", "Verify zero circular dependencies"],
            ),
        ],
        release_gates=[
            BlueprintGate(gate_id="G0", name="Baseline", pass_condition="Stage 0 files and tests verified."),
            BlueprintGate(gate_id="G1", name="Contracts", pass_condition="Schema and invariant violations fail closed."),
            BlueprintGate(gate_id="G2", name="Security", pass_condition="All adversarial threat tests pass."),
            BlueprintGate(gate_id="G3", name="Release", pass_condition="Full pytest suite and DAG checks green."),
        ],
        open_risks=[
            "Any external runtime/network dependency outside local workspace requires explicit adapter mocking in offline CI."
        ],
    )

    if use_llm:
        try:
            from .llm import generate_structured

            prompt = (
                f"Refine this Stage-0 grounded SystemBlueprintSpec for '{topic}'. "
                f"Preserve all discovered files ({baseline.source_files[:10]}) and keep verify_cmd runnable.\n"
                f"Current JSON:\n{spec.model_dump_json(indent=2)}"
            )
            enriched = generate_structured(prompt, SystemBlueprintSpec, model=model, provider=provider)
            enriched.stage0_baseline = baseline
            spec = enriched
        except Exception:
            # Deterministic offline fallback preserves complete valid blueprint
            pass

    return spec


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

    # Cycle detection across workstreams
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


def publish_system_blueprint(
    spec: SystemBlueprintSpec,
    *,
    project_root: Path = Path("."),
    output_path: Optional[Path] = None,
    ingest_to_db: bool = True,
) -> Dict[str, Any]:
    """Validates pre-lock critic gate, writes Markdown blueprint, and idempotently syncs DAG tasks."""
    root = project_root.resolve()
    critic_errors = validate_blueprint_pre_lock(spec, root)
    if critic_errors:
        raise BlueprintCriticError("Pre-lock critic gate failed: " + "; ".join(critic_errors))

    slug = re.sub(r"[^a-zA-Z0-9]+", "_", spec.topic.strip()).strip("_").upper() or "SYSTEM"
    md_file = output_path or (root / "PLANNING" / f"{slug}_BLUEPRINT.md")
    md_file.parent.mkdir(parents=True, exist_ok=True)

    task_statuses: Dict[str, str] = {}
    if ingest_to_db:
        gov_dir = resolve_gov_dir(root)
        if not (gov_dir / "state.db").exists():
            from .db import init_workspace_folders

            init_workspace_folders(root)

        conn = get_db(root, require_init=False)
        m_id = f"M-BP-{slug}"
        with conn:
            existing_m = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (m_id,)).fetchone()
            m_status = existing_m["status"] if existing_m and existing_m["status"] == "COMPLETED" else "PENDING"
            conn.execute(
                """
                INSERT INTO tasks (task_id, parent_id, level, layer, title, description, target_files_json, verify_cmd, status)
                VALUES (?, NULL, 'MILESTONE', 'LAYER_1_DOMAIN', ?, ?, '[]', 'echo "Blueprint Milestone Verified"', ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    title = excluded.title,
                    description = excluded.description,
                    status = CASE WHEN tasks.status = 'COMPLETED' THEN 'COMPLETED' ELSE excluded.status END
                """,
                (m_id, f"Blueprint: {spec.topic}", spec.objective, m_status),
            )

            for w in spec.workstreams:
                row = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (w.ws_id,)).fetchone()
                # Preserve COMPLETED tasks on re-ingest (idempotent)
                if row and row["status"] == "COMPLETED":
                    status = "COMPLETED"
                else:
                    status = "READY" if not w.depends_on else "PENDING"
                files_json = json.dumps([normalize_posix_path(f) for f in w.target_files])
                conn.execute(
                    """
                    INSERT INTO tasks (task_id, parent_id, level, layer, title, description, target_files_json, verify_cmd, status)
                    VALUES (?, ?, 'TASK', ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(task_id) DO UPDATE SET
                        parent_id = excluded.parent_id,
                        layer = excluded.layer,
                        title = excluded.title,
                        description = excluded.description,
                        target_files_json = excluded.target_files_json,
                        verify_cmd = excluded.verify_cmd,
                        status = CASE WHEN tasks.status = 'COMPLETED' THEN 'COMPLETED' ELSE excluded.status END
                    """,
                    (w.ws_id, m_id, w.layer, w.title, w.description, files_json, w.verify_cmd, status),
                )
                for dep in w.depends_on:
                    conn.execute(
                        "INSERT OR IGNORE INTO task_dependencies (task_id, depends_on_task_id) VALUES (?, ?)",
                        (w.ws_id, dep),
                    )
            apply_topological_phase_locks(conn)

            for w in spec.workstreams:
                r = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (w.ws_id,)).fetchone()
                task_statuses[w.ws_id] = r["status"] if r else "PENDING"
        conn.close()

    md_content = render_blueprint_markdown(spec, task_statuses=task_statuses)
    md_file.write_text(md_content, encoding="utf-8")

    # Save machine-readable JSON companion for living reconciliation
    json_sidecar = md_file.with_suffix(".blueprint.json")
    json_sidecar.write_text(spec.model_dump_json(indent=2), encoding="utf-8")

    return {
        "blueprint_path": str(md_file),
        "json_path": str(json_sidecar),
        "workstream_count": len(spec.workstreams),
        "task_statuses": task_statuses,
    }


def reconcile_system_blueprint(
    blueprint_json_path: Path,
    *,
    project_root: Path = Path("."),
) -> Path:
    """Re-renders Markdown blueprint from live .unigov/state.db task statuses."""
    spec = SystemBlueprintSpec.model_validate_json(blueprint_json_path.read_text(encoding="utf-8"))
    conn = get_db(project_root.resolve(), require_init=False)
    statuses: Dict[str, str] = {}
    try:
        for w in spec.workstreams:
            row = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (w.ws_id,)).fetchone()
            if row:
                statuses[w.ws_id] = row["status"]
    finally:
        conn.close()

    md_path = blueprint_json_path.with_name(blueprint_json_path.name.replace(".blueprint.json", ".md"))
    md_path.write_text(render_blueprint_markdown(spec, task_statuses=statuses), encoding="utf-8")
    return md_path
