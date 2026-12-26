"""Tests for UF-TIE-02 Git history ingestion, rename lineage, watermark & secret scrubbing."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import subprocess

from unitie.history import ingest_git_history
from unitie.ledger import TemporalEvidenceLedger
from unitie.redaction import scrub_sensitive_text


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(repo: Path) -> None:
    _git(repo, "init")
    _git(repo, "config", "user.name", "UniTIE Tester")
    _git(repo, "config", "user.email", "tester@example.com")


def test_secret_and_pii_redaction() -> None:
    raw = "auth bearer mySecretJwtToken123 and key " + "sk-" + "1234567890abcdef1234 by dev@example.com"
    cleaned = scrub_sensitive_text(raw)
    assert "mySecretJwtToken123" not in cleaned
    assert "1234567890abcdef1234" not in cleaned
    assert "dev@example.com" not in cleaned
    assert "[REDACTED]" in cleaned
    assert "[REDACTED_SECRET]" in cleaned
    assert "[REDACTED_EMAIL]" in cleaned


def test_incremental_git_history_rename_lineage_and_as_of_reconstruction(tmp_path: Path) -> None:
    repo = tmp_path / "demo_repo"
    repo.mkdir()
    _init_repo(repo)

    f1 = repo / "app.py"
    f1.write_text("print('v1')\n", encoding="utf-8")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "feat: add app token=" + "sk-" + "abcdef1234567890abcd")
    c1 = _git(repo, "rev-parse", "HEAD")

    _git(repo, "mv", "app.py", "main.py")
    _git(repo, "commit", "-m", "refactor: rename app to main")
    c2 = _git(repo, "rev-parse", "HEAD")

    ledger = TemporalEvidenceLedger(tmp_path / ".uniforge" / "unitie.db")
    r1 = ingest_git_history(repo, ledger, project_scope="demo")
    assert r1.commits_ingested == 2
    assert r1.last_commit_sha == c2
    assert r1.is_shallow is False

    # Incremental watermark: re-running with no new commits ingests 0 commits
    r2 = ingest_git_history(repo, ledger, project_scope="demo")
    assert r2.commits_ingested == 0
    assert r2.last_commit_sha == c2

    # Historical as_of c1 sees app.py; as_of c2 sees main.py with same artifact_id & renamed_from="app.py"
    snap1 = ledger.reconstruct_snapshot("demo", as_of_commit_sha=c1)
    snap2 = ledger.reconstruct_snapshot("demo", as_of_commit_sha=c2)
    assert [a.path for a in snap1.artifacts] == ["app.py"]
    assert [a.path for a in snap2.artifacts] == ["main.py"]
    assert snap2.artifacts[0].artifact_id == snap1.artifacts[0].artifact_id
    assert snap2.artifacts[0].renamed_from == "app.py"
    assert len(snap2.artifacts[0].sha256) == 64

    # Verify stored commit subject scrubbed secret and hashed author email
    with sqlite3.connect(ledger.db_path) as conn:
        row = conn.execute("SELECT subject, author_hash FROM commits WHERE commit_sha = ?", (c1,)).fetchone()
        assert "abcdef1234567890abcd" not in row[0]
        assert "[REDACTED_SECRET]" in row[0]
        assert "tester@example.com" not in row[1]
