"""Tests for UniForge GitHub Repo Manager (secret guard, build bloat, harden, safe_push)."""

import subprocess
from pathlib import Path
from uniforge.repo_manager import GitHubRepoManager


def _init_git_repo(root: Path):
    subprocess.run(["git", "-C", str(root), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@uniforge.local"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "UniForge Test"], check=True, capture_output=True)


def test_repo_manager_detects_secrets_bloat_and_hardens(tmp_path: Path):
    _init_git_repo(tmp_path)

    # Create a spaced google-services file with a synthetic Google-style key, plus build bloat
    secret_file = tmp_path / "UniLedger_google-services .json"
    fake_key = "AIza" + "SyDummyTestKey12345678901234567890123"
    secret_file.write_text(f'{{"api_key": "{fake_key}"}}\n', encoding="utf-8")

    build_dir = tmp_path / "app" / "build"
    build_dir.mkdir(parents=True)
    (build_dir / "artifact.dex").write_text("dex", encoding="utf-8")

    clean_file = tmp_path / "README.md"
    clean_file.write_text("# Clean Repo\n", encoding="utf-8")

    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True, capture_output=True)

    mgr = GitHubRepoManager(tmp_path)
    report = mgr.audit()
    assert report.passed is False
    categories = {i.category for i in report.issues}
    assert "SECRET_FILE" in categories
    assert "BUILD_BLOAT" in categories

    # safe_push must block before harden
    push_res = mgr.safe_push()
    assert push_res["blocked"] is True
    assert push_res["pushed"] is False

    # Harden with fix_tracked=True: untracks secret & bloat while keeping local files on disk
    harden_res = mgr.harden(fix_tracked=True)
    assert harden_res["gitignore_updated"] is True
    assert harden_res["untracked_count"] == 2
    assert secret_file.exists()  # local copy preserved!

    # Re-audit should now pass
    post_report = mgr.audit()
    assert post_report.passed is True
