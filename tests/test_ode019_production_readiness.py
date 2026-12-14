"""ODE-019 Production Readiness & Reliability Assessment verification tests."""

from __future__ import annotations

import os
import shutil
import sqlite3
from pathlib import Path

import pytest

from uniexec.platforms.jvm_gradle import JvmGradleBubblewrapRunner
from unigov.operational_lifecycle import UniBusCoordinator
from unigov.turn_ledger import AgentTurnLedger
from univerify.artifact_verifier import (
    ArtifactExpectation,
    ArtifactOperation,
    ArtifactVerificationVerdict,
    TestExecutionEvidence,
    TrustedExecutionContext,
    TrustedTaskExpectationSpec,
    verify_execution_artifacts,
)


@pytest.mark.skipif(shutil.which("bwrap") is None, reason="bwrap unavailable")
def test_jvm_gradle_clearenv_blocks_host_secret_leakage(tmp_path: Path) -> None:
    (tmp_path / "settings.gradle.kts").write_text("", encoding="utf-8")
    java_dir = tmp_path / "java"
    sdk_dir = tmp_path / "sdk"
    gradle_dir = tmp_path / "gradle"
    dist_bin = gradle_dir / "wrapper" / "dists" / "gradle-8.10.2-bin" / "abc" / "gradle-8.10.2" / "bin"
    (gradle_dir / "caches").mkdir(parents=True)
    dist_bin.mkdir(parents=True)
    fake_gradle = dist_bin / "gradle"
    fake_gradle.write_text("#!/bin/sh\nenv\n", encoding="utf-8")
    fake_gradle.chmod(0o755)
    java_dir.mkdir()
    sdk_dir.mkdir()

    runner = JvmGradleBubblewrapRunner(
        project_root=tmp_path,
        java_home=java_dir,
        android_home=sdk_dir,
        gradle_home_ro=gradle_dir,
        timeout_seconds=15.0,
    )
    old = os.environ.get("ODE019_HOST_SECRET")
    os.environ["ODE019_HOST_SECRET"] = "secret_token_should_not_leak"
    try:
        res = runner.run_gradle(["--version"])
    finally:
        if old is None:
            os.environ.pop("ODE019_HOST_SECRET", None)
        else:
            os.environ["ODE019_HOST_SECRET"] = old

    assert res.passed is True
    assert "secret_token_should_not_leak" not in res.stdout
    assert "ODE019_HOST_SECRET" not in res.stdout
    assert "GRADLE_RO_DEP_CACHE=/opt/gradle-ro-cache" in res.stdout


def test_turn_ledger_tamper_detection_and_restart_recovery(tmp_path: Path) -> None:
    ledger = AgentTurnLedger(tmp_path / "turn_ledger.db")
    ledger.start_turn(turn_id="turn-restart", task_id="T1", execution_id="e1", agent_id="probe")
    recovered = ledger.recover_interrupted_turns()
    assert "turn-restart" in recovered

    ledger.start_turn(turn_id="turn-tamper", task_id="T2", execution_id="e2", agent_id="probe")
    ledger.record_tool_call(
        turn_id="turn-tamper",
        tool_id="probe",
        invocation_id="inv-1",
        input_summary={"x": 1},
        output_summary={"ok": True},
        status="COMPLETED",
    )
    conn = sqlite3.connect(tmp_path / "turn_ledger.db")
    conn.execute(
        "UPDATE turn_events SET payload_json = '{\"x\": 999}' WHERE turn_id = 'turn-tamper' AND event_type = 'TOOL_CALL'"
    )
    conn.commit()
    conn.close()

    ok, msg = ledger.verify_turn_integrity("turn-tamper")
    assert ok is False
    assert "HASH_MISMATCH" in msg


