"""
UPIS Phase 9 Stage 2: Adversarial Durable Auto-Resume Reliability Tests.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from typer.testing import CliRunner

from uniforge.cli import app as uniforge_cli
from uniforge.resume import analyze_and_resume, complete_checkpoint, save_checkpoint


def test_p9_resume_missing_and_orphan_tmp_ignored(tmp_path: Path) -> None:
    cp_dir = tmp_path / ".uniforge" / "checkpoints"
    cp_dir.mkdir(parents=True)
    # Simulated crash leaving partial .tmp file before os.replace
    (cp_dir / ".active_session.json.99999.tmp").write_text("{partial", encoding="utf-8")

    res = analyze_and_resume(tmp_path)
    assert res["status"] == "NO_CHECKPOINT"
    assert res["has_active_checkpoint"] is False
    assert res["ambiguous"] is False


def test_p9_resume_corrupted_and_invalid_checkpoints_fail_closed(tmp_path: Path) -> None:
    cp_dir = tmp_path / ".uniforge" / "checkpoints"
    cp_dir.mkdir(parents=True)
    cp_file = cp_dir / "active_session.json"
    runner = CliRunner()

    # 1. Malformed JSON
    cp_file.write_text("{broken json", encoding="utf-8")
    r_bad = runner.invoke(uniforge_cli, ["resume", "--project-root", str(tmp_path), "--json"])
    assert r_bad.exit_code == 2
    p_bad = json.loads(r_bad.output)
    assert p_bad["status"] == "CORRUPTED_CHECKPOINT"
    assert p_bad["ambiguous"] is True
    assert p_bad["resume_from_step"] is None

    # 2. Unsupported schema / inconsistent cursor (current_step in completed_steps)
    cp_file.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "task_id": "T-BAD",
                "status": "IN_PROGRESS",
                "current_step": "step_1",
                "completed_steps": ["step_1"],
                "pending_steps": ["step_2"],
            }
        ),
        encoding="utf-8",
    )
    r_inc = runner.invoke(uniforge_cli, ["resume", "--project-root", str(tmp_path), "--json"])
    assert r_inc.exit_code == 2
    assert json.loads(r_inc.output)["status"] == "INVALID_CHECKPOINT"

    # 3. IN_PROGRESS with neither current_step nor pending_steps
    cp_file.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "task_id": "T-EMPTY",
                "status": "IN_PROGRESS",
                "current_step": "",
                "completed_steps": ["step_1"],
                "pending_steps": [],
            }
        ),
        encoding="utf-8",
    )
    assert analyze_and_resume(tmp_path)["status"] == "INVALID_CHECKPOINT"


def test_p9_resume_detects_stale_modified_deleted_files_git_changes_and_idempotency(tmp_path: Path) -> None:
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    f_mod = tmp_path / "mod.py"
    f_del = tmp_path / "del.py"
    f_mod.write_text("v1 = 1\n", encoding="utf-8")
    f_del.write_text("temp = 1\n", encoding="utf-8")

    save_checkpoint(
        tmp_path,
        task_id="T-STALE",
        goal="Validate stale detection",
        phase="Phase 9",
        current_step="step_2",
        completed_steps=["step_1"],
        pending_steps=["step_3"],
        touched_files=["mod.py", "del.py"],
    )

    # Mutate workspace after checkpoint
    f_mod.write_text("v1 = 2\n", encoding="utf-8")
    f_del.unlink()

    p1 = analyze_and_resume(tmp_path)
    p2 = analyze_and_resume(tmp_path)
    assert p1 == p2  # Idempotent read-only analysis
    assert p1["has_active_checkpoint"] is True
    assert p1["resume_from_step"] == "step_2"
    assert p1["stale_workspace"] is True
    assert p1["modified_files"] == ["mod.py"]
    assert p1["deleted_files"] == ["del.py"]
    assert len(p1["git_dirty_files"]) >= 1

    complete_checkpoint(tmp_path, task_id="T-STALE", verification_summary="Done")
    assert analyze_and_resume(tmp_path)["status"] == "COMPLETED"


def test_p9_resume_malformed_step_elements_and_drift_fields_fail_closed(tmp_path: Path) -> None:
    cp_dir = tmp_path / ".uniforge" / "checkpoints"
    cp_dir.mkdir(parents=True)
    cp_file = cp_dir / "active_session.json"

    for bad_payload in (
        {
            "schema_version": "1.0",
            "task_id": "T-BAD-STEP",
            "status": "IN_PROGRESS",
            "current_step": "step_2",
            "completed_steps": [{"nested": "unhashable"}],
            "pending_steps": ["step_3"],
        },
        {
            "schema_version": "1.0",
            "task_id": "T-BAD-TOUCHED",
            "status": "IN_PROGRESS",
            "current_step": "step_2",
            "completed_steps": ["step_1"],
            "pending_steps": ["step_3"],
            "touched_files": "not_a_list.py",
        },
        {
            "schema_version": "1.0",
            "task_id": "T-BAD-HASHES",
            "status": "IN_PROGRESS",
            "current_step": "step_2",
            "completed_steps": ["step_1"],
            "pending_steps": ["step_3"],
            "touched_files": [],
            "file_hashes": ["invalid"],
        },
    ):
        cp_file.write_text(json.dumps(bad_payload), encoding="utf-8")
        res = analyze_and_resume(tmp_path)
        assert res["status"] == "INVALID_CHECKPOINT"
        assert res["ambiguous"] is True
        assert res["resume_from_step"] is None
