"""P6-WS06: UniMemory provenance-gated knowledge adapter (zero direct SQLite writes)."""

from __future__ import annotations

from typing import Any, Dict

from ui_designer.integrations.adapters._base import BasePillarAdapter, module_available, resolve_pillar_symbol
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode


class UniMemoryAdapter(BasePillarAdapter):
    """Connects to global memory or an explicitly registry-bound project database."""

    def __init__(self, project_registry: Any | None = None) -> None:
        self.project_registry = project_registry

    pillar_id = "unimemory"
    adapter_id = "unimemory-knowledge-adapter"
    supported_operations = ("recall", "submit_approved_knowledge")
    required_permissions = ("memory.read", "memory.write_approved")

    def capability(self) -> IntegrationCapability:
        avail = module_available("unimemory.engine")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=["Only explicitly approved knowledge with provenance can be submitted."],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        try:
            get_engine = resolve_pillar_symbol("unimemory.engine", "get_engine")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"UniMemory unavailable: {exc}")

        scope_value = request.payload.get("project_scope")
        scope = str(scope_value).strip() if scope_value is not None else ""
        if scope and self.project_registry is None:
            return self._error(
                request,
                IntegrationErrorCode.POLICY_REJECTED,
                "Project-scoped UniMemory access requires an explicitly configured ProjectRegistry.",
            )
        if scope_value is not None and not scope:
            return self._error(
                request,
                IntegrationErrorCode.CONTRACT_INVALID,
                "project_scope must be a non-empty registered project identifier.",
            )

        def open_target():
            return (
                self.project_registry.open_project_engine(scope)
                if scope
                else get_engine()
            )

        if request.operation == "recall":
            query = str(request.payload.get("query", "")).strip()
            if not query:
                return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "query is required")
            top_k = int(request.payload.get("top_k", 5))
            engine = open_target()
            try:
                res = engine.recall(query, project_scope=scope or None, top_k=top_k)
                items = getattr(res, "items", None) or getattr(res, "facts", None) or []
                return self._ok(
                    request,
                    result={"query": query, "hit_count": len(items)},
                    evidence_refs=[f"unimemory:recall:{len(items)}"],
                )
            finally:
                if scope:
                    engine.close()

        # submit_approved_knowledge — strict approval + provenance gate
        approval_status = str(request.policy_context.get("approval_status", "PENDING")).upper()
        if approval_status != "APPROVED":
            return self._error(
                request,
                IntegrationErrorCode.APPROVAL_REQUIRED,
                f"Cannot store unapproved/draft knowledge in UniMemory (approval_status={approval_status}).",
            )
        prov_source = str(request.provenance.get("source_ref", "")).strip()
        if not prov_source:
            return self._error(
                request,
                IntegrationErrorCode.POLICY_REJECTED,
                "Valid provenance source_ref is required before storing knowledge.",
            )

        subject = str(request.payload.get("subject", "")).strip()
        predicate = str(request.payload.get("predicate", "")).strip()
        target_obj = str(request.payload.get("target_object", "")).strip()
        if not subject or not predicate or not target_obj:
            return self._error(
                request,
                IntegrationErrorCode.CONTRACT_INVALID,
                "subject, predicate, and target_object are required.",
            )

        engine = open_target()
        try:
            stored: Dict[str, Any] = engine.store_fact(
                subject,
                predicate,
                target_obj,
                confidence=float(request.payload.get("confidence", 1.0)),
            )
            return self._ok(
                request,
                result={"stored": stored, "provenance": prov_source},
                result_ref=f"unimemory:fact:{subject}",
                evidence_refs=[f"unimemory:fact:{subject}"],
            )
        finally:
            if scope:
                engine.close()
