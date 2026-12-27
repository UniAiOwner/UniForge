"""Typed contracts for the UniDesign <-> ui_designer integration bridge."""

from __future__ import annotations

from typing import Any, Dict, List
from pydantic import BaseModel, ConfigDict, Field


class UniDesignContrastPair(BaseModel):
    """Declared foreground/background contrast pair in unidesign.tokens.json."""

    model_config = ConfigDict(extra="forbid")

    name: str
    foreground: str
    background: str
    ratio: float
    target: float = Field(ge=1.0, le=21.0)


class UniDesignTypographyRole(BaseModel):
    """Typography role specification in sp and font weight."""

    model_config = ConfigDict(extra="forbid")

    sizeSp: int = Field(gt=0)
    lineHeightSp: int = Field(gt=0)
    weight: int = Field(ge=100, le=900)


class UniDesignComponentDataSlot(BaseModel):
    """Data slot declaration in p2_component_catalogue.json."""

    model_config = ConfigDict(extra="forbid")

    slot_name: str
    value_type: str
    requires_provenance_for_suggestion: bool


class UniDesignComponentCapability(BaseModel):
    """Capability envelope for a registered UniDesign component."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str
    allowed_dimensions: List[str]
    allowed_variants: List[str] = Field(min_length=1)
    allowed_properties: List[str]
    protected_properties: List[str]
    reorderable: bool
    hideable: bool
    max_experience_level: str


class UniDesignCatalogueComponent(BaseModel):
    """Component entry in products/unidesign/specs/catalogue/p2_component_catalogue.json."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str
    component_id: str
    component_type: str
    semantic_version: str
    contract_version: str
    platform_support: List[str] = Field(min_length=1)
    lifecycle_status: str
    shared_conformance_evidenced: bool
    data_slots: List[UniDesignComponentDataSlot] = Field(default_factory=list)
    capability: UniDesignComponentCapability


class UniDesignComponentCatalogue(BaseModel):
    """Canonical representation of products/unidesign/specs/catalogue/p2_component_catalogue.json."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str
    catalogue_version: str
    components: List[UniDesignCatalogueComponent] = Field(min_length=1)


class UniDesignTokenRegistry(BaseModel):
    """Canonical representation of products/unidesign/design/tokens/unidesign.tokens.json."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    name: str
    version: str
    status: str
    source_of_truth: str = Field(alias="sourceOfTruth")
    themes: Dict[str, Dict[str, Dict[str, str]]]
    shape: Dict[str, Dict[str, int]]
    spacing: Dict[str, Any]
    elevation: Dict[str, Dict[str, int]]
    typography: Dict[str, Any]
    motion: Dict[str, Any]
    contrast_pairs: List[UniDesignContrastPair] = Field(alias="contrastPairs")
    notes: List[str] = Field(default_factory=list)


class ContrastVerificationResult(BaseModel):
    """Result of verifying a declared contrast pair with ui_designer.color_engine."""

    model_config = ConfigDict(extra="forbid")

    pair_name: str
    foreground: str
    background: str
    declared_ratio: float
    computed_ratio: float
    target: float
    passed: bool


class UniDesignBridgeReport(BaseModel):
    """End-to-end verification and DTCG conversion report for UniDesign tokens."""

    model_config = ConfigDict(extra="forbid")

    registry_name: str
    registry_version: str
    light_color_count: int
    dark_color_count: int
    dtcg_token_count: int
    total_contrast_pairs: int
    failed_contrast_pairs: int
    all_passed: bool
    results: List[ContrastVerificationResult] = Field(default_factory=list)
