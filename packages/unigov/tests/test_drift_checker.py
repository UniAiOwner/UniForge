"""Tests for Plan #4: Deterministic pre-checks and per-file chunking in unigov.drift."""

from __future__ import annotations

from unigov.drift import (
    _deterministic_code_invariant_scan,
    _find_added_secret_signatures,
    _split_diff_by_file,
)


def test_added_secret_scan_ignores_removed_lines() -> None:
    diff = (
        "diff --git a/cfg.py b/cfg.py\n"
        "--- a/cfg.py\n"
        "+++ b/cfg.py\n"
        "-API_KEY = 'AIza" + "SyRemovedOldKey123'\n"
        "+API_KEY = os.environ['API_KEY']\n"
    )
    assert _find_added_secret_signatures(diff) == []

    bad_diff = diff + "+NEW_KEY = 'AIza" + "SyAddedLeak456'\n"
    assert _find_added_secret_signatures(bad_diff) == ["AIza" + "Sy"]


def test_split_diff_by_file_preserves_all_files() -> None:
    diff = (
        "diff --git a/src/A.kt b/src/A.kt\n+val a = 1\n"
        "diff --git a/src/B.kt b/src/B.kt\n+val b = 2\n"
    )
    chunks = _split_diff_by_file(diff)
    assert [p for p, _ in chunks] == ["src/A.kt", "src/B.kt"]


def test_deterministic_scan_catches_suppress_and_float_paise() -> None:
    suppress_diff = (
        "diff --git a/app/Foo.kt b/app/Foo.kt\n"
        "+@Suppress(\"UNCHECKED_CAST\")\n"
        "+fun f() {}\n"
    )
    v1 = _deterministic_code_invariant_scan(suppress_diff, [])
    assert len(v1) == 1 and "@Suppress" in v1[0]

    float_diff = (
        "diff --git a/app/Money.kt b/app/Money.kt\n"
        "+val totalPaise: Double = 10.0\n"
    )
    v2 = _deterministic_code_invariant_scan(float_diff, ["Law ACC-001: integer paise only"])
    assert len(v2) == 1 and "integer paise" in v2[0]
