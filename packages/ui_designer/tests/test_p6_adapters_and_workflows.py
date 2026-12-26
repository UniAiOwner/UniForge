"""P6-WS07..WS18: Remaining adapter, adversarial, workflow & CLI tests."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from ui_designer import UniUiDesigner
from ui_designer.cli import ui_app
from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import TargetPlatform
from ui_designer.integrations import (
    EcosystemWorkflowOrchestrator,
    IntegrationErrorCode,
    IntegrationOrchestrator,
    IntegrationRequest,
    build_default_integration_registry,
)

runner = CliRunner()


def _sample_udc() -> UniDesignContract:
    designer = UniUiDesigner()
    ctx = designer.build_product_context(
        "Offline-first retail POS billing and GST receipt",
        project_name="UniRetail",
        platforms=[TargetPlatform.ANDROID],
    )
    ds = designer.generate_design_system(ctx)
    return designer.compose(ctx, ds).contracts[0]


def test_univerify_uniexec_unibus_uniwatch_and_review_adapters(tmp_path: Path) -> None:
    orch = IntegrationOrchestrator(build_default_integration_registry())

    # UniVerify bounds pass & fail
    ok_b = orch.dispatch(
        IntegrationRequest(
            request_id="req-1",
            correlation_id="corr-1",
            target_pillar="univerify",
            operation="verify_bounds",
            payload={"buffer_size": 10, "min_index": 0, "max_index": 9},
        )
    )
    assert ok_b.success is True

    bad_b = orch.dispatch(
        IntegrationRequest(
            request_id="req-2",
            correlation_id="corr-1",
            target_pillar="univerify",
            operation="verify_bounds",
            payload={"buffer_size": 4, "min_index": 0, "max_index": 9},
        )
    )
    assert bad_b.success is False
    assert bad_b.error_code == IntegrationErrorCode.VERIFICATION_FAILED

    # UniExec policy rejection
    rej = orch.dispatch(
        IntegrationRequest(
            request_id="req-3",
            correlation_id="corr-1",
            target_pillar="uniexec",
            operation="execute_manifest",
            payload={"action": "lint"},
            policy_context={"sandbox_allowed": False},
        )
    )
    assert rej.success is False
    assert rej.error_code == IntegrationErrorCode.POLICY_REJECTED

    # UniBus secret field rejection & valid bounded publish
    sec = orch.dispatch(
        IntegrationRequest(
            request_id="req-4",
            correlation_id="corr-1",
            target_pillar="unibus",
            operation="publish_event",
            payload={"topic": "ui.test", "data": {"secret": "abc"}, "db_path": str(tmp_path / "bus.db")},
        )
    )
    assert sec.success is False
    assert sec.error_code == IntegrationErrorCode.POLICY_REJECTED

    pub = orch.dispatch(
        IntegrationRequest(
            request_id="req-5",
            correlation_id="corr-1",
            idempotency_key="evt-1",
            target_pillar="unibus",
            operation="publish_event",
            payload={"topic": "ui.design.completed", "data": {"ok": True}, "db_path": str(tmp_path / "bus.db")},
        )
    )
    assert pub.success is True

    # UniWatch read-only drift check
    sample = tmp_path / "sample.py"
    sample.write_text("x = 1\n", encoding="utf-8")
    drift = orch.dispatch(
        IntegrationRequest(
            request_id="req-6",
            correlation_id="corr-1",
            target_pillar="uniwatch",
            operation="check_drift",
            payload={"file_path": str(sample), "expected_hash": "0000000000000000"},
        )
    )
    assert drift.success is True
    assert drift.result["drifted"] is True
    assert drift.result["mutated"] is False

    # Sovereign Triad, Deliberation, UniReview, Screen Studio
    triad = orch.dispatch(
        IntegrationRequest(
            request_id="req-7",
            correlation_id="corr-1",
            target_pillar="sovereign_triad",
            operation="audit_target",
            payload={"target_path": str(sample)},
        )
    )
    assert triad.success is True
    assert triad.result["self_approved"] is False

    delib = orch.dispatch(
        IntegrationRequest(
            request_id="req-8",
            correlation_id="corr-1",
            target_pillar="deliberation",
            operation="deliberate",
            payload={"topic": "Adaptive navigation", "spec_or_code": "Use NavigationRail on tablet"},
        )
    )
    assert delib.success is True
    assert delib.result["authorization_granted"] is False

    ur = orch.dispatch(
        IntegrationRequest(
            request_id="req-9",
            correlation_id="corr-1",
            target_pillar="unireview",
            operation="review_file",
            payload={"file_path": str(sample), "has_tests": True},
        )
    )
    assert ur.success is True
    assert ur.result["review_status"] == "COMPLETED"

    ss_bad = orch.dispatch(
        IntegrationRequest(
            request_id="req-10",
            correlation_id="corr-1",
            target_pillar="screen_studio",
            operation="extract_blueprint",
            payload={"screen_path": str(tmp_path / "missing.kt")},
        )
    )
    assert ss_bad.success is False
    assert ss_bad.error_code == IntegrationErrorCode.CONTRACT_INVALID


def test_e2e_workflows_standalone_and_governed(tmp_path: Path) -> None:
    reg = build_default_integration_registry()
    wf = EcosystemWorkflowOrchestrator(reg, state_dir=tmp_path / "wf_state")
    udc = _sample_udc()

    # Scenario B1: Governed blocked when PENDING
    blocked = wf.execute_workflow(udc, tmp_path / "out_blocked", governed=True, approval_status="PENDING")
    assert blocked.overall_status == "BLOCKED_BY_GOVERNANCE"
    assert not (tmp_path / "out_blocked" / "generated").exists()

    # Scenario A/B2: Governed approved runs P4 + P2
    out_ok = tmp_path / "out_ok"
    passed = wf.execute_workflow(
        udc,
        out_ok,
        governed=True,
        approval_status="APPROVED",
        enable_optional=False,
    )
    assert passed.overall_status == "PASS"
    assert (out_ok / "generated" / "compiler_manifest.json").is_file()
    loaded = wf.load_report(passed.workflow_id)
    assert loaded is not None and loaded.workflow_id == passed.workflow_id


def test_p6_cli_integrations_and_workflow_commands(tmp_path: Path) -> None:
    res_list = runner.invoke(ui_app, ["integrations", "list", "--json"])
    assert res_list.exit_code == 0, res_list.output
    data = json.loads(res_list.output)
    assert len(data) == 11

    res_health = runner.invoke(ui_app, ["integrations", "health", "--json"])
    assert res_health.exit_code == 0, res_health.output
    assert json.loads(res_health.output)["total_registered"] == 11

    udc_path = tmp_path / "udc.json"
    udc_path.write_text(_sample_udc().model_dump_json(indent=2), encoding="utf-8")

    res_plan = runner.invoke(ui_app, ["workflow", "plan", "--contract", str(udc_path), "--governed", "--json"])
    assert res_plan.exit_code == 0, res_plan.output
    assert json.loads(res_plan.output)["governed"] is True

    state_dir = tmp_path / "wf_state"
    res_exec = runner.invoke(
        ui_app,
        [
            "workflow",
            "execute",
            "--contract",
            str(udc_path),
            "--output",
            str(tmp_path / "gen"),
            "--no-optional",
            "--state-dir",
            str(state_dir),
            "--json",
        ],
    )
    assert res_exec.exit_code == 0, res_exec.output
    wf_id = json.loads(res_exec.output)["workflow_id"]

    res_stat = runner.invoke(ui_app, ["workflow", "status", "--workflow-id", wf_id, "--state-dir", str(state_dir), "--json"])
    assert res_stat.exit_code == 0, res_stat.output
    assert json.loads(res_stat.output)["overall_status"] == "PASS"


def test_unimemory_adapter_requires_registry_for_project_scope(tmp_path: Path) -> None:
    from unimemory.project_intelligence.registry import ProjectRegistry

    from ui_designer.integrations.adapters.unimemory import UniMemoryAdapter

    request = IntegrationRequest(
        request_id="req-memory-scope",
        correlation_id="corr-memory-scope",
        target_pillar="unimemory",
        operation="submit_approved_knowledge",
        payload={
            "project_scope": "project-a",
            "subject": "ScopedSubject",
            "predicate": "RELATES_TO",
            "target_object": "ScopedObject",
        },
        policy_context={"approval_status": "APPROVED"},
        provenance={"source_ref": "test:approved-evidence"},
    )

    unbound = UniMemoryAdapter().invoke(request)
    assert unbound.success is False
    assert unbound.error_code == IntegrationErrorCode.POLICY_REJECTED

    registry = ProjectRegistry(storage_root=tmp_path / "upis")
    registry.register_project("project-a", tmp_path / "project-a")
    adapter = UniMemoryAdapter(project_registry=registry)
    stored = adapter.invoke(request)
    assert stored.success is True

    project_engine = registry.open_project_engine("project-a")
    try:
        facts = project_engine.semantic.get_local_neighborhood(["ScopedSubject"])
        assert facts == [("ScopedSubject", "ScopedObject", 1.0)]
    finally:
        project_engine.close()
