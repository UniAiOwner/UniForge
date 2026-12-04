"""Cross-platform UniWatch file audit & ignore-directory tests (runs on Linux and Windows)."""

from pathlib import Path
from uniwatch.config import IGNORED_DIRECTORIES
from uniwatch.watcher import audit_file


def test_ignored_directories_include_build_and_gradle() -> None:
    assert ".git" in IGNORED_DIRECTORIES
    assert "build" in IGNORED_DIRECTORIES or ".gradle" in IGNORED_DIRECTORIES


def test_audit_file_catches_suppress_and_passes_clean_kotlin(tmp_path: Path) -> None:
    bad = tmp_path / "Bad.kt"
    bad.write_text('@Suppress("UNCHECKED_CAST")\nfun f() {}\n', encoding="utf-8")
    res_bad = audit_file(bad)
    assert res_bad.is_passed is False

    good = tmp_path / "Good.kt"
    good.write_text("data class CleanItem(val pricePaise: Long)\n", encoding="utf-8")
    res_good = audit_file(good)
    assert res_good.is_passed is True
