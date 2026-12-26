"""UG-004B adversarial and regression tests for executor path confinement."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest
from unigov.db import init_schema
from unigov.executor import _apply_surgical_patches, _preview_and_apply_plan
from unigov.models import AgentExecutionPlan, FilePatch, SearchReplaceBlock
from unigov.path_confinement import PathConfinementError, get_root_identity


def test_apply_surgical_patches_missing_workspace_root_fails_closed(tmp_path: Path) -> None:
    patch = FilePatch(
        file_path="src/app.py",
        is_new_file=True,
        new_file_content="x = 1\n",
        explanation="Create app",
    )
    with pytest.raises(PathConfinementError, match="workspace_root is required"):
        _apply_surgical_patches([patch], workspace_root=None)


def test_preview_and_apply_missing_workspace_root_fails_closed(tmp_path: Path, monkeypatch) -> None:
    conn = sqlite3.connect(tmp_path / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, status) VALUES ('T-1', 'TASK', 'App', 'Desc', 'READY')"
        )
        conn.commit()
        plan = AgentExecutionPlan(
            reasoning="Create safe file",
            patches=[
                FilePatch(
                    file_path="src/app.py",
                    is_new_file=True,
                    new_file_content="def ok() -> int:\n    return 1\n",
                    explanation="Add ok",
                )
            ],
        )
        monkeypatch.setattr("unigov.executor.typer.confirm", lambda *_a, **_kw: True)
        monkeypatch.setattr("unigov.executor.create_git_checkpoint", lambda *_a, **_kw: None)
        applied = _preview_and_apply_plan(conn, "T-1", plan, workspace_root=None)
        assert applied is False
        row = conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()
        assert row["status"] == "READY"
    finally:
        conn.close()


def test_executor_blocks_absolute_traversal_and_symlink_escapes(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    outside_file = outside_dir / "outside.py"
    outside_file.write_text("safe = True\n", encoding="utf-8")

    # 1. Absolute path escape
    abs_patch = FilePatch(
        file_path=str(outside_file),
        is_new_file=False,
        edits=[SearchReplaceBlock(search="safe = True", replace="safe = False")],
        explanation="Escape via abs",
    )
    with pytest.raises(PathConfinementError, match="escapes workspace_root"):
        _apply_surgical_patches([abs_patch], workspace_root=ws)

    # 2. Traversal '..' escape
    trav_patch = FilePatch(
        file_path="../outside/new_pwn.py",
        is_new_file=True,
        new_file_content="pwn = True\n",
        explanation="Escape via traversal",
    )
    with pytest.raises(PathConfinementError, match="Path traversal"):
        _apply_surgical_patches([trav_patch], workspace_root=ws)

    # 3. Symlink file escape
    (ws / "link_file.py").symlink_to(outside_file)
    sym_file_patch = FilePatch(
        file_path="link_file.py",
        is_new_file=False,
        edits=[SearchReplaceBlock(search="safe = True", replace="safe = False")],
        explanation="Escape via symlink file",
    )
    with pytest.raises(PathConfinementError, match="escapes workspace_root"):
        _apply_surgical_patches([sym_file_patch], workspace_root=ws)

    # 4. Symlink parent dir escape
    (ws / "link_dir").symlink_to(outside_dir)
    sym_dir_patch = FilePatch(
        file_path="link_dir/created.py",
        is_new_file=True,
        new_file_content="pwn = True\n",
        explanation="Escape via symlink dir",
    )
    with pytest.raises(PathConfinementError, match="escapes workspace_root"):
        _apply_surgical_patches([sym_dir_patch], workspace_root=ws)

    assert outside_file.read_text(encoding="utf-8") == "safe = True\n"
    assert not (outside_dir / "new_pwn.py").exists()
    assert not (outside_dir / "created.py").exists()


def test_executor_blocks_hardlink_and_protected_internal_dirs(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / ".git" / "hooks").mkdir(parents=True)
    (ws / ".unigov").mkdir(parents=True)
    (ws / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\n", encoding="utf-8")
    (ws / ".unigov" / "state.json").write_text("{}", encoding="utf-8")

    outside = tmp_path / "outside_hard.py"
    outside.write_text("x = 1\n", encoding="utf-8")
    os.link(outside, ws / "hard.py")

    hard_patch = FilePatch(
        file_path="hard.py",
        is_new_file=False,
        edits=[SearchReplaceBlock(search="x = 1", replace="x = 999")],
        explanation="Modify hardlink",
    )
    with pytest.raises(PathConfinementError, match="Hard-linked"):
        _apply_surgical_patches([hard_patch], workspace_root=ws)
    assert outside.read_text(encoding="utf-8") == "x = 1\n"

    for internal in (".git/hooks/pre-commit", ".unigov/state.json"):
        p = FilePatch(
            file_path=internal,
            is_new_file=True,
            new_file_content="tampered",
            explanation="Tamper internal",
        )
        with pytest.raises(PathConfinementError, match="protected internal"):
            _apply_surgical_patches([p], workspace_root=ws)


def test_locked_test_cage_enforced_on_canonical_relative_path(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "tests").mkdir(parents=True)
    (ws / "src").mkdir(parents=True)
    test_file = ws / "tests" / "test_app.py"
    test_file.write_text("def test_ok():\n    assert 1 == 1\n", encoding="utf-8")

    # Symlink inside src/ pointing to tests/test_app.py must still trip test cage
    (ws / "src" / "helper.py").symlink_to(test_file)

    for candidate in (
        "./tests/test_app.py",
        str(test_file),
        "src/helper.py",
    ):
        patch = FilePatch(
            file_path=candidate,
            is_new_file=False,
            edits=[SearchReplaceBlock(search="assert 1 == 1", replace="assert True")],
            explanation="Bypass test cage",
        )
        with pytest.raises(PermissionError, match="LOCKED TEST CAGE VIOLATION"):
            _apply_surgical_patches([patch], locked_test_cage=True, workspace_root=ws)

    # Traversal variant is rejected by confinement before even reaching mutation
    trav_test = FilePatch(
        file_path="src/../tests/test_app.py",
        is_new_file=False,
        edits=[SearchReplaceBlock(search="assert 1 == 1", replace="assert True")],
        explanation="Traversal into test",
    )
    with pytest.raises(PathConfinementError, match="Path traversal"):
        _apply_surgical_patches([trav_test], locked_test_cage=True, workspace_root=ws)


def test_executor_rejects_workspace_root_identity_mismatch(tmp_path: Path) -> None:
    ws1 = tmp_path / "ws1"
    ws2 = tmp_path / "ws2"
    ws1.mkdir()
    ws2.mkdir()
    ws_link = tmp_path / "active_ws"
    ws_link.symlink_to(ws1)

    expected_id = get_root_identity(ws_link)

    # Swap symlink to ws2 before patch execution
    ws_link.unlink()
    ws_link.symlink_to(ws2)

    patch = FilePatch(
        file_path="src/new.py",
        is_new_file=True,
        new_file_content="ok = True\n",
        explanation="Write after root swap",
    )
    with pytest.raises(PathConfinementError, match="Workspace root identity changed"):
        _apply_surgical_patches(
            [patch], workspace_root=ws_link, expected_root_identity=expected_id
        )
    assert not (ws2 / "src" / "new.py").exists()


def test_executor_valid_patch_and_syntax_rollback_atomic(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "src").mkdir(parents=True)
    mod = ws / "src" / "calc.py"
    mod.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    # Syntax error in second patch must abort BEFORE touching disk for first patch
    p1 = FilePatch(
        file_path="src/calc.py",
        is_new_file=False,
        edits=[SearchReplaceBlock(search="return a + b", replace="return (a + b)")],
        explanation="Valid edit",
    )
    p2_bad = FilePatch(
        file_path="src/broken.py",
        is_new_file=True,
        new_file_content="def broken(:\n",
        explanation="Broken syntax",
    )
    with pytest.raises(ValueError, match="AST Syntax Validation Error"):
        _apply_surgical_patches([p1, p2_bad], workspace_root=ws)
    assert "return a + b\n" in mod.read_text(encoding="utf-8")
    assert not (ws / "src" / "broken.py").exists()

    # Valid batch with nested new file succeeds
    p2_good = FilePatch(
        file_path="src/nested/helper.py",
        is_new_file=True,
        new_file_content="def mul(a: int, b: int) -> int:\n    return a * b\n",
        explanation="Valid new file",
    )
    _apply_surgical_patches([p1, p2_good], workspace_root=ws)
    assert "return (a + b)" in mod.read_text(encoding="utf-8")
    assert (ws / "src" / "nested" / "helper.py").read_text(encoding="utf-8").startswith("def mul")
