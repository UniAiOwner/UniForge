"""P6 UniForge Ecosystem Integration Package."""

from ui_designer.integrations.adapters import (
    DeliberationAdapter,
    ScreenStudioAdapter,
    SovereignTriadAdapter,
    UniBusAdapter,
    UniExecAdapter,
    UniGovAdapter,
    UniMemoryAdapter,
    UniReviewAdapter,
    UniSkillAdapter,
    UniVerifyAdapter,
    UniWatchAdapter,
)
from ui_designer.integrations.contracts import (
    IntegrationCapability,
    IntegrationRequest,
    IntegrationResponse,
    PillarAdapter,
    PillarOperationalState,
    WorkflowExecutionReport,
    WorkflowStageRecord,
    WorkflowStageStatus,
)
from ui_designer.integrations.errors import IntegrationErrorCode, is_retryable_error
from ui_designer.integrations.orchestrator import (
    EcosystemWorkflowOrchestrator,
    IntegrationOrchestrator,
)
from ui_designer.integrations.registry import IntegrationRegistry


def build_default_integration_registry(*, project_registry=None) -> IntegrationRegistry:
    """Register all 11 adapters; optionally bind UniMemory to an UPIS ProjectRegistry."""
    reg = IntegrationRegistry()
    for adapter in (
        UniGovAdapter(),
        UniSkillAdapter(),
        UniMemoryAdapter(project_registry=project_registry),
        UniVerifyAdapter(),
        UniExecAdapter(),
        UniBusAdapter(),
        UniWatchAdapter(),
        SovereignTriadAdapter(),
        DeliberationAdapter(),
        UniReviewAdapter(),
        ScreenStudioAdapter(),
    ):
        reg.register(adapter)
    return reg


__all__ = [
    "DeliberationAdapter",
    "EcosystemWorkflowOrchestrator",
    "IntegrationCapability",
    "IntegrationErrorCode",
    "IntegrationOrchestrator",
    "IntegrationRegistry",
    "IntegrationRequest",
    "IntegrationResponse",
    "PillarAdapter",
    "PillarOperationalState",
    "ScreenStudioAdapter",
    "SovereignTriadAdapter",
    "UniBusAdapter",
    "UniExecAdapter",
    "UniGovAdapter",
    "UniMemoryAdapter",
    "UniReviewAdapter",
    "UniSkillAdapter",
    "UniVerifyAdapter",
    "UniWatchAdapter",
    "WorkflowExecutionReport",
    "WorkflowStageRecord",
    "WorkflowStageStatus",
    "build_default_integration_registry",
    "is_retryable_error",
]
