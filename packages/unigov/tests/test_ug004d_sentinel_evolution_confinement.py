"""UG-004D adversarial and regression tests for Sentinel and Evolution path confinement."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest
from unigov.db import init_schema
from unigov.evolution import EvolutionStatus, EvolutionTarget, SandboxEvolutionEngine
from unigov.path_confinement import PathConfinementError
from unigov.sentinel import ProjectSentinelHandler, auto_heal_file


def _make_sentinel_handler(
    ws: Path, gov_dir: Path, *, auto_heal: bool = True
) -> tuple[ProjectSentinelHandler, sqlite3.Connection]:
    gov_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(gov_dir / "state.db")
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    handler = ProjectSentinelHandler(ws, gov_dir, conn, auto_heal=auto_heal)
    return handler, conn


def test_sentinel_missing_workspace_root_fails_closed(tmp_path: Path) -> None:
    target = tmp_path / "Bad.kt"
    target.write_text('@Suppress("ALL")\nval x = 1\n', encoding="utf-8")

    res = auto_heal_file(target, workspace_root=None)
    assert res["healed"] is False
    assert "workspace_root is required" in res["error"]
    assert "@Suppress" in target.read_text(encoding="utf-8")

    conn = sqlite3.connect(":memory:")
    try:
        with pytest.raises(PathConfinementError, match="workspace_root is required"):
            ProjectSentinelHandler(None, tmp_path / ".unigov", conn, auto_heal=True)
    finally:
        conn.close()


def test_sentinel_rejects_outside_symlink_and_protected_paths(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / ".git").mkdir(parents=True)
    (ws / ".unigov").mkdir(parents=True)
    outside = tmp_path / "outside.kt"
    outside.write_text('@Suppress("UNCHECKED_CAST")\nval x = 1\n', encoding="utf-8")

    # Symlink inside workspace pointing outside
    (ws / "link_outside.kt").symlink_to(outside)
    # Protected internal targets with violation
    git_file = ws / ".git" / "bad.kt"
    git_file.write_text('@Suppress("ALL")\nval g = 1\n', encoding="utf-8")
    unigov_file = ws / ".unigov" / "bad.kt"
    unigov_file.write_text('@Suppress("ALL")\nval u = 1\n', encoding="utf-8")

    handler, conn = _make_sentinel_handler(ws, ws / ".unigov", auto_heal=True)
    try:
        handler._process_path(outside, "MODIFIED")
        handler._process_path(ws / "link_outside.kt", "MODIFIED")
        handler._process_path(git_file, "MODIFIED")
        handler._process_path(unigov_file, "MODIFIED")

        assert "@Suppress" in outside.read_text(encoding="utf-8")
        assert "@Suppress" in git_file.read_text(encoding="utf-8")
        assert "@Suppress" in unigov_file.read_text(encoding="utf-8")
    finally:
        conn.close()


def test_sentinel_root_identity_change_rejects_healing_and_valid_heals(tmp_path: Path) -> None:
    real_ws1 = tmp_path / "ws1"
    real_ws2 = tmp_path / "ws2"
    real_ws1.mkdir()
    real_ws2.mkdir()
    ws_link = tmp_path / "active_ws"
    ws_link.symlink_to(real_ws1)

    valid_kt = real_ws1 / "Valid.kt"
    valid_kt.write_text('@Suppress("UNCHECKED_CAST")\nval ok = 1\n', encoding="utf-8")

    handler, conn = _make_sentinel_handler(ws_link, tmp_path / "gov", auto_heal=True)
    try:
        # Valid in-workspace healing succeeds
        handler._process_path(ws_link / "Valid.kt", "MODIFIED")
        assert "@Suppress" not in valid_kt.read_text(encoding="utf-8")

        # Swap workspace root symlink to ws2 -> identity mismatch must reject healing
        ws_link.unlink()
        ws_link.symlink_to(real_ws2)
        ws2_kt = real_ws2 / "Other.kt"
        ws2_kt.write_text('@Suppress("ALL")\nval y = 2\n', encoding="utf-8")
        handler._process_path(ws_link / "Other.kt", "MODIFIED")
        assert "@Suppress" in ws2_kt.read_text(encoding="utf-8")
    finally:
        conn.close()


def test_evolution_missing_root_and_candidate_escapes_rejected(tmp_path: Path) -> None:
    with pytest.raises(PathConfinementError, match="workspace_root is required"):
        SandboxEvolutionEngine(repo_root=None)

    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    outside = tmp_path / "outside.py"
    outside.write_text("SECRET = 1\n", encoding="utf-8")

    (repo / "sym_out.py").symlink_to(outside)
    os.link(outside, repo / "hard_out.py")

    engine = SandboxEvolutionEngine(repo_root=repo)

    for bad_target in (
        "../outside.py",
        str(outside),
        "sym_out.py",
        "hard_out.py",
        ".git/hooks.py",
        ".unigov/hack.py",
    ):
        prop = engine.evaluate_candidate(
            target_file=bad_target,
            candidate_content="SECRET = 999\n",
            target_metric=EvolutionTarget.CODE_COMPACTNESS,
        )
        assert prop.status == EvolutionStatus.REJECTED
        assert "PATH_TRAVERSAL_DETECTED" in prop.rejection_reason

    assert outside.read_text(encoding="utf-8") == "SECRET = 1\n"


def test_evolution_restore_traversal_and_root_identity_change_abort(tmp_path: Path) -> None:
    repo1 = tmp_path / "repo1"
    repo2 = tmp_path / "repo2"
    (repo1 / "src").mkdir(parents=True)
    (repo2 / "src").mkdir(parents=True)
    repo_link = tmp_path / "active_repo"
    repo_link.symlink_to(repo1)

    target = repo1 / "src" / "math_util.py"
    target.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")

    outside = tmp_path / "outside_restore.py"
    outside.write_text("UNTOUCHED = True\n", encoding="utf-8")

    engine = SandboxEvolutionEngine(repo_root=repo_link)
    prop = engine.evaluate_candidate(
        target_file="src/math_util.py",
        candidate_content="def add(a, b):\n    return int(a + b)\n",
        target_metric=EvolutionTarget.CODE_COMPACTNESS,
    )
    assert prop.status == EvolutionStatus.PENDING_APPROVAL
    prop.assurance_passed = True
    prop.assurance_evidence_id = "ev-confinement-1"
    engine.ledger.record_proposal(prop)

    # Valid apply + rollback inside workspace
    ok, _ = engine.approve_and_apply(
        prop.proposal_id,
        human_approved_by="shoeb_ahmad",
        assurance_evidence_id="ev-confinement-1",
        require_runner_receipt=False,
    )
    assert ok is True
    assert "int(a + b)" in target.read_text(encoding="utf-8")

    # Tamper ledger proposal target_file to traversal before rollback -> rollback must reject
    tampered = engine.ledger.get_proposal(prop.proposal_id)
    assert tampered is not None
    tampered.target_file = "../outside_restore.py"
    engine.ledger.record_proposal(tampered)
    rb_ok, rb_msg = engine.rollback(prop.proposal_id, actor="shoeb_ahmad")
    assert rb_ok is False
    assert "Confinement violation during rollback" in rb_msg
    assert outside.read_text(encoding="utf-8") == "UNTOUCHED = True\n"

    # Restore valid target_file and verify legitimate rollback works
    tampered.target_file = "src/math_util.py"
    engine.ledger.record_proposal(tampered)
    rb_ok2, _ = engine.rollback(prop.proposal_id, actor="shoeb_ahmad")
    assert rb_ok2 is True
    assert "return a + b" in target.read_text(encoding="utf-8")

    # Swap repo_link to repo2 -> identity mismatch must abort approve_and_apply
    prop2 = engine.evaluate_candidate(
        target_file="src/math_util.py",
        candidate_content="def add(a, b):\n    return int(a + b)\n",
        target_metric=EvolutionTarget.CODE_COMPACTNESS,
    )
    prop2.assurance_passed = True
    prop2.assurance_evidence_id = "ev-confinement-2"
    engine.ledger.record_proposal(prop2)
    repo_link.unlink()
    repo_link.symlink_to(repo2)
    (repo2 / "src" / "math_util.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")

    ok2, msg2 = engine.approve_and_apply(
        prop2.proposal_id,
        human_approved_by="shoeb_ahmad",
        assurance_evidence_id="ev-confinement-2",
        require_runner_receipt=False,
    )
    assert ok2 is False
    assert "Workspace root identity changed" in msg2
    assert "return a + b" in (repo2 / "src" / "math_util.py").read_text(encoding="utf-8")
