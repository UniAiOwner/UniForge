"""Shared base helpers for P6 pillar adapters (zero duplicated response/error plumbing)."""

from __future__ import annotations

import importlib
from typing import Any, Dict, List, Optional

from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode, is_retryable_error


def module_available(module_name: str) -> bool:
    try:
        importlib.import_module(module_name)
        return True
    except (ImportError, OSError, RuntimeError):
        return False


def resolve_pillar_symbol(module_name: str, symbol_name: str) -> Any:
    """Resolve a symbol from an external pillar dynamically via importlib."""
    module = importlib.import_module(module_name)
    return getattr(module, symbol_name)


class BasePillarAdapter:
    """Base helper enforcing version, operation, and error normalization."""

    pillar_id: str = "base"
    adapter_id: str = "base-adapter"
    contract_version: str = "1.0"
    supported_operations: tuple[str, ...] = ()
    required_permissions: tuple[str, ...] = ()

    def _validate_request(self, request: IntegrationRequest) -> IntegrationResponse | None:
        if request.target_pillar != self.pillar_id:
            return self._error(
                request,
                IntegrationErrorCode.CONTRACT_INVALID,
                f"Target pillar mismatch: expected '{self.pillar_id}', got '{request.target_pillar}'.",
            )
        if request.contract_version != self.contract_version:
            return self._error(
                request,
                IntegrationErrorCode.CONTRACT_INVALID,
                f"Unsupported contract_version '{request.contract_version}' (expected '{self.contract_version}').",
            )
        if request.operation not in self.supported_operations:
            return self._error(
                request,
                IntegrationErrorCode.CAPABILITY_UNSUPPORTED,
                f"Unsupported operation '{request.operation}' for pillar '{self.pillar_id}'.",
            )
        return None

    def _ok(
        self,
        request: IntegrationRequest,
        *,
        result: Optional[Dict[str, Any]] = None,
        result_ref: Optional[str] = None,
        evidence_refs: Optional[List[str]] = None,
        limitations: Optional[List[str]] = None,
    ) -> IntegrationResponse:
        return IntegrationResponse(
            success=True,
            target_pillar=self.pillar_id,
            operation=request.operation,
            correlation_id=request.correlation_id,
            request_id=request.request_id,
            result=result or {},
            result_ref=result_ref,
            evidence_refs=evidence_refs or [],
            limitations=limitations or [],
            provenance=dict(request.provenance),
        )

    def _error(
        self,
        request: IntegrationRequest,
        code: IntegrationErrorCode,
        detail: str,
        *,
        result: Optional[Dict[str, Any]] = None,
        limitations: Optional[List[str]] = None,
    ) -> IntegrationResponse:
        return IntegrationResponse(
            success=False,
            target_pillar=self.pillar_id,
            operation=request.operation,
            correlation_id=request.correlation_id,
            request_id=request.request_id,
            result=result or {},
            error_code=code,
            error_detail=detail,
            retryable=is_retryable_error(code),
            limitations=limitations or [],
            provenance=dict(request.provenance),
        )

    def _make_capability(
        self,
        *,
        available: bool,
        operational: bool,
        state: PillarOperationalState,
        limitations: Optional[List[str]] = None,
        health_status: str = "HEALTHY",
    ) -> IntegrationCapability:
        return IntegrationCapability(
            pillar_id=self.pillar_id,
            adapter_id=self.adapter_id,
            contract_version=self.contract_version,
            available=available,
            operational=operational,
            operational_state=state,
            supported_operations=list(self.supported_operations),
            required_permissions=list(self.required_permissions),
            limitations=limitations or [],
            health_status=health_status,
        )
