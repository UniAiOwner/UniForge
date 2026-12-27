"""Mandatory 4-arm ablation benchmark for weighted, hub-pruned ProjectDigitalTwin."""

from __future__ import annotations

import argparse
import json
import math
import random
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from unimemory.digital_twin.models import EntityType, ProjectDigitalTwin
from unimemory.digital_twin.projection_adapter import (
    TwinToGraphProjectionAdapter,
    score_structural_ppr,
)
from unimemory.digital_twin.scanner import DigitalTwinScanner


@dataclass(frozen=True)
class AblationQuery:
    query_id: str
    query: str
    relevant_ids: Tuple[str, ...]
    is_distractor: bool = False


def _tokenize(text: str) -> List[str]:
    return [t for t in "".join(ch if ch.isalnum() else " " for ch in text.lower()).split() if len(t) >= 2]


def _bm25_lexical_rank(twin: ProjectDigitalTwin, query: str, top_k: int = 10) -> List[str]:
    q_tokens = set(_tokenize(query))
    if not q_tokens:
        return []
    scored: List[Tuple[str, float]] = []
    for eid, ent in twin.entities.items():
        if ent.deleted:
            continue
        doc_tokens = set(_tokenize(f"{eid} {ent.name} {ent.path or ''}"))
        overlap = len(q_tokens & doc_tokens)
        if overlap > 0:
            scored.append((eid, overlap / math.sqrt(max(1, len(doc_tokens)))))
    scored.sort(key=lambda x: (-x[1], x[0]))
    return [eid for eid, _ in scored[:top_k]]


def _ndcg_at_k(ranked: Sequence[str], relevant: set[str], k: int = 10) -> float:
    if not relevant:
        return 1.0 if not ranked else 0.0
    dcg = 0.0
    for idx, item in enumerate(ranked[:k]):
        if item in relevant:
            dcg += 1.0 / math.log2(idx + 2)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_hits))
    return (dcg / idcg) if idcg > 0 else 0.0


def _mrr(ranked: Sequence[str], relevant: set[str]) -> float:
    if not relevant:
        return 0.0
    for idx, item in enumerate(ranked):
        if item in relevant:
            return 1.0 / (idx + 1)
    return 0.0


def _paired_bootstrap_ci(
    a_vals: Sequence[float], b_vals: Sequence[float], *, n_boot: int = 1000, seed: int = 42
) -> Tuple[float, float]:
    rng = random.Random(seed)
    diffs = [b - a for a, b in zip(a_vals, b_vals)]
    n = len(diffs)
    if n == 0:
        return (0.0, 0.0)
    means: List[float] = []
    for _ in range(n_boot):
        sample = [diffs[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    return (round(means[int(0.025 * n_boot)], 6), round(means[int(0.975 * n_boot)], 6))


def _build_ci_corpus(root: Path) -> Tuple[ProjectDigitalTwin, List[AblationQuery]]:
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "tests").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "specs").mkdir(parents=True, exist_ok=True)

    # Create 75 filler modules imported by __init__.py so file:src/__init__.py becomes a high-degree hub
    init_lines: List[str] = []
    for i in range(75):
        (root / "src" / f"filler_{i:02d}.py").write_text(f"VAL_{i} = {i}\n", encoding="utf-8")
        init_lines.append(f"from src.filler_{i:02d} import VAL_{i}")
    (root / "src" / "__init__.py").write_text("\n".join(init_lines) + "\n", encoding="utf-8")

    # Domain subgraphs with structural 1-hop / 2-hop links
    (root / "src" / "auth_service.py").write_text(
        "from src import __init__\ndef verify_token(tok: str) -> bool:\n    return bool(tok)\n",
        encoding="utf-8",
    )
    (root / "tests" / "test_auth_service.py").write_text(
        "from src.auth_service import verify_token\ndef test_ok():\n    assert verify_token('x')\n",
        encoding="utf-8",
    )
    (root / "docs" / "specs" / "auth_spec.md").write_text("# Auth Spec\nToken verification.\n", encoding="utf-8")

    (root / "src" / "billing_ledger.py").write_text(
        "def compute_paise(amt: int) -> int:\n    return amt * 100\n",
        encoding="utf-8",
    )
    (root / "tests" / "test_billing_ledger.py").write_text(
        "from src.billing_ledger import compute_paise\ndef test_paise():\n    assert compute_paise(1) == 100\n",
        encoding="utf-8",
    )

    twin = DigitalTwinScanner(root, project_id="ablation-ci").scan()
    queries = [
        AblationQuery(
            query_id="q1",
            query="auth_service verify_token",
            relevant_ids=("file:src/auth_service.py", "sym:src/auth_service.py:verify_token", "test:tests/test_auth_service.py"),
        ),
        AblationQuery(
            query_id="q2",
            query="billing_ledger compute_paise",
            relevant_ids=("file:src/billing_ledger.py", "sym:src/billing_ledger.py:compute_paise", "test:tests/test_billing_ledger.py"),
        ),
        AblationQuery(
            query_id="q3",
            query="test_auth_service verify_token",
            relevant_ids=("test:tests/test_auth_service.py", "file:src/auth_service.py", "sym:src/auth_service.py:verify_token"),
        ),
        AblationQuery(
            query_id="d1",
            query="quantum cryptography lattice shader",
            relevant_ids=(),
            is_distractor=True,
        ),
        AblationQuery(
            query_id="d2",
            query="vulkan raytracing fluid simulation",
            relevant_ids=(),
            is_distractor=True,
        ),
    ]
    return twin, queries


