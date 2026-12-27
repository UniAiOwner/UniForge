"""Approved Plan & Dev-Log Invariant Distiller with BM25 + RRF (k=60) Retrieval.

Parses ``PLANNING/**/*.md`` and ``dev_logs.txt`` into structured
``DistilledLesson`` records, deduplicates per-lesson by ``lesson_sha256``
(never whole-file hashes), applies temporal supersession, validates
``verification_cmd`` against a strict allowlist, and ranks rules against
target code/queries using BM25 + Reciprocal Rank Fusion (k=60).
"""

from __future__ import annotations

import hashlib
import math
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, Field

from uniskill.learning_lifecycle import (
    EpisodeObservationRef,
    LearningClassification,
    LearningLifecycleError,
    LearningProposalLedger,
)

_SKIP_STATUSES = frozenset({"DEPRECATED", "REJECTED", "SUPERSEDED"})
_ALLOWED_CMD_PREFIXES = (
    "pytest",
    "uv run pytest",
    "python -m pytest",
    "python3 -m pytest",
    "ruff check",
    "uniforge ",
    "unigov ",
)
_FORBIDDEN_SHELL_META = re.compile(r"[;&|`$><\r\n]")
_RE_INVARIANT_ID = re.compile(r"\b((?:LAW|INV|ND-LOCK|IC|UF|WP)-[A-Z0-9_-]{1,24})\b")
_RE_DATE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_RE_STATUS = re.compile(r"\bStatus\s*[:=]\s*(ACTIVE|APPROVED|DEPRECATED|REJECTED|SUPERSEDED)\b", re.IGNORECASE)
_RE_VERIFY_CMD = re.compile(r"(?:Verification|Verify|Command)\s*[:=]\s*`?([^`\n]+)`?", re.IGNORECASE)


class DistilledLesson(BaseModel):
    """Structured engineering invariant distilled from approved plans or dev logs."""

    invariant_id: str
    trigger_condition: str
    required_action: str
    verification_cmd: str = ""
    source_path: str
    line_range: str
    lesson_sha256: str
    status: str = "ACTIVE"
    revision_date: str = "1970-01-01"
    keywords: List[str] = Field(default_factory=list)


def validate_verification_cmd(cmd: str) -> str:
    """Allowlist verification commands and reject shell metacharacters / injections."""
    cleaned = " ".join(cmd.strip().split())
    if not cleaned:
        return ""
    if _FORBIDDEN_SHELL_META.search(cleaned):
        return ""
    lowered = cleaned.lower()
    if any(lowered == p.strip() or lowered.startswith(p) for p in _ALLOWED_CMD_PREFIXES):
        return cleaned
    return ""


def _tokenize(text: str) -> List[str]:
    return [tok for tok in re.findall(r"[a-z0-9_]{2,}", text.lower())]


