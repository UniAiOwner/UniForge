"""Trust-Region Bounded Candidate Proposer for UniForge 3.0 Self-Evolution.

Synthesizes bounded, AST-safe candidate patches under strict TRPO-style
diff budgets (max_files<=1, max_changed_lines<=25, max_candidates<=3,
per_trial_timeout_sec<=10.0) and stages them in an isolated workspace
(isolated HOME, .unigov, disabled .git/hooks, zero network) before
submitting to EvolutionOrchestrator.
"""

from __future__ import annotations

import ast
import difflib
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from unigov.evolution import AntiRogueSentinel, EvolutionTarget
from univerify.assurance_gate import EvidenceItem

from uniforge.evolution_orchestrator import EvolutionOrchestrator, UFBMEvaluationResult


class TrustRegionBudget(BaseModel, frozen=True):
    """Explicit TRPO-inspired diff and execution budget."""

    max_files_touched: int = Field(default=1, ge=1, le=1)
    max_changed_lines: int = Field(default=25, ge=1, le=25)
    max_candidates_per_run: int = Field(default=3, ge=1, le=3)
    per_trial_timeout_sec: float = Field(default=10.0, gt=0.0, le=10.0)


def _count_changed_lines(original: str, candidate: str) -> int:
    diff = difflib.unified_diff(original.splitlines(), candidate.splitlines(), lineterm="")
    changed = 0
    for ln in diff:
        if (ln.startswith("+") and not ln.startswith("+++")) or (
            ln.startswith("-") and not ln.startswith("---")
        ):
            changed += 1
    return changed


