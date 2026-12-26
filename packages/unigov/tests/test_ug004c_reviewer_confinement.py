"""UG-004C adversarial and regression tests for reviewer path confinement."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from unigov.db import init_schema
from unigov.executor import _preview_and_apply_plan
from unigov.models import AgentExecutionPlan, FilePatch, SearchReplaceBlock
from unigov.path_confinement import get_root_identity
from unigov.reviewer import review_execution_plan


def _make_plan(file_path: str, content: str = "x = 1\n", *, is_new: bool = True) -> AgentExecutionPlan:
    if is_new:
        return AgentExecutionPlan(
            reasoning="Test plan",
            patches=[
                FilePatch(
                    file_path=file_path,
                    is_new_file=True,
                    new_file_content=content,
                    explanation="Create file",
                )
            ],
        )
    return AgentExecutionPlan(
        reasoning="Test edit",
        patches=[
            FilePatch(
                file_path=file_path,
                is_new_file=False,
                edits=[SearchReplaceBlock(search="x = 1", replace="x = 2")],
                explanation="Edit file",
            )
        ],
    )


def test_reviewer_rejects_missing_workspace_root() -> None:
    plan = _make_plan("src/app.py")
    res = review_execution_plan(plan, require_baseline_check=False, workspace_root=None)
    assert res.passed is False
    assert res.risk_level == "HIGH"
    assert len(res.confinement_violations) == 1
    assert "workspace_root is required" in res.confinement_violations[0]


def test_reviewer_rejects_absolute_and_traversal_escapes(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("safe = True\n", encoding="utf-8")

    for bad_path in (str(outside), "../outside.py", "src/../../outside.py"):
        res = review_execution_plan(
            _make_plan(bad_path),
            require_baseline_check=False,
            workspace_root=ws,
        )
        assert res.passed is False
        assert res.risk_level == "HIGH"
        assert len(res.confinement_violations) == 1

    assert outside.read_text(encoding="utf-8") == "safe = True\n"


def test_reviewer_rejects_symlink_outside_workspace_and_stays_readonly(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    outside_file = outside_dir / "secret.py"
    outside_file.write_text("x = 1\n", encoding="utf-8")

    (ws / "link_file.py").symlink_to(outside_file)
    (ws / "link_dir").symlink_to(outside_dir)

    for bad_path in ("link_file.py", "link_dir/new_file.py"):
        res = review_execution_plan(
            _make_plan(bad_path),
            require_baseline_check=False,
            workspace_root=ws,
        )
        assert res.passed is False
        assert res.risk_level == "HIGH"
        assert len(res.confinement_violations) == 1

    assert not (outside_dir / "new_file.py").exists()
    assert list(ws.iterdir())  # only the two symlinks exist


def test_reviewer_rejects_protected_internal_paths_and_hardlinks(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / ".git" / "hooks").mkdir(parents=True)
    (ws / ".unigov").mkdir(parents=True)

    for internal in (".git/hooks/pre-commit", ".unigov/unigov.db"):
        res = review_execution_plan(
            _make_plan(internal),
            require_baseline_check=False,
            workspace_root=ws,
        )
        assert res.passed is False
        assert len(res.confinement_violations) == 1
        assert "protected internal" in res.confinement_violations[0]

    outside = tmp_path / "hard_outside.py"
    outside.write_text("x = 1\n", encoding="utf-8")
    os.link(outside, ws / "hard.py")

    hard_res = review_execution_plan(
        _make_plan("hard.py", is_new=False),
        require_baseline_check=False,
        workspace_root=ws,
    )
    assert hard_res.passed is False
    assert len(hard_res.confinement_violations) == 1
    assert "Hard-linked" in hard_res.confinement_violations[0]


def test_reviewer_accepts_valid_workspace_patch_without_mutating_fs(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    plan = _make_plan("src/nested/greeter.py", "def greet() -> str:\n    return 'hi'\n")
    res = review_execution_plan(plan, require_baseline_check=False, workspace_root=ws)
    assert res.passed is True
    assert res.confinement_violations == []
    assert res.risk_level == "LOW"
    # Reviewer must remain strictly read-only: src/nested must NOT be created
    assert not (ws / "src").exists()


def test_reviewer_and_executor_root_mismatch_fails_closed_with_zero_mutation(
    tmp_path: Path, monkeypatch
) -> None:
    ws1 = tmp_path / "ws1"
    ws2 = tmp_path / "ws2"
    ws1.mkdir()
    ws2.mkdir()
    ws_link = tmp_path / "active_ws"
    ws_link.symlink_to(ws1)

    id1 = get_root_identity(ws_link)

    # Swap symlink to ws2
    ws_link.unlink()
    ws_link.symlink_to(ws2)

    plan = _make_plan("src/new.py", "ok = True\n")
    res = review_execution_plan(
        plan,
        require_baseline_check=False,
        workspace_root=ws_link,
        expected_root_identity=id1,
    )
    assert res.passed is False
    assert len(res.confinement_violations) == 1
    assert "Workspace root identity changed" in res.confinement_violations[0]

    # Also test _preview_and_apply_plan rejects with zero DB/filesystem mutation
    conn = sqlite3.connect(tmp_path / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    try:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, status) VALUES ('T-1', 'TASK', 'New', 'Desc', 'READY')"
        )
        conn.commit()
        monkeypatch.setattr("unigov.executor.typer.confirm", lambda *_a, **_kw: True)
        applied = _preview_and_apply_plan(
            conn,
            "T-1",
            plan,
            workspace_root=ws_link,
            expected_root_identity=id1,
        )
        assert applied is False
        assert not (ws2 / "src" / "new.py").exists()
        assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-1'").fetchone()["status"] == "READY"
    finally:
        conn.close()
