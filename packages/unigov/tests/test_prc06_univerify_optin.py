"""
PRC-06 Opt-in UniGovVerificationAdapter Integration Tests.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from unigov.executor import _run_verify_with_univerify


def test_prc06_run_verify_with_univerify_maps_pass(tmp_path: Path) -> None:
    fake_result = {
        "task_id": "T-1",
        "decision_status": "PASS",
        "passed": True,
        "exit_code": 0,
        "artifact_digest": "a" * 64,
        "evidence_digest": "b" * 64,
        "summary": "1 passed",
        "failures": [],
        "sandbox_profile": "linux-bubblewrap-v4",
    }
    with patch(
        "univerify.integrations.unigov_adapter.UniGovVerificationAdapter.verify_task_workspace",
        return_value=fake_result,
    ) as mock_verify:
        sb_res = _run_verify_with_univerify(
            task_id="T-1",
            work_root=tmp_path,
            exec_cmd="pytest tests/test_ok.py",
            classification="PYTEST",
        )
    mock_verify.assert_called_once()
    assert sb_res["exit_code"] == 0
    assert sb_res["sandbox_backend"] == "univerify-uniexec-adapter"
    assert sb_res["failure_category"] is None
    assert sb_res["stdout"] == "1 passed"


def test_prc06_run_verify_with_univerify_maps_fail_closed(tmp_path: Path) -> None:
    fake_result = {
        "task_id": "T-2",
        "decision_status": "INVALID",
        "passed": False,
        "exit_code": 2,
        "summary": "Tampered runtime",
        "failures": ["RUNTIME_HASH_MISMATCH"],
        "sandbox_profile": "linux-bubblewrap-v4",
    }
    with patch(
        "univerify.integrations.unigov_adapter.UniGovVerificationAdapter.verify_task_workspace",
        return_value=fake_result,
    ):
        sb_res = _run_verify_with_univerify(
            task_id="T-2",
            work_root=tmp_path,
            exec_cmd="pytest tests/test_ok.py",
            classification="PYTEST",
        )
    assert sb_res["exit_code"] == 2
    assert sb_res["failure_category"] == "UNIVERIFY_INVALID"
    assert "RUNTIME_HASH_MISMATCH" in sb_res["stderr"]
