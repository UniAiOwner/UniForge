# `ui_designer.core`

Core contracts, canonical entrypoint, capability registry, and typed domain models for UniUiDesigner.

## Modules & Key Symbols

- [`designer.py`](designer.py): `UniUiDesigner` (inherits `DesignerVisualAndAutonomousMixin`), wiring `LayerAuditEngine`, `ProductContextEngine`, `DesignResearchEngine`, `DesignLearningEngine`, `TokenEngine`, `TypographyEngine`, `ComponentRegistry`, `VisualReferenceEngine`, `DesignCompositionEngine`, `DesignEvolutionEngine`, `AndroidComposeCompiler`, and `P5RuntimeOrchestrator`.
- [`designer_visual_mixin.py`](designer_visual_mixin.py): `DesignerVisualAndAutonomousMixin`, adding P11 visual intelligence and P12 autonomous engineering methods to `UniUiDesigner`.
- [`designer_capabilities.py`](designer_capabilities.py): `get_canonical_capabilities()`, returning honest `CapabilityEntry` status (`IMPLEMENTED`, `PARTIAL`, etc.) across phases P1–P7.
- [`contracts.py`](contracts.py): `UniDesignContract` (UDC v1.0, `SUPPORTED_MAJOR_VERSION = 1`), `parse_contract_version()`, `register_contract_migrator()`, `validate_udc()`, `to_json()`, `from_json()`, `is_yaml_available()`, `to_yaml()`, `from_yaml()`, `load_contract_file()`.
- [`application_contract.py`](application_contract.py): Multi-screen `ApplicationContract`, `ApplicationScreenSpec`, `NavigationEdgeSpec`, `NavigationArgumentSpec`, `ComponentRefSpec`, and `ApplicationBuildSpec`.
- [`models.py`](models.py): Canonical enums (`LayerId` `L01`–`L14`, `LayerStatus`, `CapabilityStatus`, `TargetPlatform`, `ApprovalStatus`, `RequirementLevel`, `AuditSeverity`, `EvidenceType`) and configuration/audit Pydantic models (`ProductContext`, `AuditReport`, `LayerAuditResult`, `DesignerStatus`, etc.).
- [`intelligence_models.py`](intelligence_models.py): Plane A typed contracts (`RichProductContext`, `ResearchSource`, `DesignPatternCard`, `VisualReferenceProfile`, `DesignSystemSpec`, `UDCBundle`, `EvolutionProposal`, `KnowledgePromotionDecision`).
- [`registry.py`](registry.py): `DesignerRegistry` managing supported contract versions, target platforms (`android`, `web`, `desktop`, `cli`), and UI archetypes (`TACTILE_SHOP_POS`, `PHARMACY_PRECISION`, `FINTECH_LEDGER`, `LINEAR_MINIMAL_WORKSPACE`, `HIGH_CONTRAST_CLI`).

## Invariants & Limitations

- **Strict UDC Accounting**: `UniDesignContract` forbids extra fields (`ConfigDict(extra="forbid")`), rejects `NaN`/`Infinity` JSON constants via `_reject_json_constant`, and requires every `LayerId` to appear in either `applicable_layers` or `excluded_layers` without overlap.
- **Optional YAML**: `is_yaml_available()` checks for `pyyaml` at runtime; YAML serialization/parsing fails cleanly if unavailable.
