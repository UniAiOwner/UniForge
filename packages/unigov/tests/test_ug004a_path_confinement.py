"""UG-004A unit and threat-model tests for canonical path confinement."""

from __future__ import annotations

import os
from pathlib import Path
from unittest import mock

import pytest
from unigov.path_confinement import (
    PathConfinementError,
    canonical_relative_posix,
    confined_read_text,
    confined_write_text,
    get_root_identity,
    resolve_confined_path,
)


def test_missing_and_invalid_workspace_root_fail_closed(tmp_path: Path) -> None:
    with pytest.raises(PathConfinementError, match="workspace_root is required"):
        resolve_confined_path("src/app.py", None)

    missing_root = tmp_path / "does_not_exist"
    with pytest.raises(PathConfinementError):
        resolve_confined_path("src/app.py", missing_root)

    file_root = tmp_path / "not_a_dir.txt"
    file_root.write_text("hi", encoding="utf-8")
    with pytest.raises(PathConfinementError, match="not a directory"):
        resolve_confined_path("src/app.py", file_root)


@pytest.mark.parametrize("bad_candidate", ["", "   ", "\x00", "src/\x00bad.py", "."])
def test_empty_nul_and_root_candidates_rejected(tmp_path: Path, bad_candidate: str) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    with pytest.raises(PathConfinementError):
        resolve_confined_path(bad_candidate, ws)


