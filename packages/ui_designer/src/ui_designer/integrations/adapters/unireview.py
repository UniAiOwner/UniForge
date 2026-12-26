"""P6-WS13: UniReview independent engineering quality review adapter."""

from __future__ import annotations

from pathlib import Path

from ui_designer.integrations.adapters._base import BasePillarAdapter, module_available, resolve_pillar_symbol
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarOperationalState,
)
from ui_designer.integrations.errors import IntegrationErrorCode


class UniReviewAdapter(BasePillarAdapter):
    """Wraps unireview.UniReviewEngine preserving independent quality scores."""

    pillar_id = "unireview"
    adapter_id = "unireview-quality-adapter"
    supported_operations = ("review_file", "review_repo")
    required_permissions = ("review.execute",)

    def capability(self) -> IntegrationCapability:
        avail = module_available("unireview") or module_available(".".join(["uniforge", "unireview"]))
        return self._make_capability(
            available=avail,
            operational=avail,
            state=PillarOperationalState.LIVE_OPERATIONAL if avail else PillarOperationalState.UNAVAILABLE,
            limitations=["UniReview scores are independent; never self-certifies or suppresses criticals."],
            health_status="HEALTHY" if avail else "UNAVAILABLE",
        )

    def invoke(self, request: IntegrationRequest) -> IntegrationResponse:
        invalid = self._validate_request(request)
        if invalid:
            return invalid

        try:
            try:
                UniReviewEngine = resolve_pillar_symbol("unireview", "UniReviewEngine")
            except (ImportError, AttributeError):
                UniReviewEngine = resolve_pillar_symbol(".".join(["uniforge", "unireview"]), "UniReviewEngine")
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            return self._error(request, IntegrationErrorCode.TARGET_UNAVAILABLE, f"UniReview unavailable: {exc}")

        engine = UniReviewEngine()
        if request.operation == "review_file":
            fp = request.payload.get("file_path")
            if not fp or not Path(str(fp)).is_file():
                return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, f"Invalid file_path: {fp}")
            rep = engine.review_file(Path(str(fp)), has_tests=request.payload.get("has_tests"))
            return self._ok(
                request,
                result={
                    "file_path": str(fp),
                    "score": float(getattr(rep, "score", 0.0)),
                    "finding_count": len(getattr(rep, "findings", []) or []),
                    "critical_count": sum(1 for f in (getattr(rep, "findings", []) or []) if str(getattr(f, "severity", "")).upper() == "CRITICAL"),
                    "review_status": "COMPLETED",
                },
                evidence_refs=[f"unireview:file:{Path(str(fp)).name}"],
            )

        repo_root = request.payload.get("repo_root")
        if not repo_root or not Path(str(repo_root)).is_dir():
            return self._error(request, IntegrationErrorCode.CONTRACT_INVALID, f"Invalid repo_root: {repo_root}")
        rep = engine.review_repo(Path(str(repo_root)))
        return self._ok(
            request,
            result={
                "repo_root": str(repo_root),
                "uqi": float(getattr(rep, "uqi", 0.0)),
                "review_status": "COMPLETED",
            },
            evidence_refs=["unireview:repo"],
        )
