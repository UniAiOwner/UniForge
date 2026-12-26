"""Unit tests for UniForge Durable Checkpoint & Auto-Resume Engine."""

from __future__ import annotations

from pathlib import Path

from uniforge.resume import analyze_and_resume, complete_checkpoint, save_checkpoint


def test_resume_no_checkpoint_and_corrupted_checkpoint(tmp_path: Path) -> None:
    pkt = analyze_and_resume(tmp_path)
    assert pkt["status"] == "NO_CHECKPOINT"
    assert pkt["has_active_checkpoint"] is False

    cp_dir = tmp_path / ".uniforge" / "checkpoints"
    cp_dir.mkdir(parents=True)
    (cp_dir / "active_session.json").write_text("{corrupt", encoding="utf-8")

    corrupt = analyze_and_resume(tmp_path)
    assert corrupt["status"] == "CORRUPTED_CHECKPOINT"
    assert corrupt["ambiguous"] is True


def test_resume_save_detects_drift_and_complete(tmp_path: Path) -> None:
    target = tmp_path / "module.py"
    target.write_text("x = 1\n", encoding="utf-8")

    save_checkpoint(
        tmp_path,
        task_id="T-100",
        goal="Implement feature",
        phase="Phase 1",
        current_step="step_2",
        completed_steps=["step_1"],
        pending_steps=["step_3"],
        touched_files=["module.py"],
    )
    pkt = analyze_and_resume(tmp_path)
    assert pkt["has_active_checkpoint"] is True
    assert pkt["resume_from_step"] == "step_2"
    assert pkt["stale_workspace"] is False

    target.write_text("x = 2\n", encoding="utf-8")
    stale_pkt = analyze_and_resume(tmp_path)
    assert stale_pkt["stale_workspace"] is True
    assert "module.py" in stale_pkt["modified_files"]

    complete_checkpoint(tmp_path, task_id="T-100", verification_summary="all passed")
    done_pkt = analyze_and_resume(tmp_path)
    assert done_pkt["status"] == "COMPLETED"
