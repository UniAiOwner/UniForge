"""P7-WS01..WS19: Adversarial Hardening, Security, Concurrency & Determinism Tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from ui_designer import UniUiDesigner
from ui_designer.android.ir import AndroidTargetConfig, GeneratedSourceArtifact, ProjectMode
from ui_designer.android.source_writer import SafeSourceWriter
from ui_designer.android.validation import validate_package_name
from ui_designer.core.contracts import from_json, from_yaml
from ui_designer.core.models import TargetPlatform
from ui_designer.integrations import (
    EcosystemWorkflowOrchestrator,
    IntegrationErrorCode,
    IntegrationOrchestrator,
    IntegrationRequest,
    build_default_integration_registry,
)
from ui_designer.intelligence.visual_reference import VisualReferenceEngine
from ui_designer.visual_qa.baseline import VisualBaselineManager


def test_p7_udc_oversized_and_unsafe_yaml_rejected() -> None:
    huge = '{"a": "' + ("x" * 520_000) + '"}'
    with pytest.raises(ValueError, match="byte limit"):
        from_json(huge)
    with pytest.raises(ValueError, match="byte limit"):
        from_yaml("a: " + ("x" * 520_000))
    with pytest.raises(Exception):
        from_yaml("evil: !!python/object/apply:os.system ['id']")
    with pytest.raises(ValueError):
        from_json('{"x": NaN}')


def test_p7_svg_xxe_doctype_and_script_rejected(tmp_path: Path) -> None:
    eng = VisualReferenceEngine()
    xxe_svg = tmp_path / "xxe.svg"
    xxe_svg.write_text('<!DOCTYPE svg [<!ENTITY x "boom">]><svg width="10" height="10"></svg>', encoding="utf-8")
    with pytest.raises(ValueError, match="DOCTYPE|ENTITY"):
        eng.analyze_file(xxe_svg)

    script_svg = tmp_path / "xss.svg"
    script_svg.write_text('<svg width="10" height="10"><script>alert(1)</script></svg>', encoding="utf-8")
    with pytest.raises(ValueError, match="unsafe script"):
        eng.analyze_file(script_svg)


def test_p7_compiler_validation_and_safe_writer_symlink_protection(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        validate_package_name("com.uniforge..evil")
    with pytest.raises(ValueError):
        validate_package_name("com.class.app")

    writer = SafeSourceWriter()
    out_root = tmp_path / "out"
    out_root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("keep", encoding="utf-8")
    link = out_root / "leak.kt"
    link.symlink_to(outside)

    art = GeneratedSourceArtifact(rel_path="leak.kt", content="evil", sha256="0" * 16, owner_stage="test")
    with pytest.raises(PermissionError, match="escapes root|symlink"):
        writer.write_artifacts(out_root, [art], compilation_id="c1", input_hash="h1", force=True)
    assert outside.read_text(encoding="utf-8") == "keep"


def test_p7_visual_baseline_tampering_rejected(tmp_path: Path) -> None:
    mgr = VisualBaselineManager(tmp_path / "baselines")
    png = tmp_path / "shot.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
    dest = mgr.approve_baseline("home", png, approved_by="qa-lead", reason="initial")
    assert mgr.get_approved_baseline("home") == dest

    # Tamper image bytes -> hash mismatch must fail closed
    dest.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\xff" * 32)
    assert mgr.get_approved_baseline("home") is None


def test_p7_unigov_cross_scope_and_expired_approval_blocked() -> None:
    orch = IntegrationOrchestrator(build_default_integration_registry())

    cross_prop = orch.dispatch(
        IntegrationRequest(
            request_id="req-p7-1",
            correlation_id="corr-p7-1",
            target_pillar="unigov",
            operation="enforce_approval_gate",
            payload={"proposal_id": "prop-B", "scope": "governed_architecture"},
            policy_context={"approval_status": "APPROVED", "approved_proposal_id": "prop-A"},
        )
    )
    assert cross_prop.success is False
    assert cross_prop.error_code == IntegrationErrorCode.AUTHORIZATION_DENIED

    expired = orch.dispatch(
        IntegrationRequest(
            request_id="req-p7-2",
            correlation_id="corr-p7-1",
            target_pillar="unigov",
            operation="enforce_approval_gate",
            payload={"proposal_id": "prop-A", "scope": "governed_architecture"},
            policy_context={"approval_status": "APPROVED", "expired": True},
        )
    )
    assert expired.success is False
    assert expired.error_code == IntegrationErrorCode.APPROVAL_REJECTED


def test_p7_unibus_nested_secret_and_idempotency_mutation_rejected(tmp_path: Path) -> None:
    orch = IntegrationOrchestrator(build_default_integration_registry())

    nested_secret = orch.dispatch(
        IntegrationRequest(
            request_id="req-p7-3",
            correlation_id="corr-p7-2",
            target_pillar="unibus",
            operation="publish_event",
            payload={
                "topic": "ui.audit.completed",
                "data": {"meta": {"nested_list": [{"token": "leak-me"}]}},
                "db_path": str(tmp_path / "bus.db"),
            },
        )
    )
    assert nested_secret.success is False
    assert nested_secret.error_code == IntegrationErrorCode.POLICY_REJECTED

    r1 = orch.dispatch(
        IntegrationRequest(
            request_id="req-p7-4",
            correlation_id="corr-p7-3",
            idempotency_key="idem-p7",
            target_pillar="unigov",
            operation="submit_proposal",
            payload={"proposal_id": "prop-1"},
        )
    )
    assert r1.success is True
    r2 = orch.dispatch(
        IntegrationRequest(
            request_id="req-p7-5",
            correlation_id="corr-p7-3",
            idempotency_key="idem-p7",
            target_pillar="unigov",
            operation="submit_proposal",
            payload={"proposal_id": "prop-2-mutated"},
        )
    )
    assert r2.success is False
    assert r2.error_code == IntegrationErrorCode.INTEGRITY_FAILURE


def test_p7_determinism_concurrency_and_partial_failure_preservation(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    ctx = designer.build_product_context("Retail POS billing", project_name="UniRetail", platforms=[TargetPlatform.ANDROID])
    ds = designer.generate_design_system(ctx)
    bundle = designer.compose(ctx, ds).contracts[0]

    def _run_compile(idx: int) -> str:
        out_dir = tmp_path / f"run_{idx}"
        res = designer.generate_android(
            designer.compose(ctx, ds),
            ds,
            out_dir,
            AndroidTargetConfig(mode=ProjectMode.NEW, package_name="com.uniforge.uniretail", application_id="com.uniforge.uniretail"),
            force=True,
        )
        return res.compilation_id

    with ThreadPoolExecutor(max_workers=2) as pool:
        cids = list(pool.map(_run_compile, [1, 2]))
    assert cids[0] == cids[1]

    # Workflow load_report symlink protection
    wf = EcosystemWorkflowOrchestrator(build_default_integration_registry(), state_dir=tmp_path / "wf")
    with pytest.raises(ValueError):
        wf.load_report("../escape")
    rep = wf.execute_workflow(bundle, tmp_path / "wf_out", governed=False, enable_optional=False)
    assert rep.overall_status == "PASS"
