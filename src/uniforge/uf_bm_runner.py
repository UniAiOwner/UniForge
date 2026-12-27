"""Statistically rigorous UF-BM-01..10 paired trial runner for UniForge 3.0."""

from __future__ import annotations

import ast
import hashlib
import math
import random
import statistics
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, Field
from unimemory.digital_twin.scanner import DigitalTwinScanner
from unimemory.retriever import UnifiedRetriever


class UFBMTrialPoint(BaseModel):
    task_id: str
    seed: int
    split: str = "held_out"
    retrieval_recall: float = Field(ge=0.0, le=1.0)
    token_count: int = Field(ge=0)
    latency_ms: float = Field(ge=0.0)
    pass_rate: float = Field(ge=0.0, le=1.0)


class MetricStatsReport(BaseModel):
    metric: str
    baseline_median: float
    candidate_median: float
    median_delta: float
    ci95_low: float
    ci95_high: float
    se: float
    wilcoxon_p: float
    holm_adjusted_p: float
    noise_floor_eps: float
    regressed: bool
    improved: bool


class UFBMStatisticalReport(BaseModel):
    n_trials: int
    distinct_task_count: int
    profile: str
    source_tag: str = "SYNTHETIC_UNVERIFIED"
    held_out_only: bool = True
    runner_execution_id: Optional[str] = None
    baseline_tree_sha256: str = ""
    candidate_sha256: str = ""
    eval_suite_sha256: str = ""
    metrics: Dict[str, MetricStatsReport]
    pareto_passed: bool
    high_se_blocked: bool
    promote_allowed: bool
    reasons: List[str] = Field(default_factory=list)


@dataclass(frozen=True)
class _HeldOutTask:
    task_id: str
    seed: int
    query: str
    expected_token_substrings: Tuple[str, ...]
    split: str = "held_out"


_HELD_OUT_TASKS: Tuple[_HeldOutTask, ...] = (
    _HeldOutTask("uf_bm_01", 101, "auth token verify", ("verify", "auth"), "held_out"),
    _HeldOutTask("uf_bm_02", 102, "ledger paise invoice", ("paise", "ledger"), "held_out"),
    _HeldOutTask("uf_bm_03", 103, "scanner ignore git", ("scanner", "ignore"), "held_out"),
    _HeldOutTask("uf_bm_04", 104, "sqlite wal readonly", ("sqlite", "wal"), "held_out"),
    _HeldOutTask("uf_bm_05", 105, "tenant workspace scope", ("tenant", "workspace"), "held_out"),
    _HeldOutTask("uf_bm_06", 106, "promotion rollback journal", ("promotion", "rollback"), "held_out"),
    _HeldOutTask("uf_bm_07", 107, "projection digest graph", ("projection", "graph"), "held_out"),
    _HeldOutTask("uf_bm_08", 108, "redaction secret pattern", ("redact", "secret"), "held_out"),
    _HeldOutTask("uf_bm_09", 109, "ablation benchmark ndcg", ("ablation", "ndcg"), "held_out"),
    _HeldOutTask("uf_bm_10", 110, "sandbox bwrap isolation", ("sandbox", "bwrap"), "held_out"),
)


