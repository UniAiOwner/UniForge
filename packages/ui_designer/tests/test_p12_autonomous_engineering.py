"""Comprehensive P12 Autonomous Application Engineering Engine tests (unit + adversarial)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ui_designer.autonomous import (
    ApplicationBrief,
    AutonomousEngineeringOrchestrator,
    AutonomousGenerationEngine,
    AutonomousVerificationEngine,
    AutonomyLevel,
    EngineeringExecutionState,
    EngineeringWorkItem,
    GenerationRequest,
    GovernanceController,
    GovernanceSecurityError,
    RequirementsIntelligenceEngine,
    topological_sort_work_items,
)
from ui_designer.core.designer import UniUiDesigner
from ui_designer.design_intelligence.style_gate import ProjectStyleContract, save_style_lock


def _sample_brief() -> ApplicationBrief:
    return ApplicationBrief(
        app_name="UniField",
        package_name="com.uniforge.unifield",
        domain="field_operations",
        purpose="Offline-first field operations task tracking and dispatch.",
        screen_names=["Dashboard", "Task List", "Settings"],
        navigation_flows=["Dashboard -> Task List", "Dashboard -> Settings"],
    )


def test_requirements_intelligence_rejects_bad_package_injection_and_contradictions() -> None:
    engine = RequirementsIntelligenceEngine()
    bad_brief = ApplicationBrief(
        app_name="Bad; rm -rf /",
        package_name="InvalidPackage",
        purpose="Manage tasks",
        screen_names=["Home"],
        navigation_flows=["Home -> NonExistent"],
    )
    reqs, errors = engine.analyze(bad_brief)
    assert any("Invalid Android package_name" in e for e in errors)
    assert any("disallowed shell control characters" in e for e in errors)
    assert any("Contradictory navigation flow" in e for e in errors)
    assert any(r.blocked_reason for r in reqs)


def test_topological_sort_rejects_dependency_cycles() -> None:
    items = [
        EngineeringWorkItem(
            work_item_id="A",
            stage=EngineeringExecutionState.CREATED,
            title="A",
            dependencies=["B"],
        ),
        EngineeringWorkItem(
            work_item_id="B",
            stage=EngineeringExecutionState.GENERATION,
            title="B",
            dependencies=["A"],
        ),
    ]
    with pytest.raises(ValueError, match="cycle"):
        topological_sort_work_items(items)


def test_generation_idempotency_and_user_file_preservation(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    brief = _sample_brief()
    plan = designer.plan_application_from_brief(brief)
    ws = tmp_path / "app_ws"
    ws.mkdir()
    user_file = ws / "CUSTOM_NOTES.md"
    user_file.write_text("User owned note", encoding="utf-8")

    gen = AutonomousGenerationEngine()
    req = GenerationRequest(
        run_id="run-test",
        workspace_dir=str(ws),
        contract=plan.application_contract,
        input_checksum="abc123",
    )
    m1 = gen.generate(req)
    assert m1.reused_without_rewrite is False
    assert "CUSTOM_NOTES.md" in m1.preserved_user_files
    assert user_file.read_text(encoding="utf-8") == "User owned note"

    m2 = gen.generate(req)
    assert m2.reused_without_rewrite is True


def test_orchestrator_autonomy_levels_cancel_resume_and_idempotency(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    brief = _sample_brief()

    plan_ws = tmp_path / "plan_only"
    plan_run = designer.run_autonomous_engineering(
        brief, plan_ws, autonomy_level=AutonomyLevel.LEVEL_1_PLAN
    )
    assert plan_run.state == EngineeringExecutionState.COMPLETED
    assert plan_run.source_manifest is None

    full_ws = tmp_path / "full_ws"
    save_style_lock(full_ws, ProjectStyleContract(project_name=brief.app_name))
    r1 = designer.run_autonomous_engineering(brief, full_ws, autonomy_level=AutonomyLevel.LEVEL_4_CERTIFY)
    assert r1.state == EngineeringExecutionState.COMPLETED_WITH_WARNINGS
    assert r1.certification is not None
    assert r1.certification.verdict == "P12_CONDITIONAL_PASS"

    # Idempotent reuse
    r2 = designer.run_autonomous_engineering(brief, full_ws, autonomy_level=AutonomyLevel.LEVEL_4_CERTIFY)
    assert any(e.event_type == "IDEMPOTENT_REUSE" for e in r2.events)

    # Cancel prevents resume
    orch = AutonomousEngineeringOrchestrator()
    cancelled = orch.cancel_run(full_ws)
    assert cancelled.state == EngineeringExecutionState.CANCELLED
    resumed = orch.resume_run(full_ws)
    assert resumed.state == EngineeringExecutionState.CANCELLED


def test_tampered_artifact_checksum_causes_build_fail(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    brief = _sample_brief()
    plan = designer.plan_application_from_brief(brief)
    ws = tmp_path / "tamper_ws"
    manifest = AutonomousGenerationEngine().generate(
        GenerationRequest(
            run_id="run-tamper",
            workspace_dir=str(ws),
            contract=plan.application_contract,
            input_checksum="sha1",
        )
    )
    first_art = ws / manifest.artifacts[0].relative_path
    first_art.write_text("// tampered", encoding="utf-8")

    build_res = AutonomousVerificationEngine().verify_build(ws, manifest, run_real_gradle=False)
    assert build_res.status.value == "BUILD_FAIL"
    assert "Checksum mismatch" in build_res.details


def test_governance_security_boundaries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    gov = GovernanceController()
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")

    with pytest.raises(GovernanceSecurityError, match="escapes"):
        gov.validate_workspace_path(ws, outside)

    link = ws / "sym.txt"
    link.symlink_to(outside)
    with pytest.raises(GovernanceSecurityError, match="Symlink"):
        gov.validate_workspace_path(ws, link)

    with pytest.raises(GovernanceSecurityError, match="allowlist"):
        gov.run_bounded_command(["bash", "-c", "echo hi"], cwd=ws)

    for act in ("git_commit", "git_push", "prod_deploy"):
        with pytest.raises(GovernanceSecurityError, match="human approval"):
            gov.check_approval_boundary(act)

    monkeypatch.setenv("UNIFORGE_TEST_SECRET_TOKEN", "super_secret_value_123")
    assert "[REDACTED]" in gov.redact_secrets("token=super_secret_value_123")
    assert "super_secret_value_123" not in gov.redact_secrets("token=super_secret_value_123")
