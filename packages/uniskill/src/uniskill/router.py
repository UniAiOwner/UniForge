"""Intent-Driven Semantic Skill Router.

Matches a task description, user prompt, or UniGov task against all 217 skills
to find the exact surgical skills required, bypassing context budget limits.
"""

import re
from pathlib import Path
from typing import Dict, List, Any, Tuple

from uniskill.registry import list_skills, DEFAULT_DB_PATH


STOP_WORDS = {
    "a", "an", "the", "and", "or", "in", "on", "at", "to", "for", "with",
    "by", "is", "are", "was", "were", "be", "been", "have", "has", "had",
    "do", "does", "did", "can", "could", "should", "would", "will", "i",
    "you", "we", "they", "it", "this", "that", "these", "those", "of", "from"
}


def tokenize(text: str) -> List[str]:
    """Extracts alphanumeric word tokens in lowercase, including subwords split by hyphens."""
    raw_words = re.findall(r"[a-z0-9_\-]+", text.lower())
    tokens = set()
    for w in raw_words:
        if len(w) > 2 and w not in STOP_WORDS:
            tokens.add(w)
        # Add hyphen-split subwords
        if "-" in w:
            for sub in w.split("-"):
                if len(sub) > 2 and sub not in STOP_WORDS:
                    tokens.add(sub)
    return list(tokens)


def route_skills_for_task(
    task_description: str,
    top_k: int = 3,
    db_path: Path = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    """Analyzes task description and returns the top_k most relevant skills.
    Each result contains:
    - skill_name
    - category
    - score (0.0 to 100.0%)
    - file_path
    - direct reading directive for Antigravity
    """
    task_tokens = set(tokenize(task_description))
    if not task_tokens:
        return []

    skills = list_skills(db_path=db_path)
    scored_skills: List[Tuple[float, Dict[str, Any]]] = []

    for s in skills:
        score = 0.0
        name = s["name"]
        desc = s["description"]
        category = s["category"]

        name_tokens = set(tokenize(name))
        desc_tokens = set(tokenize(desc))
        cat_tokens = set(tokenize(category))

        # 1. Exact Name / Slug Match (Highest weight: 50 pts)
        name_intersection = task_tokens.intersection(name_tokens)
        if name_intersection:
            score += len(name_intersection) * 25.0

        # 2. Description Match (Medium weight: 30 pts)
        desc_intersection = task_tokens.intersection(desc_tokens)
        if desc_intersection:
            score += min(len(desc_intersection) * 10.0, 30.0)

        # 3. Category Match (Contextual weight: 20 pts)
        cat_intersection = task_tokens.intersection(cat_tokens)
        if cat_intersection:
            score += 15.0

        # Check for multi-word phrase matching
        task_lower = task_description.lower()
        if name.replace("-", " ") in task_lower or name in task_lower:
            score += 40.0

        if score > 0.0:
            normalized_score = min(score, 100.0)
            scored_skills.append((normalized_score, s))

    # Sort descending by score
    scored_skills.sort(key=lambda x: x[0], reverse=True)

    results = []
    for sc, s in scored_skills[:top_k]:
        skill_path = Path(s["file_path"])
        scripts_dir = skill_path.parent / "scripts"
        available_scripts = [f.name for f in scripts_dir.iterdir() if f.is_file()] if scripts_dir.exists() else []

        results.append({
            "skill_name": s["name"],
            "category": s["category"],
            "relevance_score": round(sc, 1),
            "file_path": str(skill_path),
            "reading_directive": f"read_file Path='{skill_path}'",
            "available_scripts": available_scripts,
        })

    return results


def _try_load_fresh_og_skill_candidates(
    skill_path: Path,
    *,
    relevance_score: float,
    lazy_load: bool,
) -> Any:
    """Load derived sibling `.og` skill candidates when fresh (`source_sha256` matches)."""
    og_path = skill_path.with_suffix(".og")
    if not og_path.exists() or not skill_path.exists():
        return None
    try:
        from unimemory.objectgraph import compute_sha256, parse_og_file
        from uniskill.objectgraph_skill_adapter import build_og_skill_candidates

        og_doc = parse_og_file(og_path, strict=False, verify_hashes=False)
        expected_sha = compute_sha256(skill_path.read_text(encoding="utf-8"))
        if not og_doc.meta.source_sha256 or og_doc.meta.source_sha256 != expected_sha:
            return None

        og_cands = build_og_skill_candidates(
            og_path,
            trusted_skill_roots=(og_path.parent.resolve(),),
            lazy_load=lazy_load,
            verify_hashes=True,
        )
        if not og_cands:
            return None
        return [
            cand.model_copy(update={"relevance_score": max(0.01, relevance_score)})
            for cand in og_cands
        ]
    except Exception:
        return None


def build_progressive_skill_candidates(
    task_description: str,
    *,
    top_k: int = 3,
    db_path: Path = DEFAULT_DB_PATH,
    lazy_load: bool = True,
) -> List[Any]:
    """Build lazy-loaded Stage 4 ContextCandidate objects from routed skills."""
    from unimemory.context_contracts import (
        ContextCandidate,
        ContextCategory,
        ContextProvenance,
        EpistemicKind,
        LoadingStage,
    )

    routed = route_skills_for_task(task_description, top_k=top_k, db_path=db_path)
    candidates: List[ContextCandidate] = []
    for item in routed:
        skill_name = item["skill_name"]
        skill_path = item["file_path"]
        score = float(item["relevance_score"]) / 100.0
        p = Path(skill_path)

        og_cands = _try_load_fresh_og_skill_candidates(
            p,
            relevance_score=score,
            lazy_load=lazy_load,
        )
        if og_cands is not None:
            candidates.extend(og_cands)
            continue

        if lazy_load:
            content = (
                f"Skill: {skill_name} (category={item['category']}, "
                f"scripts={item['available_scripts']}, pointer={skill_path})"
            )
        else:
            content = p.read_text(encoding="utf-8") if p.exists() else f"Skill: {skill_name}"
        candidates.append(
            ContextCandidate(
                item_id=f"skill:{skill_name}",
                category=ContextCategory.LAZY_SCHEMA,
                stage=LoadingStage.STAGE_4_LAZY_SCHEMA,
                content=content,
                priority=40,
                relevance_score=max(0.01, score),
                file_path=skill_path,
                lazy_loader_ref=skill_path if lazy_load else None,
                provenance=ContextProvenance(
                    source_type="uniskill_router",
                    source_id=skill_name,
                    source_ref=skill_path,
                    retrieval_method="route_skills_for_task",
                    selection_reason=f"Matched task intent with score {item['relevance_score']}%",
                    epistemic_kind=EpistemicKind.OBSERVATION,
                ),
            )
        )
    return candidates
