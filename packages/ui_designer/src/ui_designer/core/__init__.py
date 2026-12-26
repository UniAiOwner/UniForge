"""Core package for UniUiDesigner 1.0."""

from ui_designer.core.contracts import (
    SUPPORTED_MAJOR_VERSION,
    UniDesignContract,
    from_json,
    from_yaml,
    load_contract_file,
    parse_contract_version,
    to_json,
    to_yaml,
    validate_udc,
)
from ui_designer.core.designer import UniUiDesigner
from ui_designer.core.models import (
    ApprovalStatus,
    CapabilityEntry,
    CapabilityStatus,
    ContractValidationResult,
    DesignerStatus,
    LayerId,
    LayerStatus,
    TargetPlatform,
)
from ui_designer.core.registry import DesignerRegistry

__all__ = [
    "ApprovalStatus",
    "CapabilityEntry",
    "CapabilityStatus",
    "ContractValidationResult",
    "DesignerRegistry",
    "DesignerStatus",
    "LayerId",
    "LayerStatus",
    "SUPPORTED_MAJOR_VERSION",
    "TargetPlatform",
    "UniDesignContract",
    "UniUiDesigner",
    "from_json",
    "from_yaml",
    "load_contract_file",
    "parse_contract_version",
    "to_json",
    "to_yaml",
    "validate_udc",
]
