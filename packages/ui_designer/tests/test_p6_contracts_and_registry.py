"""P6-WS02..WS06: Contract, Registry, Error Taxonomy, UniGov, UniSkill & UniMemory tests."""

from __future__ import annotations

from pathlib import Path

from ui_designer.integrations import (
    IntegrationErrorCode,
    IntegrationOrchestrator,
    IntegrationRegistry,
    IntegrationRequest,
    UniGovAdapter,
    UniMemoryAdapter,
    UniSkillAdapter,
    build_default_integration_registry,
    is_retryable_error,
)


def _req(pillar: str, op: str, payload: dict | None = None, **kw) -> IntegrationRequest:
    return IntegrationRequest(
        request_id=kw.get("request_id", "req-test-001"),
        correlation_id=kw.get("correlation_id", "corr-test-001"),
        idempotency_key=kw.get("idempotency_key"),
        target_pillar=pillar,
        operation=op,
        contract_version=kw.get("contract_version", "1.0"),
        payload=payload or {},
        provenance=kw.get("provenance", {}),
        policy_context=kw.get("policy_context", {}),
    )


def test_registry_has_all_11_adapters_and_separates_unregistered() -> None:
    reg = build_default_integration_registry()
    assert len(reg.list_pillars()) == 11
    missing = reg.inspect("nonexistent_pillar")
    assert missing.available is False
    assert missing.operational is False


def test_non_retryable_errors_never_retry() -> None:
    assert is_retryable_error(IntegrationErrorCode.AUTHORIZATION_DENIED) is False
    assert is_retryable_error(IntegrationErrorCode.APPROVAL_REQUIRED) is False
    assert is_retryable_error(IntegrationErrorCode.POLICY_REJECTED) is False
    assert is_retryable_error(IntegrationErrorCode.TIMEOUT) is True


def test_orchestrator_idempotency_and_contract_validation() -> None:
    reg = IntegrationRegistry()
    reg.register(UniGovAdapter())
    orch = IntegrationOrchestrator(reg)

    bad_ver = orch.dispatch(_req("unigov", "submit_proposal", {"proposal_id": "p1"}, contract_version="9.9"))
    assert bad_ver.success is False
    assert bad_ver.error_code == IntegrationErrorCode.CONTRACT_INVALID

    r1 = orch.dispatch(_req("unigov", "submit_proposal", {"proposal_id": "p1"}, idempotency_key="idem-1"))
    r2 = orch.dispatch(_req("unigov", "submit_proposal", {"proposal_id": "p1"}, idempotency_key="idem-1"))
    assert r1.success is True
    assert r1.timestamp == r2.timestamp


def test_unigov_approval_gates_fail_closed() -> None:
    reg = build_default_integration_registry()
    orch = IntegrationOrchestrator(reg)

    sub = orch.dispatch(_req("unigov", "submit_proposal", {"proposal_id": "prop-1"}))
    assert sub.result["auto_approved"] is False
    assert sub.result["approval_status"] == "PENDING"

    pending = orch.dispatch(_req("unigov", "enforce_approval_gate", {"proposal_id": "prop-1"}))
    assert pending.success is False
    assert pending.error_code == IntegrationErrorCode.APPROVAL_REQUIRED

    rejected = orch.dispatch(
        _req("unigov", "enforce_approval_gate", {"proposal_id": "prop-1"}, policy_context={"approval_status": "REJECTED"})
    )
    assert rejected.success is False
    assert rejected.error_code == IntegrationErrorCode.APPROVAL_REJECTED

    approved = orch.dispatch(
        _req("unigov", "enforce_approval_gate", {"proposal_id": "prop-1"}, policy_context={"approval_status": "APPROVED"})
    )
    assert approved.success is True
    assert approved.result["approved"] is True


def test_uniskill_trust_validation_blocks_untrusted_skill() -> None:
    orch = IntegrationOrchestrator(build_default_integration_registry())
    untrusted = orch.dispatch(
        _req("uniskill", "validate_skill_trust", {"manifest": {"name": "evil", "source": "http://x", "trusted": False}})
    )
    assert untrusted.success is False
    assert untrusted.error_code == IntegrationErrorCode.POLICY_REJECTED

    trusted = orch.dispatch(
        _req("uniskill", "validate_skill_trust", {"manifest": {"name": "compose", "source": "local", "trusted": True}})
    )
    assert trusted.success is True


def test_unimemory_blocks_unapproved_and_stores_approved_in_isolated_db(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(tmp_path / "brain.db"))
    orch = IntegrationOrchestrator(build_default_integration_registry())

    unapproved = orch.dispatch(
        _req(
            "unimemory",
            "submit_approved_knowledge",
            {"subject": "UniRetail", "predicate": "uses_pattern", "target_object": "POS"},
            provenance={"source_ref": "udc-1"},
            policy_context={"approval_status": "PENDING"},
        )
    )
    assert unapproved.success is False
    assert unapproved.error_code == IntegrationErrorCode.APPROVAL_REQUIRED

    no_prov = orch.dispatch(
        _req(
            "unimemory",
            "submit_approved_knowledge",
            {"subject": "UniRetail", "predicate": "uses_pattern", "target_object": "POS"},
            policy_context={"approval_status": "APPROVED"},
        )
    )
    assert no_prov.success is False
    assert no_prov.error_code == IntegrationErrorCode.POLICY_REJECTED

    ok = orch.dispatch(
        _req(
            "unimemory",
            "submit_approved_knowledge",
            {"subject": "UniRetail", "predicate": "uses_pattern", "target_object": "POS"},
            provenance={"source_ref": "udc-1"},
            policy_context={"approval_status": "APPROVED"},
        )
    )
    assert ok.success is True
    assert isinstance(UniMemoryAdapter(), UniMemoryAdapter)
    assert isinstance(UniSkillAdapter(), UniSkillAdapter)