def test_unibus_duplicate_lease_and_univerify_missing_artifact_fail_closed(tmp_path: Path) -> None:
    bus = UniBusCoordinator(tmp_path)
    acq1, _ = bus.acquire_task_lease(task_id="T-DUP", owner_agent="owner-a", ttl_seconds=60)
    acq2, _ = bus.acquire_task_lease(task_id="T-DUP", owner_agent="owner-b", ttl_seconds=60)
    bus.release_task_lease(task_id="T-DUP", owner_agent="owner-a")
    assert acq1 is True
    assert acq2 is False

    ctx = TrustedExecutionContext(
        execution_id="exec-miss",
        workspace_id="ws",
        workspace_root=str(tmp_path),
        producer_id="uniforge-live-exec",
    )
    spec = TrustedTaskExpectationSpec(
        task_id="T-MISS",
        authorized_by="shoeb_ahmad",
        expected_artifacts=[ArtifactExpectation(relative_path="missing.py", expected_operation=ArtifactOperation.CREATED)],
    )
    tev = TestExecutionEvidence(
        test_evidence_id="te-1",
        execution_id="exec-miss",
        producer_id="univerify-test-runner",
        test_command="pytest",
        workspace_id="ws",
        exit_code=0,
        status="PASS",
        passed_count=1,
    )
    bundle = verify_execution_artifacts(
        verification_id="ver-miss",
        exec_context=ctx,
        task_spec=spec,
        test_evidence=tev,
    )
    assert bundle.verdict == ArtifactVerificationVerdict.FAILED


def test_progressive_context_allows_trusted_skill_roots_only_for_skills(tmp_path: Path) -> None:
    from unigov.progressive_context import (
        ContextCandidate,
        ContextCategory,
        ContextProvenance,
        LoadingStage,
        ProgressiveContextBuilder,
        ProgressiveContextContract,
    )

    ws = tmp_path / "ws"
    ws.mkdir()
    skill_root = tmp_path / "skills"
    skill_root.mkdir()
    skill_file = skill_root / "SKILL.md"
    skill_file.write_text("# Ledger Skill", encoding="utf-8")
    outside_file = tmp_path / "secret.py"
    outside_file.write_text("SECRET = 1", encoding="utf-8")

    builder = ProgressiveContextBuilder(workspace_root=ws, trusted_skill_roots=(skill_root,))
    contract = ProgressiveContextContract(task_id="T-CTX", task_description="ledger", query="ledger", total_token_budget=4000)
    prov = ContextProvenance(
        source_type="skill",
        source_id="s1",
        source_ref="skill:s1",
        retrieval_method="test",
        selection_reason="relevant to ledger",
    )

    code_prov = ContextProvenance(
        source_type="file",
        source_id="f1",
        source_ref="file:secret.py",
        retrieval_method="test",
        selection_reason="code",
    )

    res = builder.build(
        contract,
        [
            ContextCandidate(
                item_id="skill:1",
                category=ContextCategory.TASK_CONTEXT,
                stage=LoadingStage.STAGE_2_TASK_CONTEXT,
                content="# Ledger Skill",
                file_path=str(skill_file),
                provenance=prov,
            ),
            ContextCandidate(
                item_id="file:escape",
                category=ContextCategory.RETRIEVED_EVIDENCE,
                stage=LoadingStage.STAGE_3_RETRIEVED_EVIDENCE,
                content="SECRET = 1",
                file_path=str(outside_file),
                provenance=code_prov,
            ),
            ContextCandidate(
                item_id="skill:traversal",
                category=ContextCategory.TASK_CONTEXT,
                stage=LoadingStage.STAGE_2_TASK_CONTEXT,
                content="bad",
                file_path=str(skill_root / ".." / "secret.py"),
                provenance=prov,
            ),
        ],
    )
    selected_ids = [item.item_id for item in res.selected_items]
    assert "skill:1" in selected_ids
    assert "file:escape" not in selected_ids
    assert "skill:traversal" not in selected_ids


def test_posix_state_dir_detection_on_fuseblk_and_tmp(tmp_path: Path) -> None:
    from unigov.db import detect_filesystem_type, is_non_posix_mount, resolve_posix_state_dir

    assert is_non_posix_mount(tmp_path) is False
    uniforge_root = Path("/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge")
    if uniforge_root.is_dir() and detect_filesystem_type(uniforge_root) == "fuseblk":
        assert is_non_posix_mount(uniforge_root) is True
        pdir = resolve_posix_state_dir(uniforge_root)
        assert is_non_posix_mount(pdir) is False
        assert (pdir.stat().st_mode & 0o077) == 0
