"""
UPIS Phase 8 Option B Composition Layer + Auto-Resume Checkpoint Tests.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from uniforge.cli import app as uniforge_cli
from uniforge.composition import (
    build_composed_host_actions,
    verify_code_gate_with_univerify,
    wire_execution_verification_bridge,
)
from uniforge.doctor import check_dependency_dag
from uniforge.resume import analyze_and_resume, complete_checkpoint, save_checkpoint
from uniexec.adapters import (
    build_uniforge_host_actions,
    get_verify_code_gate_handler,
    register_verify_code_gate_handler,
)


def test_option_b_uniexec_unwired_fails_closed_without_univerify_import() -> None:
    prev = get_verify_code_gate_handler()
    register_verify_code_gate_handler(None)
    try:
        actions = {a.action_id: a for a in build_uniforge_host_actions()}
        assert "verify.code_gate" in actions
        with pytest.raises(RuntimeError, match="VERIFY_GATE_NOT_WIRED"):
            actions["verify.code_gate"].handler({"code_text": "x = 1\n", "filename": "ok.py"})
    finally:
        register_verify_code_gate_handler(prev)


def test_option_b_composition_wires_gatekeeper_and_preserves_blocking() -> None:
    prev = get_verify_code_gate_handler()
    try:
        wire_execution_verification_bridge()
        actions = {a.action_id: a for a in build_composed_host_actions()}
        assert len(actions) == 13
        ok_summary = actions["verify.code_gate"].handler(
            {"code_text": "def add(a: int, b: int) -> int:\n    return a + b\n", "filename": "math_ok.py"}
        )
        assert "PASSED" in ok_summary.upper() or "APPROVE" in ok_summary.upper()

        bad_summary = verify_code_gate_with_univerify(
            {"code_text": "eval('1+1')\n", "filename": "bad.py"}
        )
        assert any(tok in bad_summary.upper() for tok in ("REJECT", "BLOCK", "FAIL", "VIOLATION"))
    finally:
        register_verify_code_gate_handler(prev)


def test_option_b_dag_zero_cycles_and_no_univerify_import_in_uniexec_source() -> None:
    dag = check_dependency_dag()
    assert dag["passed"] is True, dag["details"]
    assert "0 cycles" in dag["details"]

    uniexec_src = Path(__file__).resolve().parents[1] / "packages" / "uniexec" / "src"
    for py_file in uniexec_src.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        assert "import univerify" not in text and "from univerify" not in text, (
            f"Accidental direct univerify import found in {py_file}"
        )
    assert isinstance(sys.modules.get("uniexec.adapters"), object)


def test_uniforge_durable_checkpoint_and_auto_resume_cli(tmp_path: Path) -> None:
    (tmp_path / "PLAN.md").write_text("# Plan\n", encoding="utf-8")
    save_checkpoint(
        tmp_path,
        task_id="UPIS-P8-DRILL",
        goal="Complete Option B and operator",
        phase="Phase 8",
        current_step="step_3_run_pilot",
        completed_steps=["step_1_baseline", "step_2_option_b"],
        pending_steps=["step_4_regression", "step_5_reports"],
        touched_files=["PLAN.md", "missing_future.py"],
        interruption_reason="Simulated server restart",
    )

    runner = CliRunner()
    res = runner.invoke(uniforge_cli, ["resume", "--project-root", str(tmp_path), "--json"])
    assert res.exit_code == 0, res.output
    packet = json.loads(res.output)
    assert packet["has_active_checkpoint"] is True
    assert packet["task_id"] == "UPIS-P8-DRILL"
    assert packet["resume_from_step"] == "step_3_run_pilot"
    assert packet["completed_steps"] == ["step_1_baseline", "step_2_option_b"]
    assert packet["touched_files_status"]["PLAN.md"] is True
    assert packet["touched_files_status"]["missing_future.py"] is False

    complete_checkpoint(tmp_path, task_id="UPIS-P8-DRILL", verification_summary="All green")
    done_packet = analyze_and_resume(tmp_path)
    assert done_packet["has_active_checkpoint"] is False
    assert done_packet["status"] == "COMPLETED"
