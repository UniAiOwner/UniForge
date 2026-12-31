"""
UniMemory Prompt & Cognitive Episode Memory
===========================================
Pure UniMemory substrate for:
1. Streaming transcript.jsonl ingestion with <USER_REQUEST> extraction,
   subagent prompt separation, <10-word noise/approval folding, and
   multi-project / >30-min episode splitting.
2. Deterministic plan lifecycle classification (IMPLEMENTED / APPROVED /
   PROPOSED / SUPERSEDED) with negation guard and external evidence checks.
3. Strictly isolated memory_fts namespaces and weighted BM25 recall.

Zero imports from `uniforge` or `unigov`. Zero new FTS5 tables.
Zero import-time side effects.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator
from urllib.parse import unquote

from unimemory.db import (
    ConnectionMode,
    db_transaction,
    get_db_connection,
    run_migrations,
    upsert_fts_entry_fast,
)

# ---------------------------------------------------------------------------
# Strictly Isolated memory_fts Tier Namespaces
# ---------------------------------------------------------------------------

TIER_FOUNDER_PROMPT = "unimind_founder_prompt"
TIER_SUBAGENT_PROMPT = "unimind_subagent_prompt"
TIER_PLAN_NODE = "unimind_plan_node"
TIER_REJECTED_PIVOT = "unimind_rejected_pivot"
TIER_FOUNDER_DNA = "unimind_founder_dna"

ALL_UNIMIND_TIERS: tuple[str, ...] = (
    TIER_FOUNDER_PROMPT,
    TIER_SUBAGENT_PROMPT,
    TIER_PLAN_NODE,
    TIER_REJECTED_PIVOT,
    TIER_FOUNDER_DNA,
)

ROLE_TO_TIERS: dict[str, tuple[str, ...]] = {
    "founder": (TIER_FOUNDER_PROMPT,),
    "subagent": (TIER_SUBAGENT_PROMPT,),
    "plan": (TIER_PLAN_NODE,),
    "pivot": (TIER_REJECTED_PIVOT,),
    "dna": (TIER_FOUNDER_DNA,),
    "all": ALL_UNIMIND_TIERS,
}

# ---------------------------------------------------------------------------
# Lifecycle Weights
# ---------------------------------------------------------------------------

LIFECYCLE_WEIGHTS: dict[str, float] = {
    "IMPLEMENTED": 2.0,
    "DEV_LOGS": 1.8,
    "APPROVED": 1.4,
    "EPISODE": 1.0,
    "PROPOSED": 0.6,
    "SUPERSEDED": 0.2,
}

# ---------------------------------------------------------------------------
# Compiled Regexes (pure constants, zero I/O side effects)
# ---------------------------------------------------------------------------

_USER_REQUEST_RE = re.compile(r"<USER_REQUEST>(.*?)</USER_REQUEST>", re.DOTALL | re.IGNORECASE)
_STRIP_METADATA_RE = re.compile(
    r"<(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*?</(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>",
    re.DOTALL | re.IGNORECASE,
)
_PROJECT_PATH_RE = re.compile(
    r"/PROJECTS_MIGRATED/([A-Za-z0-9][A-Za-z0-9 _.-]*[A-Za-z0-9])(?=[/`\"'\n\r,;:)\]>]|\.(?:\s|$)|$)"
)
_DEVLOG_DATE_RE = re.compile(r"(?:Date:\s*|##\s*[^\n]*?)(\d{4}-\d{2}-\d{2})", re.IGNORECASE)

_SUBAGENT_TOOL_NAMES: frozenset[str] = frozenset(
    {
        "invoke_subagent",
        "agent",
        "task",
        "spawn_subagent",
        "delegate_task",
        "unicortex_a2a_delegate_task",
    }
)

_APPROVAL_RE = re.compile(r"\b(?:haan|approved|proceed|karo|banao|execute)\b", re.IGNORECASE)
_PIVOT_RE = re.compile(r"\b(?:idea|pivot|ek\s+kaam\s+kro|aisa\s+kr|switch)\b", re.IGNORECASE)
_NOISE_RE = re.compile(r"\b(?:resume|status|check|test\s+kro)\b", re.IGNORECASE)

_SLUG_SUFFIX_RE = re.compile(r"(?:_v\d+|_final|_draft|_plan)+$", re.IGNORECASE)
_VERSION_NUM_RE = re.compile(r"_v(\d+)", re.IGNORECASE)
_TASK_ID_RE = re.compile(r"\b(?:TASK|T|P|M)[-_]?\d+(?:\.\d+)*\b", re.IGNORECASE)

_APPROVED_WORD_RE = re.compile(r"\b(un)?approved\b", re.IGNORECASE)
_NEGATION_TOKEN_RE = re.compile(r"^(?:not|un|pending|reject\w*|never|no)$", re.IGNORECASE)
_WORD_TOKEN_RE = re.compile(r"[a-z0-9_]+", re.IGNORECASE)

_EPISODE_GAP_SECONDS = 30 * 60


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------


@dataclass
class SubagentPromptRecord:
    """Extracted AI-crafted subagent/swarm prompt from a tool call."""

    prompt_id: str
    prompt: str
    role: str = ""
    type_name: str = ""
    project_id: str = "GLOBAL"
    timestamp: str | None = None
    episode_id: str = ""


@dataclass
class TranscriptEpisode:
    """Coherent multi-turn Founder episode segmented by time gap & project."""

    episode_id: str
    project_id: str = "GLOBAL"
    founder_prompts: list[str] = field(default_factory=list)
    started_at: str | None = None
    ended_at: str | None = None
    approved_at: str | None = None
    ack_count: int = 0
    is_pivot: bool = False
    subagent_prompts: list[SubagentPromptRecord] = field(default_factory=list)

    @property
    def content_text(self) -> str:
        return "\n\n".join(self.founder_prompts)


@dataclass
class TranscriptStreamResult:
    """Result of streaming a transcript.jsonl file from a byte offset."""

    episodes: list[TranscriptEpisode]
    subagent_prompts: list[SubagentPromptRecord]
    skipped_lines: int
    total_lines: int
    end_offset: int


@dataclass
class PlanClassification:
    """Lifecycle classification for a single planning document."""

    doc_id: str
    file_path: Path
    slug: str
    normalized_slug: str
    lifecycle: str  # IMPLEMENTED | APPROVED | PROPOSED | SUPERSEDED
    title: str
    content_text: str
    version: int = 0
    superseded_by: str | None = None
    evidence: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PromptRecallItem:
    """Weighted BM25 recall result from memory_fts."""

    doc_id: str
    tier_name: str
    entity_key: str
    content_text: str
    project: str
    lifecycle: str
    weight: float
    bm25_score: float
    score: float


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------


def _stable_id(prefix: str, *parts: str) -> str:
    raw = "|".join(parts)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def _make_summary(text: str, max_len: int = 120) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 3] + "..."


def _content_sha256(entity_key: str, project: str, content_text: str) -> str:
    return hashlib.sha256(f"{entity_key}\0{project}\0{content_text}".encode("utf-8")).hexdigest()


def _parse_timestamp(raw_ts: Any) -> datetime | None:
    if raw_ts is None:
        return None
    if isinstance(raw_ts, (int, float)):
        try:
            return datetime.fromtimestamp(float(raw_ts), tz=timezone.utc)
        except (ValueError, OSError, OverflowError):
            return None
    if isinstance(raw_ts, str):
        text = raw_ts.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            return None
    return None


def _to_epoch_seconds(ts_val: Any = None, *, fallback: int | None = None) -> int:
    """Normalizes timestamps, ISO dates, or numeric values to UTC Unix epoch seconds."""
    if ts_val is not None:
        if isinstance(ts_val, datetime):
            dt = ts_val if ts_val.tzinfo is not None else ts_val.replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        dt = _parse_timestamp(ts_val)
        if dt is not None:
            return int(dt.timestamp())
    if fallback is not None:
        return int(fallback)
    return int(datetime.now(timezone.utc).timestamp())


def _extract_raw_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        chunks: list[str] = []
        for item in value:
            if isinstance(item, str):
                chunks.append(item)
            elif isinstance(item, dict):
                if isinstance(item.get("text"), str):
                    chunks.append(item["text"])
                elif isinstance(item.get("content"), str):
                    chunks.append(item["content"])
        return "\n".join(chunks)
    if isinstance(value, dict):
        for key in ("content", "text", "message", "prompt"):
            if key in value:
                extracted = _extract_raw_text(value[key])
                if extracted:
                    return extracted
    return ""


def _extract_user_request(raw_text: str) -> str:
    if not raw_text:
        return ""
    cleaned_full = _STRIP_METADATA_RE.sub("", raw_text).strip()
    matches = _USER_REQUEST_RE.findall(cleaned_full)
    if matches:
        parts = [_STRIP_METADATA_RE.sub("", m).strip() for m in matches]
        return "\n".join(p for p in parts if p)
    if cleaned_full.startswith("Created At:"):
        return ""
    return cleaned_full


def _classify_short_turn(text: str) -> str:
    """Classify <10 word turns into PIVOT, NOISE, APPROVAL, or CONTENT."""
    if _PIVOT_RE.search(text):
        return "PIVOT"
    if _NOISE_RE.search(text):
        return "NOISE"
    if _APPROVAL_RE.search(text):
        return "APPROVAL"
    return "CONTENT"


def _detect_project_from_obj(obj: Any) -> str | None:
    """Recursively scan strings in a JSON object for /PROJECTS_MIGRATED/<Project>/."""
    if isinstance(obj, str):
        decoded = unquote(obj) if "%" in obj else obj
        m = _PROJECT_PATH_RE.search(decoded)
        if m:
            proj = m.group(1).strip()
            return proj or None
        return None
    if isinstance(obj, dict):
        for val in obj.values():
            found = _detect_project_from_obj(val)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _detect_project_from_obj(item)
            if found:
                return found
    return None


def _extract_tool_calls(record: dict[str, Any]) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    for container in (record, record.get("message") if isinstance(record.get("message"), dict) else {}):
        tc = container.get("tool_calls")
        if isinstance(tc, list):
            calls.extend(item for item in tc if isinstance(item, dict))
        content = container.get("content")
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") in ("tool_use", "tool_call", "function_call"):
                    calls.append(block)
    return calls


def _parse_tool_args(call: dict[str, Any]) -> dict[str, Any]:
    for key in ("arguments", "input", "args", "parameters"):
        val = call.get(key)
        if isinstance(val, dict):
            return val
        if isinstance(val, str):
            try:
                parsed = json.loads(val)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
    fn = call.get("function")
    if isinstance(fn, dict):
        return _parse_tool_args(fn)
    return call


def _extract_subagent_from_call(
    call: dict[str, Any],
    timestamp: str | None,
    default_project: str,
) -> tuple[SubagentPromptRecord | None, str | None]:
    args = _parse_tool_args(call)
    detected_project = _detect_project_from_obj(args) or _detect_project_from_obj(call)

    fn = call.get("function")
    raw_name = str(
        call.get("name")
        or call.get("tool_name")
        or (fn.get("name") if isinstance(fn, dict) else None)
        or ""
    )
    tool_name = raw_name.strip().lower().rsplit(":", 1)[-1]
    if tool_name not in _SUBAGENT_TOOL_NAMES:
        return None, detected_project

    prompt = ""
    for k in ("Prompt", "prompt"):
        if isinstance(args.get(k), str) and args[k].strip():
            prompt = args[k].strip()
            break
    if not prompt:
        return None, detected_project

    role = ""
    for k in ("Role", "role"):
        if isinstance(args.get(k), str) and args[k].strip():
            role = args[k].strip()
            break

    type_name = ""
    for k in ("TypeName", "type_name", "subagent_type", "name"):
        if isinstance(args.get(k), str) and args[k].strip():
            type_name = args[k].strip()
            break
    if not type_name and isinstance(call.get("name"), str):
        type_name = call["name"].strip()

    proj = detected_project or default_project or "GLOBAL"
    pid = _stable_id("subagent", proj, role, type_name, prompt, timestamp or "")
    return (
        SubagentPromptRecord(
            prompt_id=pid,
            prompt=prompt,
            role=role,
            type_name=type_name,
            project_id=proj,
            timestamp=timestamp,
        ),
        detected_project,
    )


# ---------------------------------------------------------------------------
# 1. Streaming Transcript Ingestion
# ---------------------------------------------------------------------------


def stream_transcript_lines(
    lines: Iterable[str],
    source_name: str,
    start_offset: int = 0,
    allowed_projects: set[str] | None = None,
) -> TranscriptStreamResult:
    """
    Streams transcript JSONL lines in-memory using `source_name` for deterministic
    episode IDs, skipping malformed JSON lines, extracting <USER_REQUEST> and
    subagent tool_calls, folding <10-word turns, splitting on >30-min gaps or
    /PROJECTS_MIGRATED/<Project>/ changes, and optionally filtering by `allowed_projects`.
    """
    episodes: list[TranscriptEpisode] = []
    all_subagent_prompts: list[SubagentPromptRecord] = []
    skipped_lines = 0
    total_lines = 0
    bytes_seen = start_offset

    current_ep: TranscriptEpisode | None = None
    last_ts: datetime | None = None
    ep_counter = 0
    last_known_project: str | None = None
    raw_episodes: list[TranscriptEpisode] = []
    seen_projects: set[str] = set()

    def _new_episode(project_id: str, ts_str: str | None, is_pivot: bool = False) -> TranscriptEpisode:
        nonlocal ep_counter
        ep_counter += 1
        ep_id = _stable_id("ep", str(source_name), str(start_offset), str(ep_counter), project_id, ts_str or "")
        return TranscriptEpisode(
            episode_id=ep_id,
            project_id=project_id or "GLOBAL",
            started_at=ts_str,
            ended_at=ts_str,
            is_pivot=is_pivot,
        )

    def _close_current() -> None:
        nonlocal current_ep
        if current_ep is not None and (current_ep.founder_prompts or current_ep.subagent_prompts):
            if current_ep.project_id == "GLOBAL" and last_known_project:
                current_ep.project_id = last_known_project
            if current_ep.project_id != "GLOBAL":
                seen_projects.add(current_ep.project_id)
            raw_episodes.append(current_ep)
        current_ep = None

    for raw_line in lines:
        bytes_seen += len(raw_line.encode("utf-8", errors="replace"))
        line = raw_line.strip()
        if not line:
            continue
        total_lines += 1
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            skipped_lines += 1
            continue
        if not isinstance(record, dict):
            skipped_lines += 1
            continue

        raw_ts = record.get("timestamp") or record.get("created_at") or record.get("ts")
        ts_dt = _parse_timestamp(raw_ts)
        ts_str = str(raw_ts) if raw_ts is not None else None

        # Time-gap split (> 30 min)
        if current_ep is not None and ts_dt is not None and last_ts is not None:
            if (ts_dt - last_ts).total_seconds() > _EPISODE_GAP_SECONDS:
                _close_current()
                last_known_project = None

        if ts_dt is not None:
            last_ts = ts_dt

        source = str(record.get("source") or "").strip().upper()
        role = str(record.get("role") or record.get("type") or "").strip().lower()
        is_user = source in ("USER", "USER_EXPLICIT") or (
            not source and role in ("user", "human", "founder", "user_input")
        )

        if is_user:
            raw_text = _extract_raw_text(record)
            user_text = _extract_user_request(raw_text)
            if user_text:
                detected_proj = _detect_project_from_obj(user_text)
                if detected_proj:
                    last_known_project = detected_proj
                    seen_projects.add(detected_proj)
                if detected_proj and current_ep is not None:
                    if current_ep.project_id != "GLOBAL" and current_ep.project_id != detected_proj:
                        _close_current()

                words = user_text.split()
                if len(words) < 10:
                    turn_kind = _classify_short_turn(user_text)
                    if turn_kind == "APPROVAL" and current_ep is not None:
                        current_ep.approved_at = ts_str or datetime.now(timezone.utc).isoformat()
                        if ts_str:
                            current_ep.ended_at = ts_str
                        continue
                    if turn_kind == "NOISE" and current_ep is not None:
                        current_ep.ack_count += 1
                        if ts_str:
                            current_ep.ended_at = ts_str
                        continue
                    is_pivot = turn_kind == "PIVOT"
                else:
                    is_pivot = bool(_PIVOT_RE.search(user_text))

                if current_ep is None:
                    current_ep = _new_episode(
                        detected_proj or last_known_project or "GLOBAL", ts_str, is_pivot=is_pivot
                    )
                else:
                    if detected_proj and current_ep.project_id == "GLOBAL":
                        current_ep.project_id = detected_proj
                    if is_pivot:
                        current_ep.is_pivot = True
                    if ts_str:
                        current_ep.ended_at = ts_str
                current_ep.founder_prompts.append(user_text)

        # Extract tool_calls (subagent prompts & project path transitions)
        tool_calls = _extract_tool_calls(record)
        for call in tool_calls:
            active_proj = current_ep.project_id if current_ep is not None else (last_known_project or "GLOBAL")
            sub_rec, call_proj = _extract_subagent_from_call(call, ts_str, active_proj)
            if call_proj:
                last_known_project = call_proj
                seen_projects.add(call_proj)
                if current_ep is not None and current_ep.project_id != "GLOBAL" and current_ep.project_id != call_proj:
                    _close_current()
                    current_ep = _new_episode(call_proj, ts_str)
                elif current_ep is not None and current_ep.project_id == "GLOBAL":
                    current_ep.project_id = call_proj
                elif current_ep is None:
                    current_ep = _new_episode(call_proj, ts_str)

            if sub_rec is not None:
                if current_ep is None:
                    current_ep = _new_episode(sub_rec.project_id, ts_str)
                sub_rec.episode_id = current_ep.episode_id
                current_ep.subagent_prompts.append(sub_rec)

    _close_current()
    for ep in raw_episodes:
        if allowed_projects is None or ep.project_id in allowed_projects:
            if allowed_projects is not None:
                ep.subagent_prompts = [
                    s for s in ep.subagent_prompts if s.project_id in allowed_projects
                ]
                all_subagent_prompts = [
                    s for s in all_subagent_prompts if s.project_id in allowed_projects
                ]
            all_subagent_prompts.extend(ep.subagent_prompts)
            episodes.append(ep)
    return TranscriptStreamResult(
        episodes=episodes,
        subagent_prompts=all_subagent_prompts,
        skipped_lines=skipped_lines,
        total_lines=total_lines,
        end_offset=bytes_seen,
    )


def stream_transcript_episodes(
    transcript_path: Path,
    start_offset: int = 0,
    allowed_projects: set[str] | None = None,
) -> TranscriptStreamResult:
    """
    Streams transcript.jsonl line-by-line from `start_offset`, delegating parsing
    to `stream_transcript_lines` with `transcript_path.name`.
    """
    path = Path(transcript_path)
    if not path.exists():
        return TranscriptStreamResult(
            episodes=[],
            subagent_prompts=[],
            skipped_lines=0,
            total_lines=0,
            end_offset=start_offset,
        )

    with path.open("rb") as fh:
        if start_offset > 0:
            fh.seek(start_offset)

        def _iter_lines() -> Iterator[str]:
            while True:
                raw_bytes = fh.readline()
                if not raw_bytes:
                    break
                yield raw_bytes.decode("utf-8", errors="replace")

        result = stream_transcript_lines(
            _iter_lines(),
            source_name=path.name,
            start_offset=start_offset,
            allowed_projects=allowed_projects,
        )
        result.end_offset = fh.tell()
        return result


# ---------------------------------------------------------------------------
# 2. Deterministic Plan Lifecycle Classification
# ---------------------------------------------------------------------------


def normalize_plan_slug(stem: str) -> str:
    """Normalizes plan filenames by stripping _v\\d+, _final, _draft, _plan suffixes."""
    slug = stem.strip().lower().replace("-", "_").replace(" ", "_")
    while True:
        updated = _SLUG_SUFFIX_RE.sub("", slug).strip("_")
        if updated == slug:
            break
        slug = updated
    return slug or stem.strip().lower()


def _extract_version_rank(stem: str, mtime: float) -> tuple[int, int, float]:
    versions = [int(v) for v in _VERSION_NUM_RE.findall(stem)]
    ver = max(versions) if versions else 0
    lower = stem.lower()
    stage = 2 if "_final" in lower else (1 if "_plan" in lower else 0)
    return (ver, stage, mtime)


def _has_non_negated_approval(text: str) -> bool:
    """
    Returns True iff `approved` appears without a negation token
    (not|un|pending|reject*) within 3 tokens before `approved`.
    """
    for match in _APPROVED_WORD_RE.finditer(text):
        if match.group(1):  # "unapproved"
            continue
        prefix = text[: match.start()]
        prev_tokens = _WORD_TOKEN_RE.findall(prefix)[-3:]
        if any(_NEGATION_TOKEN_RE.match(tok) for tok in prev_tokens):
            continue
        return True
    return False


def _has_external_implementation_evidence(
    slug: str,
    normalized_slug: str,
    content_text: str,
    dev_logs_text: str,
    completed_task_ids: set[str],
    git_commits: str,
) -> list[str]:
    evidence: list[str] = []
    plan_task_ids = {t.upper() for t in _TASK_ID_RE.findall(content_text)}
    upper_completed = {t.upper() for t in completed_task_ids}
    matched_tasks = sorted(plan_task_ids & upper_completed)
    if matched_tasks:
        evidence.append(f"completed_tasks:{','.join(matched_tasks)}")

    if normalized_slug.upper() in upper_completed or slug.upper() in upper_completed:
        evidence.append(f"completed_slug:{normalized_slug}")

    slug_pattern = re.compile(rf"(?<![a-z0-9_]){re.escape(normalized_slug)}(?![a-z0-9_])", re.IGNORECASE)
    stem_pattern = re.compile(rf"(?<![a-z0-9_]){re.escape(slug)}(?![a-z0-9_])", re.IGNORECASE)

    if dev_logs_text and (slug_pattern.search(dev_logs_text) or stem_pattern.search(dev_logs_text)):
        evidence.append("dev_logs")

    if git_commits:
        if slug_pattern.search(git_commits) or stem_pattern.search(git_commits):
            evidence.append("git_commits")
        elif any(re.search(rf"\b{re.escape(tid)}\b", git_commits, re.IGNORECASE) for tid in plan_task_ids):
            evidence.append("git_commit_task_id")

    return evidence


def classify_plan_files(
    planning_dir: Path,
    dev_logs_text: str = "",
    completed_task_ids: set[str] | None = None,
    git_commits: str = "",
) -> list[PlanClassification]:
    """
    Classifies plan files in `planning_dir` into IMPLEMENTED, APPROVED, PROPOSED,
    or SUPERSEDED using normalized slugs and external evidence (never checklist prose alone).
    """
    root = Path(planning_dir)
    if not root.exists():
        return []

    completed = completed_task_ids or set()
    files = sorted(
        p for p in root.rglob("*")
        if p.is_file() and p.suffix.lower() in (".md", ".txt")
    )

    candidates: list[dict[str, Any]] = []
    for path in files:
        content = path.read_text(encoding="utf-8", errors="replace")
        stem = path.stem
        norm = normalize_plan_slug(stem)
        title = stem
        for line in content.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                title = stripped.lstrip("#").strip() or stem
                break
        mtime = path.stat().st_mtime
        rank = _extract_version_rank(stem, mtime)
        candidates.append(
            {
                "doc_id": _stable_id("plan", str(path.relative_to(root))),
                "file_path": path,
                "slug": stem,
                "normalized_slug": norm,
                "title": title,
                "content_text": content,
                "rank": rank,
            }
        )

    # Group by normalized_slug to detect superseded older duplicates
    by_slug: dict[str, list[dict[str, Any]]] = {}
    for item in candidates:
        by_slug.setdefault(item["normalized_slug"], []).append(item)

    results: list[PlanClassification] = []
    for norm_slug, group in sorted(by_slug.items()):
        group.sort(key=lambda x: (x["rank"][0], x["rank"][1], x["rank"][2], x["slug"]))
        newest = group[-1]
        for item in group:
            if item is not newest:
                results.append(
                    PlanClassification(
                        doc_id=item["doc_id"],
                        file_path=item["file_path"],
                        slug=item["slug"],
                        normalized_slug=norm_slug,
                        lifecycle="SUPERSEDED",
                        title=item["title"],
                        content_text=item["content_text"],
                        version=item["rank"][0],
                        superseded_by=newest["doc_id"],
                    )
                )
                continue

            evidence = _has_external_implementation_evidence(
                item["slug"],
                norm_slug,
                item["content_text"],
                dev_logs_text,
                completed,
                git_commits,
            )
            if evidence:
                lifecycle = "IMPLEMENTED"
            elif _has_non_negated_approval(item["content_text"]):
                lifecycle = "APPROVED"
            else:
                lifecycle = "PROPOSED"

            results.append(
                PlanClassification(
                    doc_id=item["doc_id"],
                    file_path=item["file_path"],
                    slug=item["slug"],
                    normalized_slug=norm_slug,
                    lifecycle=lifecycle,
                    title=item["title"],
                    content_text=item["content_text"],
                    version=item["rank"][0],
                    evidence=evidence,
                )
            )

    return results


# ---------------------------------------------------------------------------
# 3. PromptMemoryStore (memory_fts + optional semantic_triplets)
# ---------------------------------------------------------------------------


def _build_fts_query(query: str) -> str:
    tokens = [t for t in _WORD_TOKEN_RE.findall(query) if len(t) >= 2]
    if not tokens:
        return ""
    return " OR ".join(f'"{tok}"*' for tok in tokens)


def _encode_entity_key(lifecycle: str, key: str) -> str:
    clean_key = key.replace("|", "_").strip()
    return f"lifecycle:{lifecycle}|key:{clean_key}"


def _decode_lifecycle(entity_key: str, tier_name: str) -> str:
    if entity_key.startswith("lifecycle:"):
        head = entity_key.split("|", 1)[0]
        status = head.split(":", 1)[1].strip().upper()
        if status in LIFECYCLE_WEIGHTS:
            return status
    if tier_name == TIER_FOUNDER_PROMPT:
        return "EPISODE"
    return "EPISODE"


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type IN ('table', 'view') AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


class PromptMemoryStore:
    """
    Sovereign store for Founder prompts, subagent archetypes, plans,
    rejected pivots, and Founder DNA backed by `memory_fts`.
    """

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)

    def _open_rw(self) -> sqlite3.Connection:
        conn = get_db_connection(self.db_path, mode=ConnectionMode.READ_WRITE)
        run_migrations(conn)
        return conn

    def _open_ro(self) -> sqlite3.Connection:
        return get_db_connection(self.db_path, mode=ConnectionMode.READ_ONLY)

    @contextmanager
    def open_batch(self) -> Iterator[sqlite3.Connection]:
        """Opens a single RW connection, runs migrations once, and wraps writes in one db_transaction."""
        conn = self._open_rw()
        try:
            with db_transaction(conn):
                yield conn
        finally:
            conn.close()

    def ingest_episodes(
        self,
        episodes: list[TranscriptEpisode],
        subagent_prompts: list[SubagentPromptRecord] | None = None,
        allowed_projects: set[str] | None = None,
        *,
        conn: sqlite3.Connection | None = None,
        seq_start: int = 0,
    ) -> dict[str, int]:
        """Indexes Founder episodes and subagent prompts into strictly isolated tiers."""
        del seq_start  # seq_order is normalized to UTC Unix epoch seconds
        founder_count = 0
        subagent_count = 0
        seen_subagents: set[str] = set()
        now_epoch = int(datetime.now(timezone.utc).timestamp())

        def _run(active_conn: sqlite3.Connection) -> None:
            nonlocal founder_count, subagent_count
            for ep_idx, ep in enumerate(episodes):
                ep_proj = ep.project_id or "GLOBAL"
                ep_ts = ep.started_at or ep.ended_at or ""
                ep_seq = _to_epoch_seconds(ep_ts, fallback=now_epoch + ep_idx)

                if ep.founder_prompts and (allowed_projects is None or ep_proj in allowed_projects):
                    lifecycle = "APPROVED" if ep.approved_at else "EPISODE"
                    meta = (
                        f"[project={ep.project_id} ack_count={ep.ack_count} "
                        f"approved_at={ep.approved_at or 'none'} pivot={ep.is_pivot}]"
                    )
                    content = f"{meta}\n{ep.content_text}"
                    entity_key = _encode_entity_key(lifecycle, ep.episode_id)
                    upsert_fts_entry_fast(
                        active_conn,
                        ep.episode_id,
                        TIER_FOUNDER_PROMPT,
                        entity_key,
                        content,
                        ep_proj,
                        seq_order=ep_seq,
                        step_index=0,
                        created_at=ep_ts,
                        content_sha256=_content_sha256(entity_key, ep_proj, content),
                        summary=_make_summary(ep.content_text),
                    )
                    founder_count += 1

                for sub_idx, sub in enumerate(ep.subagent_prompts):
                    if sub.prompt_id in seen_subagents:
                        continue
                    sub_proj = sub.project_id or ep_proj
                    if allowed_projects is not None and sub_proj not in allowed_projects:
                        continue
                    seen_subagents.add(sub.prompt_id)
                    sub_content = f"[role={sub.role} type={sub.type_name}]\n{sub.prompt}"
                    sub_entity_key = _encode_entity_key("EPISODE", f"{sub.role}:{sub.type_name}")
                    upsert_fts_entry_fast(
                        active_conn,
                        sub.prompt_id,
                        TIER_SUBAGENT_PROMPT,
                        sub_entity_key,
                        sub_content,
                        sub_proj,
                        seq_order=ep_seq,
                        step_index=sub_idx + 1,
                        created_at=sub.timestamp or ep_ts,
                        content_sha256=_content_sha256(sub_entity_key, sub_proj, sub_content),
                        summary=_make_summary(sub.prompt),
                    )
                    subagent_count += 1

            for sub_idx, sub in enumerate(subagent_prompts or []):
                if sub.prompt_id in seen_subagents:
                    continue
                sub_proj = sub.project_id or "GLOBAL"
                if allowed_projects is not None and sub_proj not in allowed_projects:
                    continue
                seen_subagents.add(sub.prompt_id)
                sub_seq = _to_epoch_seconds(sub.timestamp, fallback=now_epoch + len(episodes) + sub_idx)
                sub_content = f"[role={sub.role} type={sub.type_name}]\n{sub.prompt}"
                sub_entity_key = _encode_entity_key("EPISODE", f"{sub.role}:{sub.type_name}")
                upsert_fts_entry_fast(
                    active_conn,
                    sub.prompt_id,
                    TIER_SUBAGENT_PROMPT,
                    sub_entity_key,
                    sub_content,
                    sub_proj,
                    seq_order=sub_seq,
                    step_index=0,
                    created_at=sub.timestamp or "",
                    content_sha256=_content_sha256(sub_entity_key, sub_proj, sub_content),
                    summary=_make_summary(sub.prompt),
                )
                subagent_count += 1

        if conn is not None:
            _run(conn)
        else:
            owned_conn = self._open_rw()
            try:
                with db_transaction(owned_conn):
                    _run(owned_conn)
            finally:
                owned_conn.close()

        return {"founder_episodes": founder_count, "subagent_prompts": subagent_count}

    def ingest_transcript_lines(
        self,
        lines: Iterable[str],
        source_name: str = "transcript.jsonl",
        *,
        project: str | None = None,
        allowed_projects: set[str] | None = None,
        start_offset: int = 0,
        conn: sqlite3.Connection | None = None,
        seq_start: int = 0,
        **kwargs: Any,
    ) -> TranscriptStreamResult:
        """Streams in-memory transcript JSONL lines and indexes extracted episodes & subagent prompts."""
        del project, kwargs  # allowed_projects remains explicit; project is accepted for caller parity
        result = stream_transcript_lines(
            lines,
            source_name=source_name,
            start_offset=start_offset,
            allowed_projects=allowed_projects,
        )
        self.ingest_episodes(
            result.episodes,
            result.subagent_prompts,
            allowed_projects=allowed_projects,
            conn=conn,
            seq_start=seq_start,
        )
        return result

    def ingest_transcript(
        self,
        transcript_path: Path,
        start_offset: int = 0,
        allowed_projects: set[str] | None = None,
        *,
        lines: Iterable[str] | None = None,
        source_name: str | None = None,
        project: str | None = None,
        conn: sqlite3.Connection | None = None,
        seq_start: int = 0,
    ) -> TranscriptStreamResult:
        """Streams a transcript.jsonl (or pre-redacted `lines`) and indexes extracted episodes & subagent prompts."""
        if lines is not None:
            return self.ingest_transcript_lines(
                lines,
                source_name=source_name or Path(transcript_path).name,
                project=project,
                start_offset=start_offset,
                allowed_projects=allowed_projects,
                conn=conn,
                seq_start=seq_start,
            )
        result = stream_transcript_episodes(
            transcript_path,
            start_offset=start_offset,
            allowed_projects=allowed_projects,
        )
        self.ingest_episodes(
            result.episodes,
            result.subagent_prompts,
            allowed_projects=allowed_projects,
            conn=conn,
            seq_start=seq_start,
        )
        return result

    def ingest_plans(
        self,
        planning_dir: Path,
        dev_logs_text: str = "",
        completed_task_ids: set[str] | None = None,
        git_commits: str = "",
        project: str = "GLOBAL",
        allowed_projects: set[str] | None = None,
        *,
        conn: sqlite3.Connection | None = None,
        seq_start: int = 0,
    ) -> list[PlanClassification]:
        """Classifies and indexes plan files into `unimind_plan_node`."""
        del seq_start  # seq_order is normalized to UTC Unix epoch seconds
        target_proj = project or "GLOBAL"
        if allowed_projects is not None and target_proj not in allowed_projects:
            return []
        plans = classify_plan_files(
            planning_dir,
            dev_logs_text=dev_logs_text,
            completed_task_ids=completed_task_ids,
            git_commits=git_commits,
        )
        now_epoch = int(datetime.now(timezone.utc).timestamp())

        def _run(active_conn: sqlite3.Connection) -> None:
            for idx, plan in enumerate(plans):
                try:
                    plan_seq = int(plan.file_path.stat().st_mtime) if plan.file_path.exists() else (now_epoch + idx)
                except OSError:
                    plan_seq = now_epoch + idx
                plan_ts = datetime.fromtimestamp(plan_seq, tz=timezone.utc).isoformat()
                entity_key = _encode_entity_key(plan.lifecycle, plan.normalized_slug)
                content = f"[{plan.lifecycle}] {plan.title}\n{plan.content_text}"
                upsert_fts_entry_fast(
                    active_conn,
                    plan.doc_id,
                    TIER_PLAN_NODE,
                    entity_key,
                    content,
                    target_proj,
                    seq_order=plan_seq,
                    step_index=idx,
                    created_at=plan_ts,
                    content_sha256=_content_sha256(entity_key, target_proj, content),
                    summary=_make_summary(f"[{plan.lifecycle}] {plan.title}"),
                )

        if conn is not None:
            _run(conn)
        else:
            owned_conn = self._open_rw()
            try:
                with db_transaction(owned_conn):
                    _run(owned_conn)
            finally:
                owned_conn.close()
        return plans

    def ingest_dev_logs(
        self,
        dev_logs_text: str,
        project: str = "GLOBAL",
        allowed_projects: set[str] | None = None,
        *,
        conn: sqlite3.Connection | None = None,
        seq_start: int = 0,
    ) -> int:
        """Indexes dev_logs.txt sections into `unimind_plan_node` with DEV_LOGS weight (1.8x)."""
        del seq_start  # seq_order is normalized to UTC Unix epoch seconds
        target_proj = project or "GLOBAL"
        if allowed_projects is not None and target_proj not in allowed_projects:
            return 0
        if not dev_logs_text.strip():
            return 0
        sections = [s.strip() for s in re.split(r"\n(?=##\s)", dev_logs_text) if s.strip()]
        count = 0
        now_epoch = int(datetime.now(timezone.utc).timestamp())

        def _run(active_conn: sqlite3.Connection) -> None:
            nonlocal count
            for idx, section in enumerate(sections):
                m = _DEVLOG_DATE_RE.search(section)
                date_str = m.group(1) if m else None
                sec_seq = _to_epoch_seconds(date_str, fallback=now_epoch + idx)
                sec_ts = date_str or datetime.fromtimestamp(sec_seq, tz=timezone.utc).isoformat()
                doc_id = _stable_id("devlog", target_proj, str(idx), section[:120])
                entity_key = _encode_entity_key("DEV_LOGS", f"devlog_{idx}")
                upsert_fts_entry_fast(
                    active_conn,
                    doc_id,
                    TIER_PLAN_NODE,
                    entity_key,
                    section,
                    target_proj,
                    seq_order=sec_seq,
                    step_index=idx,
                    created_at=sec_ts,
                    content_sha256=_content_sha256(entity_key, target_proj, section),
                    summary=_make_summary(section),
                )
                count += 1

        if conn is not None:
            _run(conn)
        else:
            owned_conn = self._open_rw()
            try:
                with db_transaction(owned_conn):
                    _run(owned_conn)
            finally:
                owned_conn.close()
        return count

    def upsert_semantic_dna(
        self,
        founder_dna: list[dict[str, Any] | str] | None = None,
        rejected_pivots: list[dict[str, Any] | str] | None = None,
        subagent_archetypes: list[dict[str, Any] | str] | None = None,
        project: str = "GLOBAL",
        allowed_projects: set[str] | None = None,
        *,
        conn: sqlite3.Connection | None = None,
        seq_start: int = 0,
    ) -> dict[str, int]:
        """
        Upserts Founder DNA, rejected pivots, and subagent archetypes storing
        `canonical_english_key` + `hinglish_signals` in `memory_fts` (and
        `semantic_triplets` if the table exists).
        """
        counts = {"founder_dna": 0, "rejected_pivots": 0, "subagent_archetypes": 0}

        def _normalize_item(item: dict[str, Any] | str, default_prefix: str) -> tuple[str, list[str], str, str]:
            if isinstance(item, str):
                key = _stable_id(default_prefix, item)
                return key, [], item, project
            canonical = str(
                item.get("canonical_english_key")
                or item.get("key")
                or item.get("title")
                or item.get("name")
                or _stable_id(default_prefix, json.dumps(item, sort_keys=True))
            ).strip()
            raw_signals = item.get("hinglish_signals") or []
            signals = [str(s).strip() for s in raw_signals if str(s).strip()] if isinstance(raw_signals, list) else [str(raw_signals)]
            body = str(
                item.get("description")
                or item.get("rationale")
                or item.get("prompt")
                or item.get("summary")
                or canonical
            ).strip()
            item_proj = str(item.get("project") or project or "GLOBAL")
            return canonical, signals, body, item_proj

        def _run(active_conn: sqlite3.Connection) -> None:
            has_triplets = _table_exists(active_conn, "semantic_triplets")
            now_epoch = int(datetime.now(timezone.utc).timestamp())
            offset = 0

            def _item_seq(item: dict[str, Any] | str) -> tuple[int, str]:
                nonlocal offset
                raw_ts = (
                    item.get("timestamp") or item.get("created_at") or item.get("date")
                    if isinstance(item, dict)
                    else None
                )
                epoch = _to_epoch_seconds(raw_ts, fallback=now_epoch + offset)
                offset += 1
                ts_str = str(raw_ts) if raw_ts is not None else datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()
                return epoch, ts_str

            for item in founder_dna or []:
                key, signals, body, item_proj = _normalize_item(item, "dna")
                if allowed_projects is not None and item_proj not in allowed_projects:
                    continue
                item_seq, item_ts = _item_seq(item)
                doc_id = _stable_id("dna", item_proj, key)
                sig_text = " ".join(signals)
                content = f"{key} | {sig_text} | {body}".strip(" |")
                entity_key = _encode_entity_key("APPROVED", key)
                upsert_fts_entry_fast(
                    active_conn,
                    doc_id,
                    TIER_FOUNDER_DNA,
                    entity_key,
                    content,
                    item_proj,
                    seq_order=item_seq,
                    step_index=offset,
                    created_at=item_ts,
                    content_sha256=_content_sha256(entity_key, item_proj, content),
                    summary=_make_summary(f"{key}: {body}"),
                )
                if has_triplets:
                    active_conn.execute(
                        """
                        INSERT OR REPLACE INTO semantic_triplets
                        (fact_id, subject, predicate, object, confidence, is_current)
                        VALUES (?, ?, ?, ?, 1.0, 1)
                        """,
                        (doc_id, key, "founder_dna_signal", sig_text or body),
                    )
                counts["founder_dna"] += 1

            for item in rejected_pivots or []:
                key, signals, body, item_proj = _normalize_item(item, "pivot")
                if allowed_projects is not None and item_proj not in allowed_projects:
                    continue
                item_seq, item_ts = _item_seq(item)
                doc_id = _stable_id("pivot", item_proj, key)
                sig_text = " ".join(signals)
                content = f"{key} | {sig_text} | {body}".strip(" |")
                entity_key = _encode_entity_key("EPISODE", key)
                upsert_fts_entry_fast(
                    active_conn,
                    doc_id,
                    TIER_REJECTED_PIVOT,
                    entity_key,
                    content,
                    item_proj,
                    seq_order=item_seq,
                    step_index=offset,
                    created_at=item_ts,
                    content_sha256=_content_sha256(entity_key, item_proj, content),
                    summary=_make_summary(f"{key}: {body}"),
                )
                if has_triplets:
                    active_conn.execute(
                        """
                        INSERT OR REPLACE INTO semantic_triplets
                        (fact_id, subject, predicate, object, confidence, is_current)
                        VALUES (?, ?, ?, ?, 1.0, 1)
                        """,
                        (doc_id, key, "rejected_pivot", body),
                    )
                counts["rejected_pivots"] += 1

            for item in subagent_archetypes or []:
                key, signals, body, item_proj = _normalize_item(item, "arch")
                if allowed_projects is not None and item_proj not in allowed_projects:
                    continue
                item_seq, item_ts = _item_seq(item)
                doc_id = _stable_id("arch", item_proj, key)
                sig_text = " ".join(signals)
                content = f"{key} | {sig_text} | {body}".strip(" |")
                entity_key = _encode_entity_key("APPROVED", key)
                upsert_fts_entry_fast(
                    active_conn,
                    doc_id,
                    TIER_SUBAGENT_PROMPT,
                    entity_key,
                    content,
                    item_proj,
                    seq_order=item_seq,
                    step_index=offset,
                    created_at=item_ts,
                    content_sha256=_content_sha256(entity_key, item_proj, content),
                    summary=_make_summary(f"{key}: {body}"),
                )
                if has_triplets:
                    active_conn.execute(
                        """
                        INSERT OR REPLACE INTO semantic_triplets
                        (fact_id, subject, predicate, object, confidence, is_current)
                        VALUES (?, ?, ?, ?, 1.0, 1)
                        """,
                        (doc_id, key, "subagent_archetype", body),
                    )
                counts["subagent_archetypes"] += 1

        if conn is not None:
            _run(conn)
        else:
            owned_conn = self._open_rw()
            try:
                with db_transaction(owned_conn):
                    _run(owned_conn)
            finally:
                owned_conn.close()
        return counts

    def recall_prompt_memory(
        self,
        query: str,
        role: str = "all",
        project: str | None = None,
        limit: int = 10,
        include_global: bool = False,
        *,
        conn: sqlite3.Connection | None = None,
    ) -> list[PromptRecallItem]:
        """
        Weighted BM25 recall across strictly isolated `unimind_*` tiers.
        Lifecycle weights: IMPLEMENTED 2.0x > dev_logs 1.8x > APPROVED 1.4x >
        Episode 1.0x > PROPOSED 0.6x > SUPERSEDED 0.2x.
        """
        if conn is None and not self.db_path.exists():
            return []
        fts_expr = _build_fts_query(query)
        if not fts_expr:
            return []

        tiers = ROLE_TO_TIERS.get(role.lower())
        if tiers is None:
            raise ValueError(f"Unsupported role '{role}'. Expected one of {sorted(ROLE_TO_TIERS)}")

        tier_placeholders = ",".join("?" for _ in tiers)
        sql = f"""
            SELECT doc_id, tier_name, entity_key, content_text, project, bm25(memory_fts) AS rank
            FROM memory_fts
            WHERE memory_fts MATCH ?
              AND tier_name IN ({tier_placeholders})
        """
        params: list[Any] = [fts_expr, *tiers]
        if project == "GLOBAL":
            sql += " AND project = 'GLOBAL'"
        elif project:
            if include_global:
                sql += " AND (project = ? OR project = 'GLOBAL')"
            else:
                sql += " AND project = ?"
            params.append(project)
        sql += " ORDER BY rank ASC, doc_id ASC LIMIT ?;"
        params.append(max(limit * 4, 40))

        owned_conn = conn is None
        active_conn = self._open_ro() if conn is None else conn
        try:
            rows = active_conn.execute(sql, params).fetchall()
        finally:
            if owned_conn:
                active_conn.close()

        items: list[PromptRecallItem] = []
        for row in rows:
            tier_name = str(row["tier_name"])
            entity_key = str(row["entity_key"])
            lifecycle = _decode_lifecycle(entity_key, tier_name)
            weight = LIFECYCLE_WEIGHTS.get(lifecycle, 1.0)
            bm25_raw = float(row["rank"])
            relevance = max(0.01, abs(bm25_raw))
            final_score = round(relevance * weight, 6)
            items.append(
                PromptRecallItem(
                    doc_id=str(row["doc_id"]),
                    tier_name=tier_name,
                    entity_key=entity_key,
                    content_text=str(row["content_text"]),
                    project=str(row["project"]),
                    lifecycle=lifecycle,
                    weight=weight,
                    bm25_score=bm25_raw,
                    score=final_score,
                )
            )

        items.sort(key=lambda it: (-it.score, it.doc_id))
        return items[:limit]

    def recall_timeline(
        self,
        project: str,
        max_head: int = 3,
        max_tail: int = 12,
        *,
        conn: sqlite3.Connection | None = None,
    ) -> dict[str, Any]:
        """Returns head/tail ordered timeline entries for `project` from this store's DB."""
        return recall_timeline(
            project,
            max_head=max_head,
            max_tail=max_tail,
            db_path=self.db_path,
            conn=conn,
        )


