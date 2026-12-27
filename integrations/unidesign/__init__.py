"""UniDesign <-> UniForge ui_designer integration bridge."""

from integrations.unidesign.bridge import (
    DEFAULT_CATALOGUE_PATH,
    DEFAULT_TOKENS_PATH,
    UniDesignBridge,
    build_ui_designer_component_registry,
    compile_unidesign_compose_tokens,
    load_unidesign_catalogue,
    load_unidesign_tokens,
    to_dtcg_dict,
    to_dtcg_document,
    to_ui_designer_component_specs,
    verify_contrast_pairs,
)
from integrations.unidesign.contracts import (
    ContrastVerificationResult,
    UniDesignBridgeReport,
    UniDesignCatalogueComponent,
    UniDesignComponentCapability,
    UniDesignComponentCatalogue,
    UniDesignComponentDataSlot,
    UniDesignContrastPair,
    UniDesignTokenRegistry,
    UniDesignTypographyRole,
)

__all__ = [
    "ContrastVerificationResult",
    "DEFAULT_CATALOGUE_PATH",
    "DEFAULT_TOKENS_PATH",
    "UniDesignBridge",
    "UniDesignBridgeReport",
    "UniDesignCatalogueComponent",
    "UniDesignComponentCapability",
    "UniDesignComponentCatalogue",
    "UniDesignComponentDataSlot",
    "UniDesignContrastPair",
    "UniDesignTokenRegistry",
    "UniDesignTypographyRole",
    "build_ui_designer_component_registry",
    "compile_unidesign_compose_tokens",
    "load_unidesign_catalogue",
    "load_unidesign_tokens",
    "to_dtcg_dict",
    "to_dtcg_document",
    "to_ui_designer_component_specs",
    "verify_contrast_pairs",
]
