"""Git history & rename-lineage ingestion for UniTIE (`UF-TIE-02`)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import subprocess
from typing import List, Optional, Tuple

from pydantic import BaseModel

from unitie.contracts import EvidenceRef
from unitie.ledger import TemporalEvidenceLedger
from unitie.redaction import hash_author_identity, scrub_sensitive_text


class HistoryIngestReport(BaseModel):
    project_scope: str
    commits_ingested: int
    last_commit_sha: Optional[str] = None
    is_shallow: bool = False


def _run_git(repo_path: Path, args: List[str]) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_path),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def _is_shallow_repo(repo_path: Path) -> bool:
    try:
        out = _run_git(repo_path, ["rev-parse", "--is-shallow-repository"]).strip().lower()
        return out == "true"
    except subprocess.CalledProcessError:
        return True


def _blob_sha256(repo_path: Path, commit_sha: str, file_path: str) -> Tuple[str, int]:
    proc = subprocess.run(
        ["git", "show", f"{commit_sha}:{file_path}"],
        cwd=str(repo_path),
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        empty = hashlib.sha256(b"").hexdigest()
        return empty, 0
    raw = proc.stdout
    return hashlib.sha256(raw).hexdigest(), len(raw)


def _parse_commit_deltas(repo_path: Path, commit_sha: str) -> List[Tuple[str, str, Optional[str], str, int]]:
    raw = _run_git(
        repo_path,
        ["diff-tree", "--no-commit-id", "--name-status", "-r", "-M", "--root", commit_sha],
    )
    deltas: List[Tuple[str, str, Optional[str], str, int]] = []
    empty_sha = hashlib.sha256(b"").hexdigest()
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0]
        if status.startswith("R") and len(parts) >= 3:
            old_path, new_path = parts[1], parts[2]
            blob_sha, size = _blob_sha256(repo_path, commit_sha, new_path)
            deltas.append((status, new_path, old_path, blob_sha, size))
        elif status.startswith("D") and len(parts) >= 2:
            deltas.append(("D", parts[1], None, empty_sha, 0))
        elif len(parts) >= 2:
            path = parts[1]
            blob_sha, size = _blob_sha256(repo_path, commit_sha, path)
            deltas.append((status, path, None, blob_sha, size))
    return deltas


def ingest_git_history(
    repo_path: Path | str,
    ledger: TemporalEvidenceLedger,
    *,
    project_scope: str,
    max_commits: int = 200,
) -> HistoryIngestReport:
    """Incrementally ingest Git commits, renames (`-M`), and content SHA-256 into the ledger."""
    root = Path(repo_path).resolve()
    is_shallow = _is_shallow_repo(root)
    watermark = ledger.get_watermark(project_scope)

    rev_range = f"{watermark}..HEAD" if watermark else "HEAD"
    try:
        commits_raw = _run_git(root, ["rev-list", "--reverse", f"--max-count={max_commits}", rev_range])
    except subprocess.CalledProcessError:
        return HistoryIngestReport(
            project_scope=project_scope,
            commits_ingested=0,
            last_commit_sha=watermark,
            is_shallow=is_shallow,
        )

    commits = [c.strip() for c in commits_raw.splitlines() if c.strip()]
    seq = ledger.next_commit_seq(project_scope)
    now_utc = datetime.now(timezone.utc)
    last_sha = watermark

    for commit_sha in commits:
        meta = _run_git(root, ["show", "-s", "--format=%ae%x1f%cI%x1f%s", commit_sha]).strip()
        author_email, commit_iso, subject = (meta.split("\x1f", 2) + ["", "", ""])[:3]
        event_time = datetime.fromisoformat(commit_iso)
        deltas = _parse_commit_deltas(root, commit_sha)

        ledger.record_commit_deltas(
            project_scope=project_scope,
            seq=seq,
            commit_sha=commit_sha,
            author_hash=hash_author_identity(author_email),
            event_time=event_time,
            tx_from=now_utc,
            subject=scrub_sensitive_text(subject),
            deltas=deltas,
            is_shallow=is_shallow,
        )
        ledger.record_evidence(
            EvidenceRef(
                evidence_id=f"git:{commit_sha}",
                source_kind="git_commit",
                source_uri=f"git://{commit_sha}",
                sha256=hashlib.sha256(commit_sha.encode("utf-8")).hexdigest(),
                authority="git",
                event_time=event_time,
                observed_at=now_utc,
                project_scope=project_scope,
            )
        )
        last_sha = commit_sha
        seq += 1

    return HistoryIngestReport(
        project_scope=project_scope,
        commits_ingested=len(commits),
        last_commit_sha=last_sha,
        is_shallow=is_shallow,
    )
