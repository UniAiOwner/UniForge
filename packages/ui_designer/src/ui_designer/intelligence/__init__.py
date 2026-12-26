"""Plane A — Design Intelligence Engines (E01-E06) for UniUiDesigner."""

from ui_designer.intelligence.composition import DesignCompositionEngine
from ui_designer.intelligence.design_learning import (
    DesignKnowledgeSink,
    DesignLearningEngine,
    InMemoryKnowledgeSink,
    build_offline_seed_patterns,
    make_approval_decision,
)
from ui_designer.intelligence.evolution import DesignEvolutionEngine, GovernanceApprovalPort
from ui_designer.intelligence.product_context import ProductContextEngine
from ui_designer.intelligence.research import (
    DesignResearchEngine,
    LocalOnlyResearchProvider,
    ResearchSourceProvider,
    sanitize_retrieved_text,
    validate_research_source_url,
)
from ui_designer.intelligence.visual_reference import VisualModelProvider, VisualReferenceEngine

__all__ = [
    "DesignCompositionEngine",
    "DesignEvolutionEngine",
    "DesignKnowledgeSink",
    "DesignLearningEngine",
    "DesignResearchEngine",
    "GovernanceApprovalPort",
    "InMemoryKnowledgeSink",
    "LocalOnlyResearchProvider",
    "ProductContextEngine",
    "ResearchSourceProvider",
    "VisualModelProvider",
    "VisualReferenceEngine",
    "build_offline_seed_patterns",
    "make_approval_decision",
    "sanitize_retrieved_text",
    "validate_research_source_url",
]