def run_ablation(profile: str = "ci") -> Dict[str, object]:
    with tempfile.TemporaryDirectory() as td:
        twin, queries = _build_ci_corpus(Path(td))
        proj = TwinToGraphProjectionAdapter.to_projection(twin)

        # Build 3-entity unweighted twin projection for baseline comparison
        basic_types = {EntityType.Project, EntityType.File, EntityType.Test}
        twin3_entities = {k: v for k, v in twin.entities.items() if v.entity_type in basic_types}
        twin3_rels = [
            r.model_copy(update={"weight": 1.0, "effective_weight": 1.0})
            for r in twin.relations
            if r.source_id in twin3_entities and r.target_id in twin3_entities
        ]
        proj3 = TwinToGraphProjectionAdapter.to_projection(
            twin.model_copy(update={"entities": twin3_entities, "relations": twin3_rels}),
            min_effective_weight=0.0,
        )
        proj20_unweighted = TwinToGraphProjectionAdapter.to_projection(
            twin.model_copy(
                update={
                    "relations": [
                        r.model_copy(update={"weight": 1.0, "effective_weight": 1.0})
                        for r in twin.relations
                    ]
                }
            ),
            min_effective_weight=0.0,
        )

        arms = ("bm25_ripgrep", "twin_3_unweighted", "twin_20_unweighted", "twin_20_weighted_pruned")
        per_arm_ndcg: Dict[str, List[float]] = {a: [] for a in arms}
        per_arm_mrr: Dict[str, List[float]] = {a: [] for a in arms}
        per_arm_fpr: Dict[str, List[float]] = {a: [] for a in arms}

        for q in queries:
            lex = _bm25_lexical_rank(twin, q.query, top_k=10)
            seeds = lex[:3]

            r_3 = [nid for nid, _ in score_structural_ppr(proj3, seeds, top_k=10, exclude_hubs=False)] if seeds else []
            r_20u = [nid for nid, _ in score_structural_ppr(proj20_unweighted, seeds, top_k=10, exclude_hubs=False)] if seeds else []
            r_20wp = [nid for nid, _ in score_structural_ppr(proj, seeds, top_k=10, exclude_hubs=True)] if seeds else []

            arm_ranks = {
                "bm25_ripgrep": lex,
                "twin_3_unweighted": r_3,
                "twin_20_unweighted": r_20u,
                "twin_20_weighted_pruned": r_20wp,
            }
            rel_set = set(q.relevant_ids)
            for arm, ranked in arm_ranks.items():
                if q.is_distractor:
                    per_arm_fpr[arm].append(1.0 if ranked else 0.0)
                else:
                    per_arm_ndcg[arm].append(_ndcg_at_k(ranked, rel_set, k=10))
                    per_arm_mrr[arm].append(_mrr(ranked, rel_set))

        summary = {
            arm: {
                "mean_ndcg_at_10": round(sum(per_arm_ndcg[arm]) / max(1, len(per_arm_ndcg[arm])), 6),
                "mean_mrr": round(sum(per_arm_mrr[arm]) / max(1, len(per_arm_mrr[arm])), 6),
                "distractor_fpr_at_10": round(sum(per_arm_fpr[arm]) / max(1, len(per_arm_fpr[arm])), 6),
            }
            for arm in arms
        }
        ci_vs_bm25 = _paired_bootstrap_ci(per_arm_ndcg["bm25_ripgrep"], per_arm_ndcg["twin_20_weighted_pruned"])
        ci_vs_unweighted = _paired_bootstrap_ci(per_arm_ndcg["twin_20_unweighted"], per_arm_ndcg["twin_20_weighted_pruned"])
        return {
            "profile": profile,
            "arms": summary,
            "bootstrap_95ci_ndcg_wp_vs_bm25": ci_vs_bm25,
            "bootstrap_95ci_ndcg_wp_vs_unweighted": ci_vs_unweighted,
            "promotion_gate_passed": (
                summary["twin_20_weighted_pruned"]["mean_ndcg_at_10"] >= summary["twin_20_unweighted"]["mean_ndcg_at_10"]
                and summary["twin_20_weighted_pruned"]["distractor_fpr_at_10"] <= summary["bm25_ripgrep"]["distractor_fpr_at_10"] + 0.02
            ),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="ProjectDigitalTwin 4-arm ablation benchmark")
    parser.add_argument("--profile", choices=("ci", "full"), default="ci")
    args = parser.parse_args()
    print(json.dumps(run_ablation(args.profile), indent=2))


if __name__ == "__main__":
    main()