def recall_timeline(
    project: str,
    max_head: int = 3,
    max_tail: int = 12,
    db_path: Path | None = None,
    *,
    conn: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    """
    Returns ordered milestone timeline entries (`seq_order ASC, step_index ASC`) for `project`
    using two bounded `LIMIT` queries (no full-table fetch) with `summary <= 120` chars.
    """
    if conn is None and db_path is not None and not Path(db_path).exists():
        return {"head": [], "tail": [], "total_count": 0, "omitted_count": 0}

    milestone_where = """
        project = ?
        AND (
            tier_name IN ('unimind_plan_node', 'unimind_rejected_pivot')
            OR (tier_name = 'unimind_founder_prompt' AND entity_key LIKE 'lifecycle:APPROVED|%')
        )
    """
    head_n = max(0, max_head)
    tail_n = max(0, max_tail)

    owned_conn = conn is None
    active_conn = get_db_connection(db_path, mode=ConnectionMode.READ_ONLY) if conn is None else conn
    try:
        if not _table_exists(active_conn, "prompt_timeline"):
            return {"head": [], "tail": [], "total_count": 0, "omitted_count": 0}

        total_count = int(
            active_conn.execute(
                f"SELECT COUNT(*) FROM prompt_timeline WHERE {milestone_where}",
                (project,),
            ).fetchone()[0]
        )
        if total_count == 0:
            return {"head": [], "tail": [], "total_count": 0, "omitted_count": 0}

        head_rows = (
            active_conn.execute(
                f"""
                SELECT doc_id, tier_name, entity_key, project, seq_order, step_index, created_at, summary
                FROM prompt_timeline
                WHERE {milestone_where}
                ORDER BY seq_order ASC, step_index ASC, doc_id ASC
                LIMIT ?
                """,
                (project, head_n),
            ).fetchall()
            if head_n > 0
            else []
        )

        tail_rows_desc = (
            active_conn.execute(
                f"""
                SELECT doc_id, tier_name, entity_key, project, seq_order, step_index, created_at, summary
                FROM prompt_timeline
                WHERE {milestone_where}
                ORDER BY seq_order DESC, step_index DESC, doc_id DESC
                LIMIT ?
                """,
                (project, tail_n),
            ).fetchall()
            if tail_n > 0
            else []
        )
    finally:
        if owned_conn:
            active_conn.close()

    head_keys = {(str(r["doc_id"]), str(r["tier_name"])) for r in head_rows}
    tail_rows = [
        r for r in reversed(tail_rows_desc)
        if (str(r["doc_id"]), str(r["tier_name"])) not in head_keys
    ]

    def _serialize(r: sqlite3.Row) -> dict[str, Any]:
        return {
            "doc_id": str(r["doc_id"]),
            "tier_name": str(r["tier_name"]),
            "entity_key": str(r["entity_key"]),
            "project": str(r["project"]),
            "seq_order": int(r["seq_order"]),
            "step_index": int(r["step_index"]),
            "created_at": str(r["created_at"]),
            "summary": str(r["summary"])[:120],
        }

    omitted_count = max(0, total_count - len(head_rows) - len(tail_rows))
    return {
        "head": [_serialize(r) for r in head_rows],
        "tail": [_serialize(r) for r in tail_rows],
        "total_count": total_count,
        "omitted_count": omitted_count,
    }
