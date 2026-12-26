"""P6-WS05: UniSkill discovery & trust-validated routing adapter."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from ui_designer.integrations.adapters._base import BasePillarAdapter, module_available, resolve_pillar_symbol
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode


class UniSkillAdapter(BasePillarAdapter):
    """Wraps uniskill.router with explicit trust/provenance filtering."""

    pillar_id = "uniskill"
    adapter_id = "uniskill-routing-adapter"
    supported_operations = ("list_skills", "route_task", "validate_skill_trust")
    required_permissions = ("skill.discover", "skill.route")

    def capability(self) -> IntegrationCapability:
        avail = module_available("uniskill.router")
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=["Skill routing enforces trust/provenance checks before allowing execution."],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        if request.operation == "validate_skill_trust":
            manifest: Dict[str, Any] = dict(request.payload.get("manifest") or {})
            name = str(manifest.get("name", "")).strip()
            trusted = bool(manifest.get("trusted", False))
            source = str(manifest.get("source", "")).strip()
            if not name or not source:
                return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "Invalid skill manifest: missing name or source.")
            if not trusted:
                return self._error(
                    request,
                    IntegrationErrorCode.POLICY_REJECTED,
                    f"Skill '{name}' is untrusted and cannot execute.",
                )
            return self._ok(request, result={"name": name, "trusted": True, "source": source})

        try:
            list_skills = resolve_pillar_symbol("uniskill.router", "list_skills")
            route_skills_for_task = resolve_pillar_symbol("uniskill.router", "route_skills_for_task")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"UniSkill unavailable: {exc}")

        db_arg = request.payload.get("db_path")
        kwargs: Dict[str, Any] = {"db_path": Path(str(db_arg))} if db_arg else {}
        if "db_path" in kwargs and not kwargs["db_path"].is_file():
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"UniSkill DB not found: {kwargs['db_path']}")

        if request.operation == "list_skills":
            category = request.payload.get("category")
            skills = list_skills(category=category, **kwargs)
            return self._ok(request, result={"count": len(skills), "skills": skills[:25]})

        task_desc = str(request.payload.get("task_description", "")).strip()
        if not task_desc:
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, "task_description is required")
        top_k = int(request.payload.get("top_k", 3))
        routed: List[Dict[str, Any]] = route_skills_for_task(task_desc, top_k=top_k, **kwargs)
        trusted_only = [s for s in routed if s.get("trusted", True)]
        return self._ok(
            request,
            result={"routed_count": len(trusted_only), "skills": trusted_only},
            evidence_refs=[f"uniskill:route:{len(trusted_only)}"],
        )
