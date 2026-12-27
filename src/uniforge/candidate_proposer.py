"""Trust-Region Bounded Candidate Proposer & Fault-Guided Funnel for UniForge 3.0.

Combines Ochiai + Decay Salience + Blast-Radius fault localization,
persistent UCT operator selection, normalized MDL Occam's Razor ranking,
multiset AST structural divergence bounds (D_AST <= 0.20, floor 40),
differential AST safety, O_NOFOLLOW/S_ISREG confinement, and strict bwrap
isolation before routing candidates through EvolutionOrchestrator.
"""

from __future__ import annotations

import ast
import difflib
import math
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zlib
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict, Field

from unigov.evolution import AntiRogueSentinel, EvolutionTarget
from unigov.path_confinement import PathConfinementError, resolve_confined_path
from unigov.reflexive_learner import FaultTarget, ReflexiveLearner, rank_fault_targets
from univerify.assurance_gate import EvidenceItem

from uniforge.evolution_orchestrator import EvolutionOrchestrator, UFBMEvaluationResult

_MAX_EXTERNAL_BYTES = 262_144
_TROJAN_BIDI_CHARS = frozenset(
    {
        "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
        "\u2066", "\u2067", "\u2068", "\u2069",
        "\u200b", "\u200c", "\u200d", "\ufeff",
    }
)
_RE_HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class TrustRegionBudget(BaseModel, frozen=True):
    """Explicit TRPO-inspired diff and execution budget."""

    max_files_touched: int = Field(default=1, ge=1, le=1)
    max_changed_lines: int = Field(default=25, ge=1, le=25)
    max_candidates_per_run: int = Field(default=3, ge=1, le=3)
    per_trial_timeout_sec: float = Field(default=10.0, gt=0.0, le=10.0)
    max_ast_divergence: float = Field(default=0.20, gt=0.0, le=1.0)
    max_cyclomatic: int = Field(default=15, ge=1)
    max_cyclomatic_delta: int = Field(default=3, ge=0)
    max_ast_depth: int = Field(default=8, ge=1)
    max_line_length: int = Field(default=200, ge=40)


class CandidateComplexityReport(BaseModel):
    """Quantitative structural complexity, MDL, and AST divergence metrics."""

    model_config = ConfigDict(frozen=True)

    original_ast_nodes: int = Field(ge=0)
    candidate_ast_nodes: int = Field(ge=0)
    original_cyclomatic: int = Field(ge=1)
    candidate_cyclomatic: int = Field(ge=1)
    ast_divergence: float = Field(ge=0.0)
    original_mdl_bytes: int = Field(ge=0)
    candidate_mdl_bytes: int = Field(ge=0)
    mdl_zlib_ratio: float = Field(ge=0.0)
    changed_lines: int = Field(ge=0)
    files_touched: int = Field(ge=0, le=1)


def _count_changed_lines(original: str, candidate: str) -> int:
    diff = difflib.unified_diff(original.splitlines(), candidate.splitlines(), lineterm="")
    changed = 0
    for ln in diff:
        if (ln.startswith("+") and not ln.startswith("+++")) or (
            ln.startswith("-") and not ln.startswith("---")
        ):
            changed += 1
    return changed


