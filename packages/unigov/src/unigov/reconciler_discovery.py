"""Candidate file discovery, code excerpt extraction, and Tier-1 AST completion checks."""

from __future__ import annotations

import logging
import os
import re
import subprocess
import time
from pathlib import Path
from typing import List, Optional

from .constants import DEFAULT_IGNORE_DIRS, normalize_posix_path
from .models import TaskReconciliationResult

logger = logging.getLogger(__name__)

IGNORED_DIRS = DEFAULT_IGNORE_DIRS


def find_candidate_files(
    root_dir: Path,
    target_files: List[str],
    task_title: str,
    task_desc: str,
    timeout_seconds: float = 10.0,
) -> List[Path]:
    """Finds exact or fuzzy-matched files in the project corresponding to a task using path and content indexing."""
    candidates: List[Path] = []
    seen = set()

    for tf in target_files:
        norm = normalize_posix_path(tf)
        p = root_dir / norm
        if p.exists() and p.is_file():
            candidates.append(p)
            seen.add(p.resolve())

    src_roots = []
    for cand_dir in [root_dir / "app" / "src" / "main", root_dir / "src", root_dir / "lib"]:
        if cand_dir.exists() and cand_dir.is_dir():
            src_roots.append(cand_dir)
    if not src_roots:
        src_roots = [root_dir]

    tokens = set()
    for tf in target_files:
        stem = Path(tf).stem
        for p in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\d|\W|$)", stem):
            if len(p) >= 3 and p.lower() not in {"file", "test", "impl", "class"}:
                tokens.add(p)

    for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\d|\W|$)", f"{task_title} {task_desc}"):
        if len(word) >= 4 and word.lower() not in {"build", "update", "implement", "create", "test", "task", "handle", "atomic"}:
            tokens.add(word)

    exts = {".kt", ".java", ".py", ".ts", ".tsx", ".rs", ".go", ".cpp", ".c", ".h"}
    rg_matches = []
    if tokens:
        pattern = "|".join(re.escape(t) for t in tokens if len(t) >= 3)
        try:
            for sroot in src_roots:
                cmd = ["rg", "-l", "-i", pattern, str(sroot)]
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                for line in res.stdout.splitlines():
                    lp = Path(line.strip())
                    if lp.is_file() and lp.suffix in exts and lp.resolve() not in seen:
                        rg_matches.append(lp)
        except (OSError, subprocess.SubprocessError) as exc:
            logger.debug("ripgrep candidate search skipped: %s", exc)

    scored = []
    for p in candidates + rg_matches:
        try:
            content = p.read_text(encoding="utf-8", errors="ignore")
            name_score = sum(3 for t in tokens if t.lower() in p.name.lower())
            body_score = sum(1 for t in tokens if t.lower() in content.lower())
            scored.append((name_score + body_score, p))
        except Exception:
            scored.append((1, p))

    if not scored:
        stem_keywords = {t.lower() for t in tokens}
        deadline = time.monotonic() + timeout_seconds if timeout_seconds > 0 else float("inf")
        timed_out = False
        for sroot in src_roots:
            for dirpath, dirnames, filenames in os.walk(sroot, topdown=True):
                if time.monotonic() > deadline:
                    timed_out = True
                    break
                dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]
                cur_dir = Path(dirpath)
                for fname in filenames:
                    if time.monotonic() > deadline:
                        timed_out = True
                        break
                    path = cur_dir / fname
                    if path.suffix not in exts:
                        continue
                    if path.resolve() in seen:
                        continue
                    matches = [kw for kw in stem_keywords if kw in path.name.lower()]
                    if matches:
                        scored.append((len(matches), path))
                        seen.add(path.resolve())
                        if len(scored) >= 6:
                            break
                if timed_out or len(scored) >= 6:
                    break
            if timed_out or len(scored) >= 6:
                break

    scored.sort(key=lambda x: x[0], reverse=True)
    final_candidates = list(candidates)
    seen_final = {c.resolve() for c in candidates}
    for _, path in scored:
        if path.resolve() not in seen_final:
            seen_final.add(path.resolve())
            final_candidates.append(path)
        if len(final_candidates) >= 6:
            break

    return final_candidates


def extract_code_excerpts(files: List[Path], max_chars: int = 5000) -> str:
    """Reads structural definitions (classes, functions, interfaces) from candidate files."""
    excerpts = []
    for f in files:
        try:
            content = f.read_text(encoding="utf-8", errors="replace")
            snippet = content[:max_chars]
            rel_path = f.as_posix()
            excerpts.append(f"--- FILE: {rel_path} ---\n{snippet}\n")
        except Exception:
            continue
    return "\n".join(excerpts)


def check_tier1_deterministic_completion(
    root_dir: Path,
    candidates: List[Path],
    target_files: List[str],
    task_title: str,
    task_desc: str,
) -> Optional[TaskReconciliationResult]:
    """Tier-1: Zero-LLM AST/Symbol/File check.
    Returns TaskReconciliationResult if conclusive, otherwise None (fallback to LLM).
    """
    if not candidates or not target_files:
        return None

    existing_targets = []
    for tf in target_files:
        norm_tf = normalize_posix_path(tf)
        for c in candidates:
            if norm_tf in normalize_posix_path(c):
                existing_targets.append(c)
                break

    if len(existing_targets) == len(target_files):
        classes_or_functions = []
        for cand in existing_targets:
            try:
                text = cand.read_text(encoding="utf-8", errors="ignore")
                defs = re.findall(
                    r"(class\s+([A-Za-z0-9_]+)|fun\s+([A-Za-z0-9_]+)|def\s+([A-Za-z0-9_]+)|interface\s+([A-Za-z0-9_]+))",
                    text,
                )
                for d in defs:
                    symbol = next(s for s in d[1:] if s)
                    classes_or_functions.append(symbol)
            except OSError as exc:
                logger.debug("Failed to read candidate %s during Tier-1 check: %s", cand, exc)

        if classes_or_functions:
            title_tokens = [
                w.lower()
                for w in re.findall(r"[A-Za-z0-9]+", task_title)
                if len(w) >= 4 and w.lower() not in {"implement", "update", "build", "create", "task"}
            ]
            matching_symbols = [
                sym for sym in classes_or_functions if any(t in sym.lower() for t in title_tokens)
            ]
            if matching_symbols:
                return TaskReconciliationResult(
                    task_id="",
                    status="COMPLETED",
                    matched_files=[c.as_posix() for c in existing_targets],
                    evidence=(
                        f"Tier-1 Deterministic AST: Found implemented symbol(s) "
                        f"[{', '.join(matching_symbols[:3])}] in target file(s) "
                        f"({', '.join(c.name for c in existing_targets)})."
                    ),
                    missing_items=[],
                )
    return None
