"""Skill outcome telemetry and read-only hygiene auditing."""

from __future__ import annotations

import re
import sqlite3
import uuid
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from uniskill.learning_models import (
    _detect_conflict,
    _utc_iso,
    ensure_learning_proposal_schema,
)


class SkillOutcomeType(StrEnum):
    HELPFUL_PREVENTED_BUG = "HELPFUL_PREVENTED_BUG"
    APPLIED_CLEAN = "APPLIED_CLEAN"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    REGRESSED = "REGRESSED"


def record_skill_outcome(
    db_path: Path,
    *,
    skill_id: str,
    outcome: SkillOutcomeType | str,
    source_check: str = "manual",
    proposal_id: Optional[str] = None,
    detail: str = "",
) -> str:
    """Record empirical outcome telemetry for a skill or promoted rule in `.unigov/state.db`."""
    resolved_outcome = SkillOutcomeType(outcome) if not isinstance(outcome, SkillOutcomeType) else outcome
    telemetry_id = f"tel-{uuid.uuid4().hex[:12]}"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=10000")
        ensure_learning_proposal_schema(conn)
        conn.execute(
            """
            INSERT INTO skill_outcome_telemetry (
                telemetry_id, skill_id, proposal_id, outcome, source_check, detail, recorded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                telemetry_id,
                skill_id.strip(),
                proposal_id,
                resolved_outcome.value,
                source_check.strip() or "manual",
                detail[:500],
                _utc_iso(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return telemetry_id


def compute_skill_effectiveness(
    db_path: Path,
    skill_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute empirical helpfulness scores and demotion recommendations from outcome telemetry."""
    if not db_path.exists():
        return {"skills": [], "demotion_candidates": []}
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        ensure_learning_proposal_schema(conn)
        if skill_id:
            rows = conn.execute(
                "SELECT skill_id, outcome FROM skill_outcome_telemetry WHERE skill_id = ?",
                (skill_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT skill_id, outcome FROM skill_outcome_telemetry"
            ).fetchall()
    finally:
        conn.close()

    buckets: Dict[str, Dict[str, int]] = {}
    for row in rows:
        sid = str(row["skill_id"])
        out = str(row["outcome"])
        b = buckets.setdefault(sid, {"helpful": 0, "negative": 0, "total": 0})
        b["total"] += 1
        if out in (SkillOutcomeType.HELPFUL_PREVENTED_BUG.value, SkillOutcomeType.APPLIED_CLEAN.value):
            b["helpful"] += 1
        elif out in (SkillOutcomeType.FALSE_POSITIVE.value, SkillOutcomeType.REGRESSED.value):
            b["negative"] += 1

    summaries: List[Dict[str, Any]] = []
    demotion_candidates: List[str] = []
    for sid in sorted(buckets):
        b = buckets[sid]
        score = round(b["helpful"] / float(b["total"]), 3) if b["total"] > 0 else 0.0
        demote = b["total"] >= 5 and b["negative"] > b["helpful"]
        if demote:
            demotion_candidates.append(sid)
        summaries.append({
            "skill_id": sid,
            "helpful_count": b["helpful"],
            "negative_count": b["negative"],
            "total_events": b["total"],
            "helpfulness_score": score,
            "demotion_recommended": demote,
        })
    return {"skills": summaries, "demotion_candidates": demotion_candidates}


def _tokenize_skill_text(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9_]{3,}", text.lower())}


def _has_directive_conflict(txt_a: str, txt_b: str) -> bool:
    lines_a = [ln.strip() for ln in txt_a.splitlines() if len(ln.strip()) >= 12]
    lines_b = [ln.strip() for ln in txt_b.splitlines() if len(ln.strip()) >= 12]
    for la in lines_a:
        for lb in lines_b:
            if _detect_conflict(la, lb):
                return True
    return False


def audit_skill_hygiene(
    skills_root: Path,
    *,
    db_path: Optional[Path] = None,
    stale_days: int = 90,
) -> Dict[str, Any]:
    """Read-only hygiene audit detecting near-duplicate, conflicting, and stale skills."""
    root = Path(skills_root)
    if not root.exists():
        return {"scanned_skills": 0, "duplicate_pairs": [], "conflict_pairs": [], "stale_skills": []}

    entries: List[Tuple[str, str, set[str], float]] = []
    broken_symlinks: List[str] = []
    for skill_dir in sorted(root.iterdir()):
        if skill_dir.is_symlink() and not skill_dir.exists():
            broken_symlinks.append(skill_dir.name)
            continue
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if skill_md.is_symlink() and not skill_md.exists():
            broken_symlinks.append(skill_dir.name)
            continue
        if not skill_md.exists():
            continue
        try:
            text = skill_md.read_text(encoding="utf-8", errors="ignore")
            mtime = skill_md.stat().st_mtime
        except OSError:
            broken_symlinks.append(skill_dir.name)
            continue
        tokens = _tokenize_skill_text(text[:4000])
        entries.append((skill_dir.name, text[:4000], tokens, mtime))

    duplicate_pairs: List[Dict[str, Any]] = []
    conflict_pairs: List[Dict[str, Any]] = []
    for idx, (sid_a, txt_a, tok_a, _) in enumerate(entries):
        for sid_b, txt_b, tok_b, _ in entries[idx + 1 :]:
            sim = 0.0
            if tok_a and tok_b:
                union_len = len(tok_a | tok_b)
                sim = len(tok_a & tok_b) / float(union_len) if union_len else 0.0
                if sim >= 0.85:
                    duplicate_pairs.append({"skill_a": sid_a, "skill_b": sid_b, "similarity": round(sim, 3)})
            if sim >= 0.35 and _has_directive_conflict(txt_a[:1200], txt_b[:1200]):
                conflict_pairs.append({"skill_a": sid_a, "skill_b": sid_b})

    eff_map: Dict[str, int] = {}
    if db_path is not None and db_path.exists():
        eff = compute_skill_effectiveness(db_path)
        eff_map = {item["skill_id"]: int(item["total_events"]) for item in eff["skills"]}

    cutoff_epoch = datetime.now(timezone.utc).timestamp() - (stale_days * 86400)
    stale_skills = [
        sid for sid, _, _, mtime in entries if mtime < cutoff_epoch and eff_map.get(sid, 0) == 0
    ]

    return {
        "scanned_skills": len(entries),
        "duplicate_pairs": duplicate_pairs,
        "conflict_pairs": conflict_pairs,
        "stale_skills": stale_skills,
        "broken_symlinks": broken_symlinks,
    }
