"""P6-WS04: UniGov governance, invariant, and fail-closed approval gate adapter."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from ui_designer.integrations.adapters._base import BasePillarAdapter, module_available, resolve_pillar_symbol
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode

GOVERNANCE_SENSITIVE_SCOPES = frozenset(
    {
        "security_ui",
        "permission_policy",
        "privacy_behavior",
        "approved_tokens",
        "accessibility_policy",
        "production_release",
        "governed_architecture",
    }
)


class UniGovAdapter(BasePillarAdapter):
    """Bridges to unigov.auditor & unigov.sentinel with fail-closed approval enforcement."""

    pillar_id = "unigov"
    adapter_id = "unigov-governance-adapter"
    supported_operations = (
        "check_ecosystem_sync",
        "check_file_invariants",
        "submit_proposal",
        "query_approval",
        "enforce_approval_gate",
    )
    required_permissions = ("governance.read", "governance.gate")

    def __init__(self, approval_store: Optional[Dict[str, str]] = None) -> None:
        self._proposals: Dict[str, str] = dict(approval_store or {})

    def capability(self) -> IntegrationCapability:
        avail = module_available("unigov.auditor") and module_available("unigov.sentinel")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=[
                "unigov.auditor/sentinel provide live sync & file-invariant checks; "
                "approval state requires explicit governance decision (never auto-approved)."
            ],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        op = request.operation
        if op == "submit_proposal":
            pid = str(request.payload.get("proposal_id") or request.request_id)
            self._proposals.setdefault(pid, "PENDING")
            return self._ok(
                request,
                result={"proposal_id": pid, "approval_status": self._proposals[pid], "auto_approved": False},
                result_ref=f"unigov:proposal:{pid}",
            )

        if op == "query_approval":
            pid = str(request.payload.get("proposal_id", "")).strip()
            if not pid:
                return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "proposal_id is required")
            status = str(request.policy_context.get("approval_status") or self._proposals.get(pid, "PENDING")).upper()
            return self._ok(request, result={"proposal_id": pid, "approval_status": status})

        if op == "enforce_approval_gate":
            scope = str(request.payload.get("scope", "governed_architecture"))
            pid = str(request.payload.get("proposal_id") or request.request_id)
            if request.policy_context.get("expired") or request.policy_context.get("revoked"):
                return self._error(
                    request,
                    IntegrationErrorCode.APPROVAL_REJECTED,
                    f"UniGov approval for '{pid}' is expired or revoked.",
                    result={"approved": False, "proposal_id": pid, "status": "EXPIRED_OR_REVOKED"},
                )
            bound_pid = request.policy_context.get("approved_proposal_id")
            if bound_pid is not None and str(bound_pid) != pid:
                return self._error(
                    request,
                    IntegrationErrorCode.AUTHORIZATION_DENIED,
                    f"Approval bound to proposal '{bound_pid}', cannot reuse for '{pid}'.",
                )
            bound_scope = request.policy_context.get("approved_scope")
            if bound_scope is not None and str(bound_scope) != scope:
                return self._error(
                    request,
                    IntegrationErrorCode.AUTHORIZATION_DENIED,
                    f"Approval bound to scope '{bound_scope}', cannot reuse for '{scope}'.",
                )
            status = str(request.policy_context.get("approval_status") or self._proposals.get(pid, "PENDING")).upper()
            if status == "APPROVED":
                return self._ok(
                    request,
                    result={"approved": True, "proposal_id": pid, "scope": scope, "status": "APPROVED"},
                    evidence_refs=[f"unigov:approval:{pid}"],
                )
            code = IntegrationErrorCode.APPROVAL_REJECTED if status in {"REJECTED", "REVOKED", "EXPIRED"} else IntegrationErrorCode.APPROVAL_REQUIRED
            return self._error(
                request,
                code,
                f"UniGov gate blocked scope '{scope}' (proposal '{pid}' status={status}).",
                result={"approved": False, "proposal_id": pid, "status": status},
            )

        try:
            check_ecosystem_sync = resolve_pillar_symbol("unigov.auditor", "check_ecosystem_sync")
            check_file_invariants = resolve_pillar_symbol("unigov.sentinel", "check_file_invariants")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"UniGov unavailable: {exc}")

        if op == "check_ecosystem_sync":
            project = str(request.payload.get("project_name", "UniForge")).strip() or "UniForge"
            alerts = check_ecosystem_sync(project)
            return self._ok(request, result={"project": project, "alerts": alerts, "alert_count": len(alerts)})

        file_path = request.payload.get("file_path")
        if not file_path:
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "file_path is required")
        p = Path(str(file_path))
        if not p.is_file():
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, f"File does not exist: {p}")
        rel = str(request.payload.get("rel_path") or p.name)
        violations = check_file_invariants(p, rel)
        return self._ok(
            request,
            result={
                "file_path": str(p),
                "violation_count": len(violations),
                "violations": [str(v) for v in violations],
            },
            evidence_refs=[f"unigov:sentinel:{p.name}"],
        )