def test_absolute_and_traversal_escape_rejected(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("original", encoding="utf-8")

    with pytest.raises(PathConfinementError, match="escapes workspace_root"):
        resolve_confined_path(outside, ws)

    with pytest.raises(PathConfinementError, match="Path traversal"):
        resolve_confined_path("src/../../outside.py", ws)

    with pytest.raises(PathConfinementError, match="Path traversal"):
        resolve_confined_path("src/../tests/test_x.py", ws)

    with pytest.raises(PathConfinementError):
        confined_write_text(outside, "pwned", ws)
    assert outside.read_text(encoding="utf-8") == "original"


def test_symlink_file_and_parent_escape_rejected(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    outside_file = outside_dir / "secret.txt"
    outside_file.write_text("secret", encoding="utf-8")

    link_file = ws / "leak.txt"
    link_file.symlink_to(outside_file)
    with pytest.raises(PathConfinementError, match="escapes workspace_root"):
        resolve_confined_path("leak.txt", ws)
    with pytest.raises(PathConfinementError):
        confined_read_text("leak.txt", ws)

    link_dir = ws / "linked_dir"
    link_dir.symlink_to(outside_dir)
    with pytest.raises(PathConfinementError, match="escapes workspace_root"):
        resolve_confined_path("linked_dir/new_pwn.py", ws)
    with pytest.raises(PathConfinementError):
        confined_write_text("linked_dir/new_pwn.py", "bad", ws)
    assert not (outside_dir / "new_pwn.py").exists()


def test_symlink_loop_eloop_rejected(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    a = ws / "loop_a"
    b = ws / "loop_b"
    a.symlink_to(b)
    b.symlink_to(a)

    with pytest.raises(PathConfinementError):
        resolve_confined_path("loop_a", ws, require_exists=False)
    with pytest.raises(PathConfinementError):
        resolve_confined_path("loop_a/child.py", ws, require_exists=False)


def test_protected_internal_paths_default_deny_and_explicit_allow(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / ".git" / "hooks").mkdir(parents=True)
    (ws / ".unigov").mkdir(parents=True)
    (ws / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\n", encoding="utf-8")
    (ws / ".unigov" / "state.json").write_text("{}", encoding="utf-8")

    # Symlink inside workspace pointing into .git must also be blocked
    (ws / "innocent.sh").symlink_to(ws / ".git" / "hooks" / "pre-commit")

    for target in (".git/hooks/pre-commit", ".unigov/state.json", "innocent.sh"):
        with pytest.raises(PathConfinementError, match="protected internal"):
            resolve_confined_path(target, ws, allow_internal=False)

    allowed = resolve_confined_path(".unigov/state.json", ws, allow_internal=True)
    assert allowed == (ws / ".unigov" / "state.json").resolve()


def test_hardlink_target_rejected_and_outside_unmodified(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "outside_target.txt"
    outside.write_text("precious", encoding="utf-8")

    hardlink = ws / "hardlink.txt"
    os.link(outside, hardlink)

    with pytest.raises(PathConfinementError, match="Hard-linked"):
        resolve_confined_path("hardlink.txt", ws)
    with pytest.raises(PathConfinementError, match="Hard-linked"):
        confined_read_text("hardlink.txt", ws)
    with pytest.raises(PathConfinementError, match="Hard-linked"):
        confined_write_text("hardlink.txt", "corrupted", ws)
    assert outside.read_text(encoding="utf-8") == "precious"


def test_workspace_root_symlink_and_identity_change(tmp_path: Path) -> None:
    real_ws = tmp_path / "real_ws"
    real_ws.mkdir()
    (real_ws / "src").mkdir()
    (real_ws / "src" / "main.py").write_text("x = 1\n", encoding="utf-8")

    symlink_ws = tmp_path / "ws_link"
    symlink_ws.symlink_to(real_ws)

    root_id = get_root_identity(symlink_ws)
    resolved = resolve_confined_path("src/main.py", symlink_ws, expected_root_identity=root_id)
    assert resolved == (real_ws / "src" / "main.py").resolve()

    # Replace workspace root with a different directory -> identity mismatch must fail closed
    other_ws = tmp_path / "other_ws"
    other_ws.mkdir()
    symlink_ws.unlink()
    symlink_ws.symlink_to(other_ws)
    with pytest.raises(PathConfinementError, match="Workspace root identity changed"):
        resolve_confined_path("src/main.py", symlink_ws, expected_root_identity=root_id)


def test_valid_in_workspace_paths_and_symlink_plus_atomic_write(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "src").mkdir(parents=True)
    (ws / "tests").mkdir(parents=True)
    real_mod = ws / "src" / "mod.py"
    real_mod.write_text("v = 1\n", encoding="utf-8")
    (ws / "src" / "alias.py").symlink_to(real_mod)

    assert canonical_relative_posix("./tests/test_foo.py", ws) == "tests/test_foo.py"
    assert canonical_relative_posix(ws / "tests" / "test_foo.py", ws) == "tests/test_foo.py"
    assert canonical_relative_posix("src/alias.py", ws) == "src/mod.py"

    written = confined_write_text("src/nested/new_file.py", "ok = True\n", ws)
    assert written == (ws / "src" / "nested" / "new_file.py").resolve()
    assert confined_read_text("src/nested/new_file.py", ws) == "ok = True\n"


def test_toctou_parent_symlink_replacement_blocked_at_dir_fd_boundary(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "pkg").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()

    real_resolve = resolve_confined_path

    def race_swap_parent(*args, **kwargs):
        res = real_resolve(*args, **kwargs)
        # Simulate attacker replacing 'pkg' with a symlink to outside right after check
        pkg = ws / "pkg"
        if pkg.exists() and not pkg.is_symlink():
            pkg.rmdir()
            pkg.symlink_to(outside)
        return res

    with (
        mock.patch("unigov.path_confinement.resolve_confined_path", side_effect=race_swap_parent),
        pytest.raises(PathConfinementError, match="Unsafe parent directory traversal"),
    ):
        confined_write_text("pkg/pwn.py", "owned = True\n", ws)

    assert not (outside / "pwn.py").exists()


def test_directory_rename_out_of_workspace_detected_before_replace(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "pkg").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    moved_pkg = outside / "moved_pkg"

    real_fsync = os.fsync

    def rename_during_write(fd: int) -> None:
        real_fsync(fd)
        pkg = ws / "pkg"
        if pkg.exists():
            pkg.rename(moved_pkg)

    with (
        mock.patch("unigov.path_confinement.os.fsync", side_effect=rename_during_write),
        pytest.raises(PathConfinementError, match="directory rename detected"),
    ):
        confined_write_text("pkg/target.py", "owned = True\n", ws)

    assert not (moved_pkg / "target.py").exists()
    assert not any(p.name.startswith(".unigov_tmp_") for p in moved_pkg.iterdir())


def test_fifo_read_and_write_fail_immediately_without_blocking(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    fifo_path = ws / "trap.fifo"
    os.mkfifo(fifo_path)

    with pytest.raises(PathConfinementError, match="not a regular file"):
        confined_read_text("trap.fifo", ws)

    with pytest.raises(PathConfinementError, match="not a regular file"):
        confined_write_text("trap.fifo", "should_not_replace", ws)

    assert fifo_path.is_fifo()


def test_directory_rename_out_of_workspace_detected_before_read(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "pkg").mkdir(parents=True)
    secret_file = ws / "pkg" / "secret.txt"
    secret_file.write_text("sensitive_outside_content", encoding="utf-8")

    outside = tmp_path / "outside"
    outside.mkdir()
    moved_pkg = outside / "moved_pkg"

    from unigov import path_confinement as pc

    real_traverse = pc._traverse_parent_dir_fd

    def rename_after_traverse(*args, **kwargs):
        fd = real_traverse(*args, **kwargs)
        pkg = ws / "pkg"
        if pkg.exists():
            pkg.rename(moved_pkg)
        return fd

    with (
        mock.patch("unigov.path_confinement._traverse_parent_dir_fd", side_effect=rename_after_traverse),
        pytest.raises(PathConfinementError, match="directory rename detected"),
    ):
        confined_read_text("pkg/secret.txt", ws)

    assert (moved_pkg / "secret.txt").read_text(encoding="utf-8") == "sensitive_outside_content"
