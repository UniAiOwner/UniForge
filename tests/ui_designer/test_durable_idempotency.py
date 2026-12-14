"""Adversarial crash-restart durability tests for IntegrationOrchestrator (F-04)."""

from __future__ import annotations

from pathlib import Path

from uniforge.ui_designer.integrations.contracts import IntegrationRequest, IntegrationResponse
from uniforge.ui_designer.integrations.errors import IntegrationErrorCode
from uniforge.ui_designer.integrations.orchestrator import IntegrationOrchestrator
from uniforge.ui_designer.integrations.registry import IntegrationRegistry


class _CountingAdapter:
    pillar_id = "unigov"

    def __init__(self) -> None:
        self.calls = 0

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        self.calls += 1
        return IntegrationResponse(
            success=True,
            target_pillar=request.target_pillar,
            operation=request.operation,
            correlation_id=request.correlation_id,
            request_id=request.request_id,
            result={"invocation_count": self.calls},
        )


def test_durable_idempotency_survives_orchestrator_restart(tmp_path: Path) -> None:
    db_path = tmp_path / "idem.db"
    adapter1 = _CountingAdapter()
    reg1 = IntegrationRegistry()
    reg1.register(adapter1)
    orch1 = IntegrationOrchestrator(reg1, idempotency_db_path=db_path)

    req = IntegrationRequest(
        request_id="req-001",
        correlation_id="corr-001",
        target_pillar="unigov",
        operation="gate_check",
        payload={"task": "T-1"},
        idempotency_key="idem-key-001",
    )
    r1 = orch1.dispatch(req)
    assert r1.success is True
    assert adapter1.calls == 1

    # Simulate process restart with a brand-new orchestrator & adapter instance
    adapter2 = _CountingAdapter()
    reg2 = IntegrationRegistry()
    reg2.register(adapter2)
    orch2 = IntegrationOrchestrator(reg2, idempotency_db_path=db_path)

    r2 = orch2.dispatch(req)
    assert r2.success is True
    assert r2.result["invocation_count"] == 1
    assert adapter2.calls == 0

    # Mutated payload with same idempotency_key must fail closed after restart
    mutated = IntegrationRequest(
        request_id="req-002",
        correlation_id="corr-001",
        target_pillar="unigov",
        operation="gate_check",
        payload={"task": "T-TAMPERED"},
        idempotency_key="idem-key-001",
    )
    r3 = orch2.dispatch(mutated)
    assert r3.success is False
    assert r3.error_code == IntegrationErrorCode.INTEGRITY_FAILURE
    assert adapter2.calls == 0
