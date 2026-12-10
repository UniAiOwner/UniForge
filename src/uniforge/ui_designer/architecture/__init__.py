"""Architecture package for UniUiDesigner 1.0."""

from uniforge.ui_designer.architecture.layers import (
    CANONICAL_LAYERS,
    CanonicalLayerRegistry,
    get_layer_definition,
    list_canonical_layers,
)
from uniforge.ui_designer.architecture.reversible_actions import (
    ActionApprovalContract,
    ActionAuditEntry,
    ReversibleActionEngine,
    ReversibleActionRecord,
)

__all__ = [
    "ActionApprovalContract",
    "ActionAuditEntry",
    "CANONICAL_LAYERS",
    "CanonicalLayerRegistry",
    "ReversibleActionEngine",
    "ReversibleActionRecord",
    "get_layer_definition",
    "list_canonical_layers",
]
