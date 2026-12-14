"""ODE-018 Unified Autonomous Engineering Campaign verification tests.

Tests JvmGradleBubblewrapRunner (preflight, fail-closed no-host-fallback,
timeout propagation, real bwrap offline Gradle execution), MA-07 SANDBOX_GRADLE
wiring with UniGov/UniBus/UniWatch/AgentTurnLedger, and UniVerify artifact checks.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from uniexec.platforms.jvm_gradle import GradleSandboxResult, JvmGradleBubblewrapRunner
from unigov.turn_ledger import AgentTurnLedger
from unigov.unified_invocation import (
    InvocationIdentity,
    InvocationOrigin,
    InvocationRequest,
    PrincipalType,
    build_default_dispatcher,
)
from univerify.artifact_verifier import (
    ArtifactExpectation,
    ArtifactOperation,
    ArtifactVerificationVerdict,
    TestExecutionEvidence,
    TrustedExecutionContext,
    TrustedTaskExpectationSpec,
    verify_execution_artifacts,
)


UNIRETAIL_ROOT = Path("/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail")


def test_jvm_gradle_preflight_fails_closed_when_prerequisites_missing(tmp_path: Path) -> None:
    runner = JvmGradleBubblewrapRunner(
        project_root=tmp_path,
        java_home=tmp_path / "missing_java",
        android_home=tmp_path / "missing_sdk",
        gradle_home_ro=tmp_path / "missing_gradle",
    )
    ok, failures = runner.preflight()
    assert ok is False
    assert any("JAVA_HOME missing" in f for f in failures)
    assert any("ANDROID_HOME missing" in f for f in failures)
    assert any("Offline Gradle caches missing" in f for f in failures)
    assert any("Not a Gradle project root" in f for f in failures)

    res = runner.run_gradle(["--version"])
    assert res.passed is False
    assert res.exit_code == 1
    assert res.error_code == "SANDBOX_PREFLIGHT_FAILED"


def test_jvm_gradle_no_host_fallback_when_bwrap_missing(tmp_path: Path) -> None:
    (tmp_path / "settings.gradle.kts").write_text("", encoding="utf-8")
    runner = JvmGradleBubblewrapRunner(project_root=tmp_path)
    with patch("uniexec.platforms.jvm_gradle.shutil.which", return_value=None):
        res = runner.run_gradle(["--version"])
    assert res.passed is False
    assert res.exit_code == 1
    assert res.error_code == "SANDBOX_PREFLIGHT_FAILED"
    assert "bwrap binary not found" in (res.error_message or "")


@pytest.mark.skipif(
    not UNIRETAIL_ROOT.is_dir() or shutil.which("bwrap") is None,
    reason="UniRetail workspace or bwrap unavailable",
)
def test_jvm_gradle_real_bwrap_offline_version() -> None:
    runner = JvmGradleBubblewrapRunner(project_root=UNIRETAIL_ROOT, timeout_seconds=60.0)
    ok, failures = runner.preflight()
    if not ok:
        pytest.skip(f"Gradle sandbox prerequisites missing on host: {failures}")
    res = runner.run_gradle(["--version"])
    assert res.passed is True, f"stderr={res.stderr}"
    assert res.exit_code == 0
    assert "Gradle" in res.stdout


def test_jvm_gradle_timeout_propagates_fail_closed(tmp_path: Path) -> None:
    (tmp_path / "settings.gradle.kts").write_text("", encoding="utf-8")
    java_dir = tmp_path / "java"
    sdk_dir = tmp_path / "sdk"
    gradle_dir = tmp_path / "gradle"
    dist_bin = gradle_dir / "wrapper" / "dists" / "gradle-8.10.2-bin" / "abc" / "gradle-8.10.2" / "bin"
    (gradle_dir / "caches").mkdir(parents=True)
    dist_bin.mkdir(parents=True)
    (dist_bin / "gradle").write_text("#!/bin/sh\nsleep 5\n", encoding="utf-8")
    java_dir.mkdir()
    sdk_dir.mkdir()

    runner = JvmGradleBubblewrapRunner(
        project_root=tmp_path,
        java_home=java_dir,
        android_home=sdk_dir,
        gradle_home_ro=gradle_dir,
        timeout_seconds=0.1,
    )
    import subprocess

    with patch("uniexec.platforms.jvm_gradle.shutil.which", return_value="/usr/bin/bwrap"), patch(
        "uniexec.platforms.jvm_gradle.subprocess.run",
        side_effect=subprocess.TimeoutExpired(cmd=["bwrap"], timeout=0.1),
    ):
        res = runner.run_gradle(["--version"], timeout_seconds=0.1)
    assert res.passed is False
    assert res.timed_out is True
    assert res.exit_code == 124
    assert res.error_code == "EXECUTION_TIMEOUT"


def test_sandbox_gradle_dispatcher_fail_closed_and_recovery_lifecycle(tmp_path: Path) -> None:
    from unigov.db import get_db, init_workspace_folders

    ws = tmp_path / "ws"
    ws.mkdir()
    init_workspace_folders(ws)
    get_db(ws, require_init=False).close()
    dispatcher = build_default_dispatcher(ws)

    fail_result = GradleSandboxResult(
        passed=False,
        exit_code=1,
        stdout="",
        stderr="Simulated compilation error",
        duration_ms=120.0,
        error_code="GRADLE_BUILD_FAILED",
        error_message="Gradle exited with code 1",
    )
    ident = InvocationIdentity(actor_id="cli-operator", claimed_principal_type=PrincipalType.SERVICE_AUTHENTICATED)
    with patch("uniexec.platforms.jvm_gradle.JvmGradleBubblewrapRunner.preflight", return_value=(True, [])), patch(
        "uniexec.platforms.jvm_gradle.JvmGradleBubblewrapRunner.run_gradle", return_value=fail_result
    ):
        out_fail = dispatcher.dispatch(
            InvocationRequest(
                capability_id="uniretail.gradle.test",
                origin=InvocationOrigin.CLI,
                identity=ident,
                task_id="ODE-018-FAIL",
                parameters={"test_filters": ["com.unicore.uniretail.ui.khata.*"]},
            )
        )
    assert out_fail.status == "FAILED"
    assert out_fail.exit_code == 1
    assert out_fail.execution_mode_used == "SANDBOX_GRADLE_BWRAP"
    assert any(e["topic"] == "invocation.failed" for e in out_fail.bus_events)

    ok_result = GradleSandboxResult(
        passed=True,
        exit_code=0,
        stdout="BUILD SUCCESSFUL",
        stderr="",
        duration_ms=250.0,
    )
    with patch("uniexec.platforms.jvm_gradle.JvmGradleBubblewrapRunner.preflight", return_value=(True, [])), patch(
        "uniexec.platforms.jvm_gradle.JvmGradleBubblewrapRunner.run_gradle", return_value=ok_result
    ):
        out_ok = dispatcher.dispatch(
            InvocationRequest(
                capability_id="uniretail.gradle.test",
                origin=InvocationOrigin.CLI,
                identity=ident,
                task_id="ODE-018-PASS",
                parameters={"test_filters": ["com.unicore.uniretail.ui.khata.*"]},
            )
        )
    assert out_ok.status == "COMPLETED"
    assert out_ok.exit_code == 0
    assert out_ok.governance_outcome["policy_status"] == "POLICY_ALLOWED"
    assert out_ok.verification_outcome["verified"] is True
    assert out_ok.watch_anomalies == []
    topics = [e["topic"] for e in out_ok.bus_events]
    assert "invocation.execution_started" in topics
    assert "invocation.verified" in topics
    assert "invocation.completed" in topics

    ledger = AgentTurnLedger(ws / ".unigov" / "turn_ledger.db")
    ok, msg = ledger.verify_turn_integrity(out_ok.turn_id)
    assert ok is True, msg


@pytest.mark.skipif(not UNIRETAIL_ROOT.is_dir(), reason="UniRetail workspace unavailable")
def test_univerify_uniretail_khata_aging_ui_artifacts() -> None:
    created = [
        "app/src/main/java/com/unicore/uniretail/ui/khata/components/KhataAgingBreakdownCard.kt",
        "app/src/test/java/com/unicore/uniretail/ui/khata/KhataStateAgingIntegrationTest.kt",
    ]
    modified = [
        "app/src/main/java/com/unicore/uniretail/ui/khata/KhataState.kt",
        "app/src/main/java/com/unicore/uniretail/ui/khata/KhataBookScreen.kt",
        "app/src/main/java/com/unicore/uniretail/ui/khata/components/CustomerLedgerDetailView.kt",
    ]
    expectations = [
        ArtifactExpectation(relative_path=p, expected_operation=ArtifactOperation.CREATED) for p in created
    ] + [
        ArtifactExpectation(relative_path=p, expected_operation=ArtifactOperation.MODIFIED) for p in modified
    ]
    ctx = TrustedExecutionContext(
        execution_id="inv-ode018-test",
        workspace_id="uniretail-main",
        workspace_root=str(UNIRETAIL_ROOT),
        producer_id="uniforge-live-exec",
    )
    spec = TrustedTaskExpectationSpec(
        task_id="ODE-018-KHATA-UI",
        authorized_by="shoeb_ahmad",
        expected_artifacts=expectations,
    )
    test_ev = TestExecutionEvidence(
        test_evidence_id="te-ode018-1",
        execution_id="inv-ode018-test",
        producer_id="univerify-test-runner",
        test_command="uniforge invoke uniretail.gradle.test",
        framework="gradle-junit",
        workspace_id="uniretail-main",
        exit_code=0,
        status="PASS",
        passed_count=1,
        failed_count=0,
        skipped_count=0,
    )
    bundle = verify_execution_artifacts(
        verification_id="ver-ode018-test",
        exec_context=ctx,
        task_spec=spec,
        test_evidence=test_ev,
    )
    assert bundle.verdict == ArtifactVerificationVerdict.VERIFIED
    assert len(bundle.artifact_records) == 5
    assert bundle.invariant_passed is True