def _ensure_plan_lessons_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS plan_lessons (
            lesson_sha256 TEXT PRIMARY KEY,
            invariant_id TEXT NOT NULL,
            trigger_condition TEXT NOT NULL,
            required_action TEXT NOT NULL,
            verification_cmd TEXT NOT NULL,
            source_path TEXT NOT NULL,
            line_range TEXT NOT NULL,
            status TEXT NOT NULL,
            revision_date TEXT NOT NULL,
            keywords_json TEXT NOT NULL
        )
        """
    )


def _split_markdown_blocks(content: str) -> List[Tuple[int, int, str]]:
    """Split markdown/dev_logs into logical sections with 1-based (start, end, text)."""
    lines = content.splitlines()
    if not lines:
        return []
    blocks: List[Tuple[int, int, str]] = []
    cur_start = 1
    cur_lines: List[str] = []
    for idx, line in enumerate(lines, start=1):
        if line.startswith("#") and cur_lines:
            blocks.append((cur_start, idx - 1, "\n".join(cur_lines)))
            cur_start = idx
            cur_lines = [line]
        else:
            cur_lines.append(line)
    if cur_lines:
        blocks.append((cur_start, len(lines), "\n".join(cur_lines)))
    return blocks


def _extract_lessons_from_file(path: Path, repo_root: Path) -> List[DistilledLesson]:
    try:
        content = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    rel_path = path.relative_to(repo_root).as_posix()
    file_date_match = _RE_DATE.search(content[:500])
    default_date = file_date_match.group(1) if file_date_match else "1970-01-01"

    lessons: List[DistilledLesson] = []
    for start_ln, end_ln, block in _split_markdown_blocks(content):
        stripped = block.strip()
        if len(stripped) < 24:
            continue
        status_match = _RE_STATUS.search(stripped)
        status = status_match.group(1).upper() if status_match else "ACTIVE"
        if status in _SKIP_STATUSES:
            continue

        # Extract actionable bullets or imperative directives
        action_lines = [
            ln.lstrip("-*0123456789. ").strip()
            for ln in stripped.splitlines()
            if any(
                kw in ln.lower()
                for kw in ("must", "never", "fail-closed", "require", "invariant", "verify", "lock", "enforce", "always")
            )
        ]
        if not action_lines:
            continue

        heading = stripped.splitlines()[0].lstrip("# ").strip()
        inv_match = _RE_INVARIANT_ID.search(stripped)
        date_match = _RE_DATE.search(stripped)
        rev_date = date_match.group(1) if date_match else default_date
        verify_match = _RE_VERIFY_CMD.search(stripped)
        raw_cmd = verify_match.group(1) if verify_match else ""
        safe_cmd = validate_verification_cmd(raw_cmd)

        for offset, action in enumerate(action_lines[:6]):
            if len(action) < 16:
                continue
            inv_id_match = _RE_INVARIANT_ID.search(action) or inv_match
            norm_action = " ".join(action.split())
            lesson_sha = hashlib.sha256(f"{rel_path}:{norm_action}".encode("utf-8")).hexdigest()
            inv_id = inv_id_match.group(1) if inv_id_match else f"INV-PLAN-{lesson_sha[:8].upper()}"
            lessons.append(
                DistilledLesson(
                    invariant_id=inv_id,
                    trigger_condition=heading[:180] or rel_path,
                    required_action=norm_action[:400],
                    verification_cmd=safe_cmd,
                    source_path=rel_path,
                    line_range=f"L{start_ln}-L{end_ln}",
                    lesson_sha256=lesson_sha,
                    status=status,
                    revision_date=rev_date,
                    keywords=sorted(set(_tokenize(f"{heading} {norm_action}")))[:20],
                )
            )
    return lessons


def apply_temporal_supersession(lessons: Sequence[DistilledLesson]) -> List[DistilledLesson]:
    """Ensure newer revision_date / source entries supersede older conflicting invariant_ids."""
    latest_by_inv: Dict[str, DistilledLesson] = {}
    for lesson in lessons:
        prev = latest_by_inv.get(lesson.invariant_id)
        if prev is None or (lesson.revision_date, lesson.source_path, lesson.line_range) >= (
            prev.revision_date,
            prev.source_path,
            prev.line_range,
        ):
            latest_by_inv[lesson.invariant_id] = lesson

    result: List[DistilledLesson] = []
    for lesson in lessons:
        winner = latest_by_inv[lesson.invariant_id]
        if winner.lesson_sha256 != lesson.lesson_sha256:
            result.append(lesson.model_copy(update={"status": "SUPERSEDED"}))
        else:
            result.append(lesson)
    return result


def rank_lessons_bm25_rrf(
    query: str,
    lessons: Sequence[DistilledLesson],
    *,
    twin_entities: Sequence[str] = (),
    k_rrf: int = 60,
    top_k: int = 10,
) -> List[Tuple[DistilledLesson, float]]:
    """Rank active lessons against query + ProjectDigitalTwin entities via BM25 + RRF (k=60)."""
    active = [ls for ls in lessons if ls.status not in _SKIP_STATUSES]
    if not active:
        return []

    docs = [_tokenize(f"{ls.invariant_id} {ls.trigger_condition} {ls.required_action} {ls.source_path}") for ls in active]
    n_docs = len(docs)
    avgdl = sum(len(d) for d in docs) / float(max(1, n_docs))
    df: Counter[str] = Counter()
    for d in docs:
        for tok in set(d):
            df[tok] += 1

    def _bm25_scores(q_tokens: List[str], k1: float = 1.5, b: float = 0.75) -> List[float]:
        scores: List[float] = []
        for d in docs:
            tf = Counter(d)
            dl = len(d)
            s = 0.0
            for qt in q_tokens:
                if qt not in tf:
                    continue
                idf = math.log(1.0 + (n_docs - df[qt] + 0.5) / (df[qt] + 0.5))
                freq = tf[qt]
                denom = freq + k1 * (1.0 - b + b * (dl / max(1.0, avgdl)))
                s += idf * (freq * (k1 + 1.0)) / max(1e-9, denom)
            scores.append(s)
        return scores

    q_tokens = _tokenize(query)
    bm25_query = _bm25_scores(q_tokens)
    twin_tokens = _tokenize(" ".join(twin_entities)) if twin_entities else q_tokens
    bm25_twin = _bm25_scores(twin_tokens)

    rank_q = {idx: r for r, (idx, _) in enumerate(sorted(enumerate(bm25_query), key=lambda x: -x[1]), start=1)}
    rank_t = {idx: r for r, (idx, _) in enumerate(sorted(enumerate(bm25_twin), key=lambda x: -x[1]), start=1)}

    fused: List[Tuple[DistilledLesson, float]] = []
    for idx, ls in enumerate(active):
        rrf_score = (1.0 / (k_rrf + rank_q[idx])) + (1.0 / (k_rrf + rank_t[idx]))
        # Prefer entries with non-zero lexical overlap
        if bm25_query[idx] > 0 or bm25_twin[idx] > 0:
            fused.append((ls, round(rrf_score, 6)))
    fused.sort(key=lambda pair: -pair[1])
    return fused[:top_k]


def learn_from_plans_and_logs(
    repo_root: Path,
    *,
    db_path: Optional[Path] = None,
    skill_id: str = "uniforge",
    queue_proposals: bool = True,
) -> Dict[str, Any]:
    """Scan PLANNING/**/*.md + dev_logs.txt, deduplicate per lesson_sha256, and persist."""
    root = Path(repo_root).resolve()
    state_db = Path(db_path) if db_path else (root / ".unigov" / "state.db")
    state_db.parent.mkdir(parents=True, exist_ok=True)

    sources: List[Path] = []
    planning_dir = root / "PLANNING"
    if planning_dir.exists():
        sources.extend(sorted(planning_dir.rglob("*.md")))
    dev_log = root / "dev_logs.txt"
    if dev_log.exists():
        sources.append(dev_log)

    raw_lessons: List[DistilledLesson] = []
    for src in sources:
        raw_lessons.extend(_extract_lessons_from_file(src, root))

    lessons = apply_temporal_supersession(raw_lessons)

    conn = sqlite3.connect(str(state_db), timeout=30.0)
    conn.row_factory = sqlite3.Row
    new_lessons: List[DistilledLesson] = []
    superseded_count = 0
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        _ensure_plan_lessons_schema(conn)
        existing_shas = {
            str(r["lesson_sha256"])
            for r in conn.execute("SELECT lesson_sha256 FROM plan_lessons").fetchall()
        }
        import json as _json

        for ls in lessons:
            if ls.status == "SUPERSEDED":
                superseded_count += 1
            if ls.lesson_sha256 not in existing_shas:
                new_lessons.append(ls)
                existing_shas.add(ls.lesson_sha256)
            conn.execute(
                """
                INSERT INTO plan_lessons (
                    lesson_sha256, invariant_id, trigger_condition, required_action,
                    verification_cmd, source_path, line_range, status, revision_date, keywords_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(lesson_sha256) DO UPDATE SET
                    status = excluded.status,
                    revision_date = excluded.revision_date
                """,
                (
                    ls.lesson_sha256,
                    ls.invariant_id,
                    ls.trigger_condition,
                    ls.required_action,
                    ls.verification_cmd,
                    ls.source_path,
                    ls.line_range,
                    ls.status,
                    ls.revision_date,
                    _json.dumps(ls.keywords),
                ),
            )
        conn.commit()
    finally:
        conn.close()

    queued_ids: List[str] = []
    if queue_proposals and new_lessons:
        ledger = LearningProposalLedger(state_db)
        for ls in new_lessons:
            if ls.status in _SKIP_STATUSES:
                continue
            obs = [
                EpisodeObservationRef(
                    episode_id=f"plan-{ls.lesson_sha256[:12]}",
                    source_component="uniforge.learn_capture",
                    error_category="PLAN_INVARIANT",
                    failure_signature=ls.invariant_id,
                )
            ]
            body = (
                f"### Plan Invariant {ls.invariant_id} ({ls.source_path} {ls.line_range})\n"
                f"- Trigger: {ls.trigger_condition}\n"
                f"- Required Action: {ls.required_action}\n"
            )
            try:
                prop = ledger.create_proposal(
                    skill_id=skill_id,
                    baseline_version="1.0.0",
                    target_version="1.0.1-proposed",
                    candidate_lesson=body,
                    source_component="uniforge.learn_capture",
                    observations=obs,
                    requested_classification=LearningClassification.CANDIDATE_LESSON,
                )
                queued_ids.append(prop.proposal_id)
            except LearningLifecycleError:
                pass

    return {
        "repo_root": str(root),
        "state_db": str(state_db),
        "scanned_files": len(sources),
        "total_lessons_extracted": len(lessons),
        "new_lessons_count": len(new_lessons),
        "superseded_count": superseded_count,
        "queued_proposal_ids": queued_ids,
        "lessons": [ls.model_dump() for ls in new_lessons],
    }
