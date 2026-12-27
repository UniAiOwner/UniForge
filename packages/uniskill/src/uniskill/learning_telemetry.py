"""Skill outcome telemetry and read-only hygiene auditing."""

from __future__ import annotations

import math
import random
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


def wilson_lower_bound(wins: int, total: int, z: float = 1.96) -> float:
    """Compute Wilson Score 95% confidence interval lower bound."""
    if total <= 0:
        return 0.0
    p_hat = wins / float(total)
    z2 = z * z
    denom = 1.0 + z2 / float(total)
    center = p_hat + z2 / (2.0 * float(total))
    margin = z * math.sqrt((p_hat * (1.0 - p_hat) + z2 / (4.0 * float(total))) / float(total))
    return round(max(0.0, (center - margin) / denom), 6)


def _ensure_quarantine_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS skill_quarantine_state (
            skill_id TEXT PRIMARY KEY,
            quarantined INTEGER NOT NULL DEFAULT 0,
            wilson_lb REAL NOT NULL,
            wins INTEGER NOT NULL,
            failures INTEGER NOT NULL,
            total_events INTEGER NOT NULL,
            reason TEXT,
            updated_at TEXT NOT NULL
        )
        """
    )


def compute_skill_effectiveness(
    db_path: Path,
    skill_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute Beta-Bernoulli MAB, UCB1, Wilson 95% LB, and auto-quarantine state."""
    if not db_path.exists():
        return {"skills": [], "demotion_candidates": [], "quarantined_skills": []}
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        ensure_learning_proposal_schema(conn)
        _ensure_quarantine_table(conn)
        if skill_id:
            rows = conn.execute(
                "SELECT skill_id, outcome FROM skill_outcome_telemetry WHERE skill_id = ?",
                (skill_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT skill_id, outcome FROM skill_outcome_telemetry"
            ).fetchall()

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

        total_trials_all = max(1, sum(b["total"] for b in buckets.values()))
        summaries: List[Dict[str, Any]] = []
        demotion_candidates: List[str] = []
        quarantined_skills: List[str] = []
        now_iso = _utc_iso()

        for sid in sorted(buckets):
            b = buckets[sid]
            wins = b["helpful"]
            failures = b["negative"]
            n_i = b["total"]
            score = round(wins / float(n_i), 3) if n_i > 0 else 0.0
            alpha_i = 1.0 + wins
            beta_i = 1.0 + failures
            posterior_mean = round(alpha_i / (alpha_i + beta_i), 6)
            ucb1 = round(
                (wins / float(n_i)) + math.sqrt((2.0 * math.log(max(2, total_trials_all))) / float(n_i)),
                6,
            ) if n_i > 0 else 1.0
            w_lb = wilson_lower_bound(wins, n_i)
            quarantined = n_i >= 5 and w_lb < 0.50
            demote = quarantined or (n_i >= 5 and failures > wins)
            if demote:
                demotion_candidates.append(sid)
            if quarantined:
                quarantined_skills.append(sid)
            conn.execute(
                """
                INSERT INTO skill_quarantine_state (
                    skill_id, quarantined, wilson_lb, wins, failures, total_events, reason, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(skill_id) DO UPDATE SET
                    quarantined = excluded.quarantined,
                    wilson_lb = excluded.wilson_lb,
                    wins = excluded.wins,
                    failures = excluded.failures,
                    total_events = excluded.total_events,
                    reason = excluded.reason,
                    updated_at = excluded.updated_at
                """,
                (
                    sid,
                    1 if quarantined else 0,
                    w_lb,
                    wins,
                    failures,
                    n_i,
                    f"Wilson 95% LB {w_lb:.4f} < 0.50 over {n_i} trials" if quarantined else "",
                    now_iso,
                ),
            )
            summaries.append({
                "skill_id": sid,
                "helpful_count": wins,
                "negative_count": failures,
                "total_events": n_i,
                "helpfulness_score": score,
                "alpha": alpha_i,
                "beta": beta_i,
                "posterior_mean": posterior_mean,
                "ucb1_score": ucb1,
                "wilson_lb_95": w_lb,
                "quarantined": quarantined,
                "demotion_recommended": demote,
            })
        conn.commit()
    finally:
        conn.close()
    return {
        "skills": summaries,
        "demotion_candidates": demotion_candidates,
        "quarantined_skills": quarantined_skills,
    }


def select_skill_arm(
    db_path: Path,
    candidate_skills: List[str],
    *,
    strategy: str = "thompson",
    seed: Optional[int] = None,
) -> Optional[str]:
    """Select best non-quarantined skill arm via Beta-Bernoulli Thompson Sampling or UCB1."""
    if not candidate_skills:
        return None
    eff = compute_skill_effectiveness(db_path) if db_path.exists() else {"skills": [], "quarantined_skills": []}
    by_id = {s["skill_id"]: s for s in eff["skills"]}
    quarantined = set(eff.get("quarantined_skills", []))
    eligible = [sid for sid in candidate_skills if sid not in quarantined]
    if not eligible:
        return None

    rng = random.Random(seed) if seed is not None else random.Random()
    best_sid = eligible[0]
    best_val = -1.0
    for sid in eligible:
        stats = by_id.get(sid)
        if stats is None:
            alpha, beta_val = 1.0, 1.0
            ucb = 1.0
        else:
            alpha = float(stats["alpha"])
            beta_val = float(stats["beta"])
            ucb = float(stats["ucb1_score"])
        val = ucb if strategy == "ucb1" else rng.betavariate(alpha, beta_val)
        if val > best_val:
            best_val = val
            best_sid = sid
    return best_sid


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