def _paired_bootstrap_ci(
    deltas: Sequence[float], *, n_boot: int = 2000, seed: int = 42
) -> Tuple[float, float, float]:
    n = len(deltas)
    if n == 0:
        return (0.0, 0.0, 0.0)
    rng = random.Random(seed)
    means: List[float] = []
    for _ in range(n_boot):
        sample = [deltas[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    se = statistics.pstdev(means) if len(means) > 1 else 0.0
    return (
        round(means[int(0.025 * n_boot)], 6),
        round(means[int(0.975 * n_boot)], 6),
        round(se, 6),
    )


def _wilcoxon_signed_rank_p(deltas: Sequence[float]) -> float:
    non_zero = [d for d in deltas if abs(d) > 1e-12]
    n = len(non_zero)
    if n == 0:
        return 1.0
    ranked = sorted(enumerate(non_zero), key=lambda item: abs(item[1]))
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(abs(ranked[j + 1][1]) - abs(ranked[i][1])) <= 1e-12:
            j += 1
        avg_rank = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[ranked[k][0]] = avg_rank
        i = j + 1
    w_pos = sum(ranks[idx] for idx, d in enumerate(non_zero) if d > 0)
    w_neg = sum(ranks[idx] for idx, d in enumerate(non_zero) if d < 0)
    w_stat = min(w_pos, w_neg)
    mean_w = n * (n + 1) / 4.0
    sd_w = math.sqrt(n * (n + 1) * (2 * n + 1) / 24.0)
    if sd_w <= 0.0:
        return 1.0
    z = abs(w_stat - mean_w) / sd_w
    p_val = math.erfc(z / math.sqrt(2.0))
    return round(min(1.0, max(0.0, p_val)), 6)


def _holm_bonferroni(p_values: Dict[str, float]) -> Dict[str, float]:
    ordered = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(ordered)
    adjusted: Dict[str, float] = {}
    running_max = 0.0
    for idx, (name, p) in enumerate(ordered):
        val = min(1.0, (m - idx) * p)
        running_max = max(running_max, val)
        adjusted[name] = round(running_max, 6)
    return adjusted


def evaluate_paired_trials(
    baseline_trials: Sequence[UFBMTrialPoint],
    candidate_trials: Sequence[UFBMTrialPoint],
    *,
    profile: str = "ci",
    source_tag: str = "SYNTHETIC_UNVERIFIED",
) -> UFBMStatisticalReport:
    """Evaluate N>=10 paired trials with bootstrap 95% CI, Wilcoxon + Holm-Bonferroni, and fixed eps."""
    n = min(len(baseline_trials), len(candidate_trials))
    distinct_tasks = len({t.task_id for t in baseline_trials[:n]})
    reasons: List[str] = []

    if n < 10 or distinct_tasks < 10:
        reasons.append(
            f"INSUFFICIENT_PAIRED_TRIALS: required >=10 distinct tasks/trials, got n={n}, distinct={distinct_tasks}"
        )

    b_lat = [t.latency_ms for t in baseline_trials[:n]]
    c_lat = [t.latency_ms for t in candidate_trials[:n]]
    b_tok = [float(t.token_count) for t in baseline_trials[:n]]
    c_tok = [float(t.token_count) for t in candidate_trials[:n]]
    b_rec = [t.retrieval_recall for t in baseline_trials[:n]]
    c_rec = [t.retrieval_recall for t in candidate_trials[:n]]
    b_pas = [t.pass_rate for t in baseline_trials[:n]]
    c_pas = [t.pass_rate for t in candidate_trials[:n]]

    med_b_lat = statistics.median(b_lat) if b_lat else 0.0
    med_b_tok = statistics.median(b_tok) if b_tok else 0.0

    specs = (
        ("pass_rate", b_pas, c_pas, 0.0, True),
        ("retrieval_recall", b_rec, c_rec, 0.005, True),
        ("latency_ms", b_lat, c_lat, max(2.0, 0.05 * med_b_lat), False),
        ("token_count", b_tok, c_tok, max(5.0, 0.01 * med_b_tok), False),
    )

    raw_p: Dict[str, float] = {}
    prelim: Dict[str, Dict[str, Any]] = {}
    for name, b_vals, c_vals, eps, higher_better in specs:
        # Orient deltas so positive always means candidate improved over baseline
        deltas = [
            (c - b) if higher_better else (b - c)
            for b, c in zip(b_vals, c_vals)
        ]
        ci_low, ci_high, se = _paired_bootstrap_ci(deltas)
        p_val = _wilcoxon_signed_rank_p(deltas)
        raw_p[name] = p_val
        med_b = round(statistics.median(b_vals), 6) if b_vals else 0.0
        med_c = round(statistics.median(c_vals), 6) if c_vals else 0.0
        med_d = round(statistics.median(deltas), 6) if deltas else 0.0
        regressed = ci_low < -eps or med_d < -eps
        improved = ci_low > 0.0 and med_d > eps
        high_se = se > max(eps, 1e-6) and ci_low < 0.0 < ci_high and med_d <= eps
        prelim[name] = {
            "med_b": med_b,
            "med_c": med_c,
            "med_d": med_d,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "se": se,
            "p_val": p_val,
            "eps": round(eps, 6),
            "regressed": regressed,
            "improved": improved,
            "high_se": high_se,
        }

    holm = _holm_bonferroni(raw_p)
    metric_reports: Dict[str, MetricStatsReport] = {}
    any_regressed = False
    any_sig_improved = False
    high_se_blocked = False

    for name, info in prelim.items():
        adj_p = holm[name]
        sig_improved = bool(info["improved"] and adj_p <= 0.05)
        if info["regressed"]:
            any_regressed = True
            reasons.append(f"{name}_regressed(delta={info['med_d']}, ci=[{info['ci_low']},{info['ci_high']}], eps={info['eps']})")
        if info["high_se"]:
            high_se_blocked = True
        if sig_improved:
            any_sig_improved = True
        metric_reports[name] = MetricStatsReport(
            metric=name,
            baseline_median=info["med_b"],
            candidate_median=info["med_c"],
            median_delta=info["med_d"],
            ci95_low=info["ci_low"],
            ci95_high=info["ci_high"],
            se=info["se"],
            wilcoxon_p=info["p_val"],
            holm_adjusted_p=adj_p,
            noise_floor_eps=info["eps"],
            regressed=info["regressed"],
            improved=sig_improved,
        )

    if not any_sig_improved:
        reasons.append("NO_STATISTICALLY_SIGNIFICANT_IMPROVEMENT(holm_p<=0.05 & ci95_low>0)")

    pareto_passed = (n >= 10 and distinct_tasks >= 10 and not any_regressed and any_sig_improved)
    promote_allowed = pareto_passed and not (high_se_blocked and not any_sig_improved)
    return UFBMStatisticalReport(
        n_trials=n,
        distinct_task_count=distinct_tasks,
        profile=profile,
        source_tag=source_tag,
        held_out_only=True,
        metrics=metric_reports,
        pareto_passed=pareto_passed,
        high_se_blocked=high_se_blocked,
        promote_allowed=promote_allowed,
        reasons=reasons,
    )


class UFBMSuiteRunner:
    """Runs N>=10 paired baseline vs candidate trials over distinct held-out tasks."""

    @staticmethod
    def _measure_workspace(root: Path, task: _HeldOutTask) -> UFBMTrialPoint:
        t0 = time.perf_counter()
        twin = DigitalTwinScanner(root, project_id=f"ufbm-{task.task_id}").scan()
        retriever = UnifiedRetriever(db_conn=None)
        hits = retriever.retrieve_structural_context(task.query, twin=twin, top_k=5)
        elapsed_ms = max(0.01, (time.perf_counter() - t0) * 1000.0)

        py_files = sorted(root.rglob("*.py"))
        passed_parse = 0
        total_chars = 0
        for p in py_files:
            try:
                src = p.read_text(encoding="utf-8", errors="replace")
                total_chars += len(src)
                ast.parse(src, filename=str(p))
                passed_parse += 1
            except SyntaxError:
                pass
        pass_rate = (passed_parse / len(py_files)) if py_files else 1.0

        hit_text = " ".join(f"{h['entity_id']} {h['name']} {h.get('path') or ''}".lower() for h in hits)
        matched = sum(1 for tok in task.expected_token_substrings if tok in hit_text)
        recall = matched / max(1, len(task.expected_token_substrings))
        token_count = max(1, (total_chars + 3) // 4)
        return UFBMTrialPoint(
            task_id=task.task_id,
            seed=task.seed,
            split=task.split,
            retrieval_recall=round(recall, 4),
            token_count=token_count,
            latency_ms=round(elapsed_ms, 4),
            pass_rate=round(pass_rate, 4),
        )

    @staticmethod
    def _tree_sha256(root: Path) -> str:
        h = hashlib.sha256()
        for p in sorted(Path(root).rglob("*.py")):
            rel = p.relative_to(root).as_posix()
            h.update(rel.encode("utf-8"))
            h.update(p.read_bytes())
        return h.hexdigest()

    @classmethod
    def run_paired_trials(
        cls,
        baseline_root: Path,
        candidate_root: Path,
        *,
        n_trials: int = 10,
        profile: str = "ci",
    ) -> Tuple[List[UFBMTrialPoint], List[UFBMTrialPoint], UFBMStatisticalReport]:
        tasks = _HELD_OUT_TASKS[: max(10, n_trials)]
        base_points = [cls._measure_workspace(Path(baseline_root), t) for t in tasks]
        cand_points = [cls._measure_workspace(Path(candidate_root), t) for t in tasks]
        report = evaluate_paired_trials(
            base_points,
            cand_points,
            profile=profile,
            source_tag="UF_BM_SUITE_RUNNER",
        )
        suite_sig = "|".join(f"{t.task_id}:{t.seed}:{t.query}" for t in tasks)
        report = report.model_copy(
            update={
                "runner_execution_id": f"ufbm-run-{uuid.uuid4().hex[:12]}",
                "baseline_tree_sha256": cls._tree_sha256(Path(baseline_root)),
                "candidate_sha256": cls._tree_sha256(Path(candidate_root)),
                "eval_suite_sha256": hashlib.sha256(suite_sig.encode("utf-8")).hexdigest(),
            }
        )
        return base_points, cand_points, report