def _read_confined_regular_text(
    file_path: Path | str,
    repo_root: Path,
    *,
    expected_root_identity: Optional[Tuple[int, int]] = None,
) -> str:
    """Open path with O_NOFOLLOW, verify S_ISREG, <= 256KB, UTF-8, and reject Trojan Bidi/NUL."""
    resolved = resolve_confined_path(
        file_path,
        repo_root,
        allow_internal=False,
        require_exists=True,
        reject_hardlinks=True,
        expected_root_identity=expected_root_identity,
    )
    fd = os.open(str(resolved), os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise PathConfinementError(f"Non-regular file rejected: {resolved}")
        if st.st_size > _MAX_EXTERNAL_BYTES:
            raise ValueError(f"File exceeds {_MAX_EXTERNAL_BYTES} byte cap: {st.st_size} bytes")
        raw = os.read(fd, _MAX_EXTERNAL_BYTES + 1)
    finally:
        os.close(fd)

    if len(raw) > _MAX_EXTERNAL_BYTES:
        raise ValueError(f"File exceeds {_MAX_EXTERNAL_BYTES} byte cap")
    if b"\x00" in raw:
        raise ValueError("NUL byte rejected in candidate/patch file")
    text = raw.decode("utf-8")
    if any(ch in _TROJAN_BIDI_CHARS for ch in text):
        raise ValueError("Trojan Source Bidi/invisible Unicode character rejected")
    return text


def _ast_multiset_and_stats(source: str) -> Tuple[Counter[Tuple[str, int]], int, int, int, int]:
    """Return (node_type+depth_bucket Counter, total_nodes, max_func_cyclomatic, max_depth, zlib_bytes)."""
    tree = ast.parse(source)
    counts: Counter[Tuple[str, int]] = Counter()
    max_depth = 0

    def _walk_depth(node: ast.AST, depth: int) -> None:
        nonlocal max_depth
        max_depth = max(max_depth, depth)
        counts[(type(node).__name__, depth // 2)] += 1
        for child in ast.iter_child_nodes(node):
            _walk_depth(child, depth + 1)

    _walk_depth(tree, 0)
    total_nodes = sum(counts.values())

    branch_types = (
        ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith,
        ast.ExceptHandler, ast.BoolOp, ast.IfExp, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp,
    )
    max_cyc = 1
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            cyc = 1 + sum(1 for sub in ast.walk(node) if isinstance(sub, branch_types))
            max_cyc = max(max_cyc, cyc)
    if max_cyc == 1:
        max_cyc = 1 + sum(1 for sub in ast.walk(tree) if isinstance(sub, branch_types))

    dumped = ast.dump(tree, include_attributes=False).encode("utf-8")
    mdl_bytes = len(zlib.compress(dumped, level=9))
    return counts, total_nodes, max_cyc, max_depth, mdl_bytes


def _check_silent_behavior_deletion(original: str, candidate: str) -> List[str]:
    """Reject candidates that delete public symbols/asserts or gut functions to pass/None."""
    reasons: List[str] = []
    orig_tree = ast.parse(original)
    cand_tree = ast.parse(candidate)

    def _public_symbols(t: ast.Module) -> Counter[str]:
        syms: Counter[str] = Counter()
        for node in t.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                syms[node.name] += 1
        return syms

    orig_syms = _public_symbols(orig_tree)
    cand_syms = _public_symbols(cand_tree)
    for name, cnt in orig_syms.items():
        if cand_syms.get(name, 0) < cnt:
            reasons.append(f"SILENT_SYMBOL_DELETION: Public symbol '{name}' removed")

    orig_asserts = sum(1 for n in ast.walk(orig_tree) if isinstance(n, ast.Assert))
    cand_asserts = sum(1 for n in ast.walk(cand_tree) if isinstance(n, ast.Assert))
    if cand_asserts < orig_asserts:
        reasons.append(f"ASSERTION_DELETION: Assert count dropped ({orig_asserts} -> {cand_asserts})")

    def _is_gutted_body(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
        stmts = [
            s for s in fn.body
            if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))
        ]
        if len(stmts) != 1:
            return False
        s0 = stmts[0]
        if isinstance(s0, ast.Pass):
            return True
        if isinstance(s0, ast.Expr) and isinstance(s0.value, ast.Constant) and s0.value.value is Ellipsis:
            return True
        if isinstance(s0, ast.Return) and (s0.value is None or isinstance(s0.value, ast.Constant)):
            return True
        return False

    orig_fns = {
        n.name: n for n in ast.walk(orig_tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    for n in ast.walk(cand_tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in orig_fns:
            if not _is_gutted_body(orig_fns[n.name]) and _is_gutted_body(n):
                reasons.append(f"FUNCTION_GUTTED: Function '{n.name}' replaced with trivial pass/constant return")
    return reasons


def compute_complexity_report(
    original: str,
    candidate: str,
    *,
    budget: TrustRegionBudget,
) -> Tuple[CandidateComplexityReport, List[str]]:
    """Compute multiset D_AST (floor 40), cyclomatic/depth caps, MDL proxy, and anti-deletion checks."""
    c_orig, n_orig, cyc_orig, _d_orig, mdl_orig = _ast_multiset_and_stats(original)
    c_cand, n_cand, cyc_cand, d_cand, mdl_cand = _ast_multiset_and_stats(candidate)

    l1_diff = sum(abs(c_orig[k] - c_cand[k]) for k in (set(c_orig) | set(c_cand)))
    d_ast = round(l1_diff / float(max(n_orig, 40)), 6)
    changed_lines = _count_changed_lines(original, candidate)
    mdl_ratio = round(mdl_cand / float(max(mdl_orig, 1)), 6)

    report = CandidateComplexityReport(
        original_ast_nodes=n_orig,
        candidate_ast_nodes=n_cand,
        original_cyclomatic=cyc_orig,
        candidate_cyclomatic=cyc_cand,
        ast_divergence=d_ast,
        original_mdl_bytes=mdl_orig,
        candidate_mdl_bytes=mdl_cand,
        mdl_zlib_ratio=mdl_ratio,
        changed_lines=changed_lines,
        files_touched=1,
    )

    violations: List[str] = []
    if d_ast > budget.max_ast_divergence:
        violations.append(f"AST_DIVERGENCE_EXCEEDED: D_AST={d_ast:.4f} > {budget.max_ast_divergence}")
    if cyc_cand > budget.max_cyclomatic:
        violations.append(f"CYCLOMATIC_EXCEEDED: {cyc_cand} > {budget.max_cyclomatic}")
    if (cyc_cand - cyc_orig) > budget.max_cyclomatic_delta:
        violations.append(f"CYCLOMATIC_DELTA_EXCEEDED: +{cyc_cand - cyc_orig} > +{budget.max_cyclomatic_delta}")
    if d_cand > budget.max_ast_depth:
        violations.append(f"AST_DEPTH_EXCEEDED: {d_cand} > {budget.max_ast_depth}")
    for idx, ln in enumerate(candidate.splitlines(), start=1):
        if len(ln) > budget.max_line_length:
            violations.append(f"LINE_LENGTH_EXCEEDED: line {idx} has {len(ln)} > {budget.max_line_length} chars")
            break
    violations.extend(_check_silent_behavior_deletion(original, candidate))
    return report, violations


def compute_mdl_loss(
    *,
    pass_rate: float,
    latency_ms: float,
    baseline_latency_ms: float,
    ast_divergence: float,
    changed_lines: int,
    max_ast_divergence: float = 0.20,
    max_changed_lines: int = 25,
) -> float:
    """Normalized MDL Occam's Razor objective L(h) over [0, 1]-scaled terms."""
    err_term = max(0.0, 1.0 - pass_rate) + 0.05 * (latency_ms / max(baseline_latency_ms, 1.0))
    comp_term = 0.15 * (
        0.5 * (ast_divergence / max(max_ast_divergence, 1e-6))
        + 0.5 * (changed_lines / float(max(1, max_changed_lines)))
    )
    return round(err_term + comp_term, 6)


def check_generalization_gap(
    *,
    dev_pass_rate: float,
    holdout_pass_rate: float,
    baseline_holdout_pass_rate: float,
    max_gap: float = 0.05,
) -> Tuple[bool, str]:
    """Enforce Dev vs Holdout generalization bound Gap(h) <= 0.05 and non-regression."""
    gap = round(dev_pass_rate - holdout_pass_rate, 6)
    if holdout_pass_rate < baseline_holdout_pass_rate:
        return False, (
            f"HOLDOUT_REGRESSION: holdout pass_rate {holdout_pass_rate:.4f} < baseline {baseline_holdout_pass_rate:.4f}"
        )
    if gap > max_gap:
        return False, f"GENERALIZATION_GAP_EXCEEDED: dev-holdout gap {gap:.4f} > {max_gap:.4f}"
    return True, "GENERALIZATION_OK"


def _parse_and_apply_unified_patch(
    repo_root: Path,
    patch_text: str,
    *,
    expected_target: Optional[Path | str] = None,
) -> Tuple[str, str]:
    """Parse strict 1-file unified diff in-memory and apply hunks with exact context matching."""
    lines = patch_text.splitlines(keepends=True)
    minus_headers = [ln for ln in lines if ln.startswith("--- ")]
    plus_headers = [ln for ln in lines if ln.startswith("+++ ")]
    if len(minus_headers) != 1 or len(plus_headers) != 1:
        raise ValueError(
            f"Patch must touch exactly 1 file (found {len(minus_headers)} '---' and {len(plus_headers)} '+++' headers)"
        )

    raw_old = minus_headers[0][4:].strip().split("\t")[0]
    raw_new = plus_headers[0][4:].strip().split("\t")[0]
    if raw_old == "/dev/null" or raw_new == "/dev/null":
        raise ValueError("Patch file creation/deletion (/dev/null) is blocked")

    rel_old = raw_old[2:] if raw_old.startswith("a/") else raw_old
    rel_new = raw_new[2:] if raw_new.startswith("b/") else raw_new
    if rel_old != rel_new:
        raise ValueError(f"Patch header mismatch: '{rel_old}' != '{rel_new}'")
    if expected_target is not None:
        exp_norm = str(expected_target).replace("\\", "/").lstrip("./")
        if exp_norm != rel_new and Path(expected_target).resolve() != (repo_root / rel_new).resolve():
            raise ValueError(f"Patch header '{rel_new}' does not match --target '{expected_target}'")

    resolved_target = resolve_confined_path(
        rel_new,
        repo_root,
        allow_internal=False,
        require_exists=True,
        reject_hardlinks=True,
    )
    rel_target = resolved_target.relative_to(repo_root).as_posix()
    orig_text = _read_confined_regular_text(resolved_target, repo_root)
    orig_lines = orig_text.splitlines(keepends=True)

    # Apply hunks strictly at exact 1-based line numbers with 100% context matching
    result: List[str] = []
    orig_idx = 0
    i = 0
    while i < len(lines) and not lines[i].startswith("@@ "):
        i += 1
    if i >= len(lines):
        raise ValueError("Patch contains no unified diff hunks")

    while i < len(lines):
        hdr = _RE_HUNK_HEADER.match(lines[i])
        if not hdr:
            raise ValueError(f"Malformed hunk header at patch line {i + 1}")
        old_start = int(hdr.group(1)) - 1
        if old_start < orig_idx or old_start > len(orig_lines):
            raise ValueError(f"Hunk line offset {old_start + 1} out of bounds or overlapping")
        result.extend(orig_lines[orig_idx:old_start])
        orig_idx = old_start
        i += 1
        while i < len(lines) and not lines[i].startswith("@@ "):
            hline = lines[i]
            if hline.startswith(" "):
                if orig_idx >= len(orig_lines) or orig_lines[orig_idx] != hline[1:]:
                    raise ValueError(f"Context mismatch at line {orig_idx + 1}")
                result.append(orig_lines[orig_idx])
                orig_idx += 1
            elif hline.startswith("-"):
                if orig_idx >= len(orig_lines) or orig_lines[orig_idx] != hline[1:]:
                    raise ValueError(f"Deletion context mismatch at line {orig_idx + 1}")
                orig_idx += 1
            elif hline.startswith("+"):
                result.append(hline[1:])
            elif hline.startswith("\\"):
                pass
            else:
                raise ValueError(f"Unexpected diff line prefix at patch line {i + 1}")
            i += 1

    result.extend(orig_lines[orig_idx:])
    return rel_target, "".join(result)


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
    strict_bwrap: bool = False,
) -> Tuple[bool, str]:
    """Validate staged candidate inside bwrap (full namespace unshare, zero network)."""
    bwrap_bin = shutil.which("bwrap")
    target_abs = staged_root / rel_target
    if bwrap_bin:
        isolated_home = staged_root / ".isolated_home"
        isolated_home.mkdir(parents=True, exist_ok=True)
        cmd = [
            bwrap_bin,
            "--ro-bind", "/", "/",
            "--tmpfs", "/tmp",
            "--bind", str(staged_root), str(staged_root),
            "--unshare-net",
            "--unshare-pid",
            "--unshare-ipc",
            "--unshare-uts",
            "--die-with-parent",
            "--new-session",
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
            if strict_bwrap:
                return False, proc.stderr.strip() or f"bwrap exit {proc.returncode}"
            if "Operation not permitted" not in proc.stderr and "No permissions" not in proc.stderr:
                return False, proc.stderr.strip() or f"bwrap exit {proc.returncode}"
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, f"bwrap check failed: {exc}"
    elif strict_bwrap:
        return False, "bwrap binary missing; strict_bwrap=True forbids host fallback"

    try:
        ast.parse(target_abs.read_text(encoding="utf-8", errors="replace"), filename=str(target_abs))
        return True, "ast_parse_ok"
    except SyntaxError as exc:
        return False, f"SyntaxError: {exc}"


class BoundedCandidateProposer:
    """Generates, ranks, and evaluates trust-region-bounded evolution candidates."""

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

    def select_uct_operators(self, operators: Sequence[str]) -> List[str]:
        """Rank synthesis operators via persistent UCT bandit (prioritizing unvisited n_a=0)."""
        stats = self.orchestrator.engine.ledger.get_operator_stats()
        total_n = max(2.0, sum(v["trials"] for v in stats.values()))
        scored: List[Tuple[int, float, str]] = []
        for op in operators:
            entry = stats.get(op)
            if entry is None or entry["trials"] <= 0:
                scored.append((0, float("inf"), op))
            else:
                n_a = entry["trials"]
                uct = entry["mean_reward"] + math.sqrt(math.log(total_n) / (n_a + 1.0))
                scored.append((1, -uct, op))
        scored.sort(key=lambda item: (item[0], item[1], item[2]))
        return [op for _, _, op in scored[: self.budget.max_candidates_per_run]]

    def _validate_candidate_text(
        self,
        target_file: Path | str,
        original: str,
        candidate_text: str,
        *,
        reject_complexity_bloat: bool = True,
    ) -> Tuple[bool, Optional[CandidateComplexityReport], List[str]]:
        is_imm, imm_reason = AntiRogueSentinel.is_path_immutable(
            target_file,
            self.repo_root,
            expected_root_identity=self.orchestrator.engine.root_identity,
        )
        if is_imm:
            return False, None, [f"IMMUTABLE_TARGET_BLOCKED: {imm_reason}"]

        if any(ch in _TROJAN_BIDI_CHARS for ch in candidate_text) or "\x00" in candidate_text:
            return False, None, ["TROJAN_OR_NUL_REJECTED"]

        changed_lines = _count_changed_lines(original, candidate_text)
        if changed_lines == 0:
            return False, None, ["NO_OP_DIFF: changed_lines == 0"]
        if changed_lines > self.budget.max_changed_lines:
            return False, None, [
                f"TRUST_REGION_LINES_EXCEEDED: changed_lines={changed_lines} > {self.budget.max_changed_lines}"
            ]

        ast_ok, ast_viols = AntiRogueSentinel.inspect_differential_ast_safety(original, candidate_text)
        if not ast_ok:
            return False, None, [f"AST_SAFETY_BLOCKED: {'; '.join(ast_viols)}"]

        comp_report, comp_viols = compute_complexity_report(original, candidate_text, budget=self.budget)
        if reject_complexity_bloat and comp_viols:
            return False, comp_report, comp_viols
        return True, comp_report, []

    def _stage_and_evaluate_candidates(
        self,
        rel_target: str,
        candidates: Sequence[Tuple[str, EvolutionTarget, str, CandidateComplexityReport]],
        *,
        n_trials: int = 10,
        profile: str = "ci",
        evidence_items: List[EvidenceItem] | None = None,
        strict_bwrap: bool = False,
    ) -> List[Dict[str, Any]]:
        if n_trials < 10:
            raise ValueError(f"n_trials must be >= 10 for paired UF-BM holdout evaluation (got {n_trials})")

        target_abs = resolve_confined_path(
            rel_target,
            self.repo_root,
            allow_internal=False,
            require_exists=True,
            reject_hardlinks=True,
            expected_root_identity=self.orchestrator.engine.root_identity,
        )
        results: List[Dict[str, Any]] = []

        with tempfile.TemporaryDirectory(prefix="uf_evo_stage_") as tmpdir:
            tmp_path = Path(tmpdir)
            base_stage = tmp_path / "baseline"
            cand_stage = tmp_path / "candidate"
            base_stage.mkdir(parents=True, exist_ok=True)
            cand_stage.mkdir(parents=True, exist_ok=True)

            (base_stage / rel_target).parent.mkdir(parents=True, exist_ok=True)
            (cand_stage / rel_target).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target_abs, base_stage / rel_target)

            for label, metric, cand_text, comp_report in candidates[: self.budget.max_candidates_per_run]:
                (cand_stage / rel_target).write_text(cand_text, encoding="utf-8")
                stage_ok, stage_detail = _run_staged_syntax_check(
                    cand_stage,
                    rel_target,
                    timeout_sec=self.budget.per_trial_timeout_sec,
                    strict_bwrap=strict_bwrap,
                )
                if not stage_ok:
                    self.orchestrator.engine.ledger.record_operator_outcome(label, 0.0)
                    results.append({"strategy": label, "status": "REJECTED", "reasons": [stage_detail]})
                    continue

                eval_res: UFBMEvaluationResult = self.orchestrator.propose_and_evaluate_paired(
                    target_file=rel_target,
                    candidate_content=cand_text,
                    baseline_root=base_stage,
                    candidate_root=cand_stage,
                    n_trials=n_trials,
                    profile=profile,
                    target_metric=metric,
                    evidence_items=evidence_items or (),
                )
                mdl_loss = compute_mdl_loss(
                    pass_rate=eval_res.candidate_metrics.pass_rate,
                    latency_ms=eval_res.candidate_metrics.latency_ms,
                    baseline_latency_ms=eval_res.baseline_metrics.latency_ms,
                    ast_divergence=comp_report.ast_divergence,
                    changed_lines=comp_report.changed_lines,
                    max_ast_divergence=self.budget.max_ast_divergence,
                    max_changed_lines=self.budget.max_changed_lines,
                )
                reward = max(0.0, 1.0 - mdl_loss) if eval_res.proposal.status.value == "PENDING_APPROVAL" else 0.0
                self.orchestrator.engine.ledger.record_operator_outcome(label, reward)

                results.append(
                    {
                        "strategy": label,
                        "proposal_id": eval_res.proposal.proposal_id,
                        "status": eval_res.proposal.status.value,
                        "source_tag": eval_res.source_tag,
                        "runner_execution_id": eval_res.proposal.runner_execution_id,
                        "improved": eval_res.improved,
                        "mdl_loss": mdl_loss,
                        "complexity": comp_report.model_dump(),
                        "reasons": eval_res.reasons,
                    }
                )

        # Rank surviving candidates by lowest MDL loss, then lowest zlib ratio
        results.sort(
            key=lambda r: (
                0 if r.get("status") == "PENDING_APPROVAL" else 1,
                float(r.get("mdl_loss", 999.0)),
                float((r.get("complexity") or {}).get("mdl_zlib_ratio", 999.0)),
            )
        )
        return results

    def synthesize_candidates(
        self,
        target_file: Path | str,
    ) -> Tuple[List[Tuple[str, EvolutionTarget, str, CandidateComplexityReport]], List[str]]:
        """Synthesize up to max_candidates_per_run safe candidates within trust-region bounds."""
        is_imm, imm_reason = AntiRogueSentinel.is_path_immutable(
            target_file,
            self.repo_root,
            expected_root_identity=self.orchestrator.engine.root_identity,
        )
        if is_imm:
            return [], [f"IMMUTABLE_TARGET_BLOCKED: {imm_reason}"]

        target_path = resolve_confined_path(
            target_file,
            self.repo_root,
            allow_internal=False,
            require_exists=True,
            reject_hardlinks=True,
            expected_root_identity=self.orchestrator.engine.root_identity,
        )
        if target_path.suffix != ".py":
            return [], [f"Target '{target_file}' must be an existing .py module."]

        original = _read_confined_regular_text(
            target_path,
            self.repo_root,
            expected_root_identity=self.orchestrator.engine.root_identity,
        )
        generators: Dict[str, Tuple[EvolutionTarget, Optional[str]]] = {
            "prune_unused_imports": (EvolutionTarget.DEAD_CODE, _prune_unused_imports_ast(original)),
            "strip_trailing_whitespace": (EvolutionTarget.CODE_COMPACTNESS, _normalize_whitespace_clean(original)),
        }
        ordered_ops = self.select_uct_operators(list(generators.keys()))

        accepted: List[Tuple[str, EvolutionTarget, str, CandidateComplexityReport]] = []
        rejected_reasons: List[str] = []
        for label in ordered_ops:
            metric, cand_text = generators[label]
            if cand_text is None:
                continue
            ok, comp_report, reasons = self._validate_candidate_text(target_file, original, cand_text)
            if not ok or comp_report is None:
                rejected_reasons.append(f"{label}: {'; '.join(reasons)}")
                continue
            accepted.append((label, metric, cand_text, comp_report))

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

        target_abs = resolve_confined_path(
            target_file,
            self.repo_root,
            allow_internal=False,
            require_exists=True,
            reject_hardlinks=True,
            expected_root_identity=self.orchestrator.engine.root_identity,
        )
        rel_target = target_abs.relative_to(self.repo_root).as_posix()
        override_cands = [
            (lbl, target_metric or def_m, txt, comp)
            for lbl, def_m, txt, comp in candidates
        ]
        results = self._stage_and_evaluate_candidates(
            rel_target,
            override_cands,
            n_trials=n_trials,
            profile=profile,
            evidence_items=evidence_items,
            strict_bwrap=False,
        )
        return {
            "target_file": rel_target,
            "proposed": any(r.get("status") == "PENDING_APPROVAL" for r in results),
            "budget": self.budget.model_dump(),
            "notes": synth_notes,
            "proposals": results,
        }

    def propose_from_candidate(
        self,
        target_file: Path | str | None = None,
        *,
        candidate_content: str | None = None,
        candidate_file: Path | str | None = None,
        patch_content: str | None = None,
        patch_file: Path | str | None = None,
        strategy_label: str = "external_candidate",
        target_metric: EvolutionTarget = EvolutionTarget.INVARIANT_STRENGTHENING,
        n_trials: int = 10,
        profile: str = "ci",
        evidence_items: List[EvidenceItem] | None = None,
        reject_complexity_bloat: bool = True,
    ) -> Dict[str, Any]:
        """Funnel external/agent/LLM candidate or single-file unified patch through strict bwrap + UF-BM."""
        if candidate_file is not None:
            candidate_content = _read_confined_regular_text(
                candidate_file,
                self.repo_root,
                expected_root_identity=self.orchestrator.engine.root_identity,
            )
        if patch_file is not None:
            patch_content = _read_confined_regular_text(
                patch_file,
                self.repo_root,
                expected_root_identity=self.orchestrator.engine.root_identity,
            )

        if patch_content is not None:
            rel_target, cand_text = _parse_and_apply_unified_patch(
                self.repo_root,
                patch_content,
                expected_target=target_file,
            )
        elif candidate_content is not None and target_file is not None:
            target_abs = resolve_confined_path(
                target_file,
                self.repo_root,
                allow_internal=False,
                require_exists=True,
                reject_hardlinks=True,
                expected_root_identity=self.orchestrator.engine.root_identity,
            )
            rel_target = target_abs.relative_to(self.repo_root).as_posix()
            cand_text = candidate_content
        else:
            raise ValueError("Provide either (target_file + candidate_content/candidate_file) or (patch_content/patch_file)")

        original = _read_confined_regular_text(
            rel_target,
            self.repo_root,
            expected_root_identity=self.orchestrator.engine.root_identity,
        )
        ok, comp_report, reasons = self._validate_candidate_text(
            rel_target,
            original,
            cand_text,
            reject_complexity_bloat=reject_complexity_bloat,
        )
        if not ok or comp_report is None:
            return {
                "target_file": rel_target,
                "proposed": False,
                "reasons": reasons,
                "complexity": comp_report.model_dump() if comp_report else None,
                "proposals": [],
            }

        results = self._stage_and_evaluate_candidates(
            rel_target,
            [(strategy_label, target_metric, cand_text, comp_report)],
            n_trials=n_trials,
            profile=profile,
            evidence_items=evidence_items,
            strict_bwrap=True,
        )
        return {
            "target_file": rel_target,
            "proposed": any(r.get("status") == "PENDING_APPROVAL" for r in results),
            "budget": self.budget.model_dump(),
            "complexity": comp_report.model_dump(),
            "proposals": results,
        }

    def propose_from_clusters(
        self,
        *,
        storage_dir: Path | None = None,
        db_path: Path | None = None,
        recurrence_threshold: int = 2,
        min_salience: float | None = None,
        max_targets: int = 1,
        n_trials: int = 10,
        profile: str = "ci",
        candidate_synthesizer: Callable[[FaultTarget, str], Optional[str]] | None = None,
    ) -> Dict[str, Any]:
        """Localize failing modules via Ochiai + Decay + Blast-Radius and route top targets through funnel."""
        learner = ReflexiveLearner(
            storage_dir=storage_dir or (self.repo_root / ".unigov" / "learning"),
            db_path=db_path,
        )
        if not learner.episodes:
            return {"proposed": False, "ranked_targets": [], "notes": ["No reflexive episodes recorded."], "proposals": []}

        rules = learner.cluster_and_synthesize_rules(
            recurrence_threshold=recurrence_threshold,
            min_salience=min_salience,
        )
        active_sigs = {r.trigger_pattern for r in rules}
        filtered_eps = [ep for ep in learner.episodes if ep.error_signature in active_sigs] if active_sigs else learner.episodes
        ranked = rank_fault_targets(filtered_eps, min_score=0.0)

        proposals: List[Dict[str, Any]] = []
        valid_targets: List[FaultTarget] = []
        for ft in ranked:
            is_imm, _ = AntiRogueSentinel.is_path_immutable(
                ft.file_path,
                self.repo_root,
                expected_root_identity=self.orchestrator.engine.root_identity,
            )
            if is_imm or not ft.file_path.endswith(".py"):
                continue
            cand_abs = self.repo_root / ft.file_path
            if not cand_abs.exists():
                continue
            valid_targets.append(ft)
            if len(valid_targets) >= min(max_targets, self.budget.max_candidates_per_run):
                break

        for ft in valid_targets:
            if candidate_synthesizer is not None:
                orig_text = _read_confined_regular_text(
                    ft.file_path,
                    self.repo_root,
                    expected_root_identity=self.orchestrator.engine.root_identity,
                )
                synth_code = candidate_synthesizer(ft, orig_text)
                if synth_code is not None:
                    res = self.propose_from_candidate(
                        ft.file_path,
                        candidate_content=synth_code,
                        strategy_label="reflexive_fix",
                        target_metric=EvolutionTarget.INVARIANT_STRENGTHENING,
                        n_trials=n_trials,
                        profile=profile,
                    )
                    proposals.append(res)
                    continue
            proposals.append(
                self.propose_for_target(
                    ft.file_path,
                    target_metric=EvolutionTarget.INVARIANT_STRENGTHENING,
                    n_trials=n_trials,
                    profile=profile,
                )
            )

        return {
            "proposed": any(p.get("proposed") for p in proposals),
            "ranked_targets": [t.model_dump() for t in valid_targets],
            "proposals": proposals,
        }
