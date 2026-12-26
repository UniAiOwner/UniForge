"""Change-Reason & Diff Tracker for UniForge.

Records what files changed, which symbols/lines were modified (via git diff),
and why (via commit message or explicit reason) into `.unigov/change_log.jsonl`
and UniMemory so the engineering brain never loses track of user or agent edits.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_MAX_HUNK_HEADERS = 12


def _run_git(repo_root: Path, args: list[str], timeout: int = 10) -> subprocess.CompletedProcess[str] | None:
    """Execute a git command safely inside repo_root."""
    if not (repo_root / ".git").exists():
        return None
    try:
        return subprocess.run(
            ["git", "-C", str(repo_root), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("Git command failed in %s: %s", repo_root, exc)
        return None


def _append_change_log(repo_root: Path, entry: dict[str, Any]) -> Path:
    """Append a structured change event to <repo>/.unigov/change_log.jsonl."""
    gov_dir = repo_root / ".unigov"
    gov_dir.mkdir(parents=True, exist_ok=True)
    log_path = gov_dir / "change_log.jsonl"
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return log_path


def _extract_diff_summary(repo_root: Path, rel_path: str) -> dict[str, Any]:
    """Extract added/deleted line counts and @@ hunk headers for a working-tree file."""
    added, deleted = 0, 0
    numstat = _run_git(repo_root, ["diff", "--numstat", "--", rel_path])
    if numstat and numstat.returncode == 0:
        for line in numstat.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
                added += int(parts[0])
                deleted += int(parts[1])

    hunks: list[str] = []
    diff_proc = _run_git(repo_root, ["diff", "-U0", "--", rel_path])
    if diff_proc and diff_proc.returncode == 0:
        for line in diff_proc.stdout.splitlines():
            if line.startswith("@@"):
                hunks.append(line.strip()[:160])
                if len(hunks) >= _MAX_HUNK_HEADERS:
                    break

    return {"added": added, "deleted": deleted, "hunks": hunks}


def _sync_memory_for_repo(
    repo_root: Path,
    reason_note: str = "",
    changed_files: list[str] | None = None,
) -> int:
    """Incrementally refresh UniMemory VFS symbols and optionally record a semantic note."""
    try:
        from uniforge.memory_routing import open_project_memory_engine

        eng = open_project_memory_engine(repo_root, register_if_missing=True)
        try:
            res = eng.sync_project_knowledge(
                repo_root,
                project_scope=repo_root.name,
                target_files=changed_files,
            )
            if reason_note:
                try:
                    eng.record_episode(
                        project=repo_root.name,
                        goal=reason_note[:200],
                        steps_taken=["git_commit", "record_git_commit"],
                        errors_encountered=[],
                        root_cause_lesson=reason_note[:300],
                        status="SUCCESS",
                    )
                except (AttributeError, OSError, sqlite3.Error, RuntimeError) as exc:
                    logger.debug("UniMemory episode record skipped: %s", exc)
            return int(res.get("discovered", 0))
        finally:
            eng.close()
    except (ImportError, OSError, sqlite3.Error, RuntimeError) as exc:
        logger.debug("UniMemory incremental sync skipped for %s: %s", repo_root, exc)
        return 0


def record_file_change(
    repo_root: Path,
    rel_path: str,
    event_type: str = "MODIFIED",
    reason: str = "",
    refresh_memory: bool = True,
) -> dict[str, Any]:
    """Record a single file mutation with git diff summary and optional reason."""
    abs_root = repo_root.resolve()
    norm_rel = rel_path.replace("\\", "/").lstrip("./")
    diff_info = _extract_diff_summary(abs_root, norm_rel)
    entry = {
        "timestamp": datetime.now(UTC).isoformat(),
        "kind": "FILE_CHANGE",
        "event_type": event_type,
        "file_path": norm_rel,
        "added": diff_info["added"],
        "deleted": diff_info["deleted"],
        "hunks": diff_info["hunks"],
        "reason": reason or "Working-tree edit detected",
    }
    log_path = _append_change_log(abs_root, entry)
    symbols = _sync_memory_for_repo(abs_root, changed_files=[norm_rel]) if refresh_memory else 0
    return {**entry, "log_path": str(log_path), "symbols_refreshed": symbols}


def scan_uncommitted_changes(repo_root: Path, reason: str = "", *, refresh_memory: bool = True) -> dict[str, Any]:
    """Capture all current uncommitted git changes into `.unigov/change_log.jsonl`."""
    abs_root = repo_root.resolve()
    status_proc = _run_git(abs_root, ["status", "--porcelain"])
    if not status_proc or status_proc.returncode != 0:
        return {"status": "SKIPPED", "changed_files": []}

    changed: list[str] = []
    for raw in status_proc.stdout.splitlines():
        if len(raw) < 4:
            continue
        code = raw[:2].strip() or "M"
        path_part = raw[3:].strip().strip('"')
        if " -> " in path_part:
            path_part = path_part.split(" -> ", 1)[1]
        if path_part.startswith(".unigov/"):
            continue
        changed.append(path_part)
        record_file_change(abs_root, path_part, event_type=code, reason=reason, refresh_memory=False)

    symbols = _sync_memory_for_repo(abs_root, changed_files=changed) if (changed and refresh_memory) else 0
    return {"status": "RECORDED", "changed_files": changed, "symbols_refreshed": symbols}


def record_git_commit(
    repo_root: Path,
    commit_ref: str = "HEAD",
    reason_override: str = "",
) -> dict[str, Any]:
    """Record a git commit's files, diff stats, and commit reason into change_log + UniMemory."""
    abs_root = repo_root.resolve()
    meta_proc = _run_git(abs_root, ["show", "--no-patch", "--format=%H%n%s%n%b", commit_ref])
    if not meta_proc or meta_proc.returncode != 0:
        return {"status": "ERROR", "error": f"Unable to inspect commit {commit_ref}"}

    lines = meta_proc.stdout.splitlines()
    commit_sha = lines[0].strip() if lines else ""
    subject = lines[1].strip() if len(lines) > 1 else ""
    body = "\n".join(lines[2:]).strip() if len(lines) > 2 else ""
    reason = reason_override.strip() or (f"{subject} — {body}" if body else subject) or "Git commit"

    files_proc = _run_git(abs_root, ["diff-tree", "--no-commit-id", "--name-status", "-r", commit_ref])
    files: list[dict[str, str]] = []
    if files_proc and files_proc.returncode == 0:
        for line in files_proc.stdout.splitlines():
            parts = line.split("\t", 1)
            if len(parts) == 2:
                files.append({"status": parts[0].strip(), "file_path": parts[1].strip()})

    entry = {
        "timestamp": datetime.now(UTC).isoformat(),
        "kind": "GIT_COMMIT",
        "commit_sha": commit_sha,
        "reason": reason,
        "files": files,
    }
    log_path = _append_change_log(abs_root, entry)
    note = f"[{abs_root.name}] Commit {commit_sha[:8]}: {reason} ({len(files)} files)"
    changed_paths = [f["file_path"] for f in files]
    symbols = _sync_memory_for_repo(abs_root, reason_note=note, changed_files=changed_paths)
    return {
        "status": "RECORDED",
        "commit_sha": commit_sha,
        "reason": reason,
        "files_count": len(files),
        "files": files,
        "log_path": str(log_path),
        "symbols_refreshed": symbols,
    }