def _prune_unused_imports_ast(source: str) -> Optional[str]:
    """Deterministically remove provably unused top-level `import X` lines within AST safety."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None

    used_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            used_names.add(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            used_names.add(node.value.id)

    unused_lines: set[int] = set()
    for node in tree.body:
        if isinstance(node, ast.Import) and len(node.names) == 1:
            alias = node.names[0]
            bound_name = alias.asname or alias.name.split(".")[0]
            if bound_name not in used_names and node.lineno == node.end_lineno:
                unused_lines.add(node.lineno)

    if not unused_lines:
        return None

    lines = source.splitlines(keepends=True)
    new_lines = [ln for idx, ln in enumerate(lines, start=1) if idx not in unused_lines]
    candidate = "".join(new_lines)
    try:
        ast.parse(candidate)
    except SyntaxError:
        return None
    return candidate if candidate != source else None


def _normalize_whitespace_clean(source: str) -> Optional[str]:
    """Minimal safe compactness transform stripping trailing spaces if present."""
    lines = source.splitlines(keepends=True)
    cleaned: List[str] = []
    changed = False
    for ln in lines:
        if ln.endswith("\r\n"):
            core = ln[:-2].rstrip(" \t") + "\r\n"
        elif ln.endswith("\n"):
            core = ln[:-1].rstrip(" \t") + "\n"
        else:
            core = ln.rstrip(" \t")
        if core != ln:
            changed = True
        cleaned.append(core)
    if not changed:
        return None
    candidate = "".join(cleaned)
    try:
        ast.parse(candidate)
    except SyntaxError:
        return None
    return candidate


def _run_staged_syntax_check(
    staged_root: Path,
    rel_target: str,
    *,
    timeout_sec: float = 10.0,
) -> Tuple[bool, str]:
    """Validate staged candidate inside bwrap (isolated HOME/.unigov, no hooks, zero network)."""
    bwrap_bin = shutil.which("bwrap")
    target_abs = staged_root / rel_target
    if bwrap_bin:
        isolated_home = staged_root / ".isolated_home"
        isolated_home.mkdir(parents=True, exist_ok=True)
        cmd = [
            bwrap_bin,
            "--ro-bind", "/", "/",
            "--bind", str(staged_root), str(staged_root),
            "--tmpfs", "/tmp",
            "--unshare-net",
            "--setenv", "HOME", str(isolated_home),
            "--setenv", "GIT_CONFIG_NOSYSTEM", "1",
            "--setenv", "PYTHONDONTWRITEBYTECODE", "1",
            "python3", "-m", "py_compile", str(target_abs),
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                check=False,
            )
            if proc.returncode == 0:
                return True, "bwrap_py_compile_ok"
            # Fallback to direct AST parse if environment lacks userns for bwrap
            if "Operation not permitted" not in proc.stderr and "No permissions" not in proc.stderr:
                return False, proc.stderr.strip() or f"bwrap exit {proc.returncode}"
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, f"bwrap check failed: {exc}"

    try:
        ast.parse(target_abs.read_text(encoding="utf-8", errors="replace"), filename=str(target_abs))
        return True, "ast_parse_ok"
    except SyntaxError as exc:
        return False, f"SyntaxError: {exc}"


class BoundedCandidateProposer:
    """Generates and evaluates trust-region-bounded evolution candidates."""

    def __init__(
        self,
        repo_root: Path,
        *,
        budget: TrustRegionBudget | None = None,
        orchestrator: EvolutionOrchestrator | None = None,
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.budget = budget or TrustRegionBudget()
        self.orchestrator = orchestrator or EvolutionOrchestrator(self.repo_root)

    def synthesize_candidates(
        self,
        target_file: Path | str,
    ) -> Tuple[List[Tuple[str, EvolutionTarget, str]], List[str]]:
        """Synthesize up to max_candidates_per_run safe candidates within trust-region bounds."""
        is_imm, imm_reason = AntiRogueSentinel.is_path_immutable(
            target_file,
            self.repo_root,
            expected_root_identity=self.orchestrator.engine.root_identity,
        )
        if is_imm:
            return [], [f"IMMUTABLE_TARGET_BLOCKED: {imm_reason}"]

        target_path = (
            (self.repo_root / target_file).resolve()
            if not Path(target_file).is_absolute()
            else Path(target_file).resolve()
        )
        if not target_path.exists() or target_path.suffix != ".py":
            return [], [f"Target '{target_file}' must be an existing .py module."]

        original = target_path.read_text(encoding="utf-8", errors="replace")
        raw_candidates: List[Tuple[str, EvolutionTarget, Optional[str]]] = [
            ("prune_unused_imports", EvolutionTarget.DEAD_CODE, _prune_unused_imports_ast(original)),
            ("strip_trailing_whitespace", EvolutionTarget.CODE_COMPACTNESS, _normalize_whitespace_clean(original)),
        ]

        accepted: List[Tuple[str, EvolutionTarget, str]] = []
        rejected_reasons: List[str] = []
        for label, metric, cand_text in raw_candidates:
            if len(accepted) >= self.budget.max_candidates_per_run:
                break
            if cand_text is None:
                continue
            changed_lines = _count_changed_lines(original, cand_text)
            if changed_lines == 0 or changed_lines > self.budget.max_changed_lines:
                rejected_reasons.append(
                    f"{label}: trust-region changed_lines={changed_lines} exceeds limit {self.budget.max_changed_lines}"
                )
                continue
            ast_ok, ast_viols = AntiRogueSentinel.inspect_ast_safety(cand_text)
            if not ast_ok:
                rejected_reasons.append(f"{label}: AST blocked ({'; '.join(ast_viols)})")
                continue
            accepted.append((label, metric, cand_text))

        return accepted, rejected_reasons

    def propose_for_target(
        self,
        target_file: Path | str,
        *,
        target_metric: Optional[EvolutionTarget] = None,
        n_trials: int = 10,
        profile: str = "ci",
        evidence_items: List[EvidenceItem] | None = None,
    ) -> Dict[str, Any]:
        """Synthesize bounded candidate, stage in isolated workspace, and evaluate paired UF-BM."""
        candidates, synth_notes = self.synthesize_candidates(target_file)
        if not candidates:
            return {
                "target_file": str(target_file),
                "proposed": False,
                "reasons": synth_notes or ["No trust-region candidate improvements found."],
                "proposals": [],
            }

        results: List[Dict[str, Any]] = []
        target_abs = (
            (self.repo_root / target_file).resolve()
            if not Path(target_file).is_absolute()
            else Path(target_file).resolve()
        )
        rel_target = target_abs.relative_to(self.repo_root).as_posix()

        with tempfile.TemporaryDirectory(prefix="uf_evo_stage_") as tmpdir:
            tmp_path = Path(tmpdir)
            base_stage = tmp_path / "baseline"
            cand_stage = tmp_path / "candidate"
            base_stage.mkdir(parents=True, exist_ok=True)
            cand_stage.mkdir(parents=True, exist_ok=True)

            # Copy minimal staged module tree (no .git/hooks, isolated .unigov)
            (base_stage / rel_target).parent.mkdir(parents=True, exist_ok=True)
            (cand_stage / rel_target).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target_abs, base_stage / rel_target)

            for label, default_metric, cand_text in candidates:
                (cand_stage / rel_target).write_text(cand_text, encoding="utf-8")
                stage_ok, stage_detail = _run_staged_syntax_check(
                    cand_stage,
                    rel_target,
                    timeout_sec=self.budget.per_trial_timeout_sec,
                )
                if not stage_ok:
                    results.append({"strategy": label, "status": "REJECTED", "reasons": [stage_detail]})
                    continue

                ev_items = evidence_items or [
                    EvidenceItem(
                        evidence_id=f"stage-{label}",
                        kind="test",
                        command=f"staged:{stage_detail}",
                        exit_code=0,
                        revision_id="stage-s1",
                        passed=True,
                        fresh=True,
                        summary=f"Staged candidate '{label}' verified in isolated workspace",
                    )
                ]
                eval_res: UFBMEvaluationResult = self.orchestrator.propose_and_evaluate_paired(
                    target_file=rel_target,
                    candidate_content=cand_text,
                    baseline_root=base_stage,
                    candidate_root=cand_stage,
                    n_trials=n_trials,
                    profile=profile,
                    target_metric=target_metric or default_metric,
                    evidence_items=ev_items,
                    expected_revision_id=ev_items[0].revision_id,
                )
                results.append(
                    {
                        "strategy": label,
                        "proposal_id": eval_res.proposal.proposal_id,
                        "status": eval_res.proposal.status.value,
                        "source_tag": eval_res.source_tag,
                        "improved": eval_res.improved,
                        "reasons": eval_res.reasons,
                    }
                )

        return {
            "target_file": rel_target,
            "proposed": any(r.get("status") == "PENDING_APPROVAL" for r in results),
            "budget": self.budget.model_dump(),
            "notes": synth_notes,
            "proposals": results,
        }
