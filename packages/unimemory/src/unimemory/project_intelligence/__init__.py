"""
UniMemory Project Intelligence Engine (`UM-PIE`).
"""

from unimemory.project_intelligence.authority import (
    classify_source_category,
    determine_allowed_statuses,
)
from unimemory.project_intelligence.engine import ProjectIntelligenceEngine
from unimemory.project_intelligence.extractor import (
    ExtractedKnowledge,
    ExtractedRelation,
    parse_frontmatter,
)
from unimemory.project_intelligence.adapters import (
    UniBusAdapter,
    UniExecAdapter,
    UniVerifyAdapter,
    UniWatchAdapter,
)
from unimemory.project_intelligence.comparison import PlanComparator
from unimemory.project_intelligence.context_retriever import ProjectContextAssembler
from unimemory.project_intelligence.event_security import (
    ALLOWED_KEY_TRANSITIONS,
    KEY_LIFECYCLE_STATES,
    REGISTERED_EVENT_TYPES,
    EventKeyProvider,
    EventSecurityProcessor,
    ExternalKmsKeyProvider,
    InMemoryKeyProvider,
    KeyMetadata,
    KeyProviderError,
    KeyProviderHealth,
    KeyProviderUnavailableError,
    LocalFileKeyProvider,
    SigningKeyRecord,
    inspect_provider_health,
    inspect_provider_keys,
    sign_event_envelope,
)
from unimemory.project_intelligence.global_intelligence import (
    PERMITTED_GLOBAL_CATEGORIES,
    GlobalGovernanceError,
    GlobalIntelligenceLayer,
)
from unimemory.project_intelligence.impact import (
    CANONICAL_10_DIMENSIONS,
    SUPPORTED_INPUT_TYPES,
    ChangeImpactEngine,
)
from unimemory.project_intelligence.proposals import (
    ALLOWED_PROPOSAL_TRANSITIONS,
    ApprovalGovernanceError,
    InvalidProposalTransitionError,
    KnowledgeProposalManager,
    ProposalIntegrationError,
)
from unimemory.project_intelligence.reconciler import KnowledgeReconciler
from unimemory.project_intelligence.registry import ProjectRegistry, validate_project_id
from unimemory.project_intelligence.resolution import EntityResolver
from unimemory.project_intelligence.traceability import (
    CANONICAL_TRACEABILITY_STATES,
    RequirementTraceabilityEngine,
)
from unimemory.project_intelligence.unigov_adapter import UniGovReadOnlyAdapter

__all__ = [
    "ProjectIntelligenceEngine",
    "ProjectContextAssembler",
    "ChangeImpactEngine",
    "RequirementTraceabilityEngine",
    "EventKeyProvider",
    "InMemoryKeyProvider",
    "LocalFileKeyProvider",
    "ExternalKmsKeyProvider",
    "KeyMetadata",
    "KeyProviderHealth",
    "KeyProviderError",
    "KeyProviderUnavailableError",
    "KEY_LIFECYCLE_STATES",
    "ALLOWED_KEY_TRANSITIONS",
    "inspect_provider_health",
    "inspect_provider_keys",
    "SigningKeyRecord",
    "EventSecurityProcessor",
    "REGISTERED_EVENT_TYPES",
    "sign_event_envelope",
    "UniWatchAdapter",
    "UniVerifyAdapter",
    "UniExecAdapter",
    "UniBusAdapter",
    "GlobalIntelligenceLayer",
    "GlobalGovernanceError",
    "PERMITTED_GLOBAL_CATEGORIES",
    "CANONICAL_10_DIMENSIONS",
    "CANONICAL_TRACEABILITY_STATES",
    "SUPPORTED_INPUT_TYPES",
    "ProjectRegistry",
    "PlanComparator",
    "KnowledgeProposalManager",
    "ALLOWED_PROPOSAL_TRANSITIONS",
    "ApprovalGovernanceError",
    "InvalidProposalTransitionError",
    "ProposalIntegrationError",
    "EntityResolver",
    "UniGovReadOnlyAdapter",
    "KnowledgeReconciler",
    "ExtractedKnowledge",
    "ExtractedRelation",
    "classify_source_category",
    "determine_allowed_statuses",
    "parse_frontmatter",
    "validate_project_id",
]
