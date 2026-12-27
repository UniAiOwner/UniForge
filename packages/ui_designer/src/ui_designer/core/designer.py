"""Canonical UniUiDesigner entrypoint (P1 Core Foundation)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Dict, List, Optional

from ui_designer.android.compiler import AndroidComposeCompiler
from ui_designer.android.ir import AndroidCompilationResult, AndroidTargetConfig
from ui_designer.android.toolchain_bridge import get_android_engine
from ui_designer.core.contracts import (
    UniDesignContract,
    from_json,
    from_yaml,
    is_yaml_available,
    load_contract_file,
    validate_udc,
)
from ui_designer.core.designer_capabilities import get_canonical_capabilities
from ui_designer.core.designer_visual_mixin import DesignerVisualAndAutonomousMixin
from ui_designer.core.intelligence_models import (
    DesignPatternCard,
    DesignSystemSpec,
    ResearchSource,
    RichProductContext,
    TrustTier,
    UDCBundle,
    VisualReferenceProfile,
)
from ui_designer.core.models import (
    AuditReport,
    CapabilityEntry,
    ContractValidationResult,
    DesignerStatus,
    LayerId,
    TargetPlatform,
)
from ui_designer.core.registry import DesignerRegistry
from ui_designer.design_intelligence.style_gate import ProjectStyleContract
from ui_designer.design_system.component_registry import ComponentRegistry
from ui_designer.design_system.token_engine import TokenEngine
from ui_designer.design_system.typography_engine import TypographyEngine
from ui_designer.intelligence.composition import DesignCompositionEngine
from ui_designer.intelligence.design_learning import DesignKnowledgeSink, DesignLearningEngine
from ui_designer.intelligence.evolution import DesignEvolutionEngine
from ui_designer.intelligence.product_context import ProductContextEngine
from ui_designer.intelligence.research import DesignResearchEngine, ResearchSourceProvider
from ui_designer.intelligence.visual_reference import VisualReferenceEngine
from ui_designer.verification.layer_audit import LayerAuditEngine
from ui_designer.verification.models import (
    P5VerificationReport,
    RuntimeEnvironmentReport,
)
from ui_designer.verification.orchestrator import P5RuntimeOrchestrator


class UniUiDesigner(DesignerVisualAndAutonomousMixin):
    """Sovereign UI/UX Intelligence & Engineering Pillar (#10) — P1 Foundation."""

    def __init__(
        self,
        repo_root: Optional[Path] = None,
        registry: Optional[DesignerRegistry] = None,
        research_provider: Optional[ResearchSourceProvider] = None,
        knowledge_sink: Optional[DesignKnowledgeSink] = None,
        knowledge_store_path: Optional[Path] = None,
    ) -> None:
        self.repo_root = Path(repo_root) if repo_root is not None else None
        self.registry = registry if registry is not None else DesignerRegistry()
        self._audit_engine = LayerAuditEngine()
        self.context_engine = ProductContextEngine()
        self.research_engine = DesignResearchEngine(provider=research_provider)
        self.learning_engine = DesignLearningEngine(store_path=knowledge_store_path, sink=knowledge_sink)
        self.token_engine = TokenEngine()
        self.typography_engine = TypographyEngine()
        self.component_registry = ComponentRegistry()
        self.visual_engine = VisualReferenceEngine()
        self.composition_engine = DesignCompositionEngine()
        self.evolution_engine = DesignEvolutionEngine(learning_engine=self.learning_engine)
        self.android_compiler = AndroidComposeCompiler()
        self.runtime_orchestrator = P5RuntimeOrchestrator()

    def _resolve_contract(
        self,
        source: UniDesignContract | Mapping[str, Any] | Path | str,
    ) -> UniDesignContract:
        if isinstance(source, UniDesignContract):
            return source
        if isinstance(source, Mapping):
            return UniDesignContract.model_validate(dict(source))
        if isinstance(source, Path):
            return load_contract_file(source)
        if isinstance(source, str):
            stripped = source.lstrip()
            return from_json(source) if stripped.startswith("{") else from_yaml(source)
        raise TypeError("Unsupported contract input type")

    def audit(
        self,
        contract: UniDesignContract | Mapping[str, Any] | Path | str,
        target_path: Path,
    ) -> AuditReport:
        """Run deterministic 14-layer static audit on `target_path` governed by `contract`."""
        resolved_contract = self._resolve_contract(contract)
        return self._audit_engine.audit(resolved_contract, Path(target_path))

    def build_product_context(
        self,
        description: str,
        *,
        project_name: str = "UniApp",
        domain_hint: Optional[str] = None,
        platforms: Optional[List[TargetPlatform]] = None,
        offline_first: Optional[bool] = None,
        explicit_exclusions: Optional[Dict[LayerId, str]] = None,
    ) -> RichProductContext:
        """Run E01 Product & User Context Engine."""
        return self.context_engine.analyze(
            description,
            project_name=project_name,
            domain_hint=domain_hint,
            platforms=platforms,
            offline_first=offline_first,
            explicit_exclusions=explicit_exclusions,
        )

    def research(
        self,
        sources: List[ResearchSource],
        *,
        raw_texts: Optional[Dict[str, str]] = None,
    ) -> List[DesignPatternCard]:
        """Run E02 Design Research Engine on explicitly supplied sources."""
        texts = raw_texts or {}
        return [
            self.research_engine.ingest_source(src, raw_text=texts.get(src.source_id))
            for src in sources
        ]

    def generate_design_system(
        self,
        context: RichProductContext,
        *,
        patterns: Optional[List[DesignPatternCard]] = None,
        allow_contrast_healing: bool = True,
        style_contract: Optional[ProjectStyleContract] = None,
    ) -> DesignSystemSpec:
        """Run E03 Design System Intelligence (4-tier DTCG, typography, components)."""
        if style_contract is not None:
            dtcg_doc, adjustments = self.token_engine.generate_dtcg_for_style(
                style_contract, allow_contrast_healing=allow_contrast_healing
            )
            archetype = style_contract.archetype
        else:
            dtcg_doc, adjustments = self.token_engine.generate_dtcg(
                context.archetype, allow_contrast_healing=allow_contrast_healing
            )
            archetype = context.archetype
        validation = self.token_engine.validate_dtcg(dtcg_doc)
        comp_errors = self.component_registry.validate_against_tokens(dtcg_doc)
        if comp_errors:
            validation.errors.extend(comp_errors)
            validation.valid = False

        tnum_req = (
            (style_contract is not None and style_contract.numeric_precision == "financial_tabular")
            or context.domain in {"RETAIL_POS", "PHARMACY", "FINTECH"}
        )
        typography = self.typography_engine.build_typography(
            archetype, tabular_numerals_required=tnum_req
        )
        motion = self.typography_engine.build_motion(archetype)
        return DesignSystemSpec(
            project_name=context.project_name,
            archetype=archetype,
            dtcg_version=self.token_engine.DTCG_VERSION,
            dtcg_tokens=dtcg_doc,
            typography=typography,
            motion=motion,
            components=self.component_registry.list_components(),
            contrast_adjustments=adjustments,
            validation=validation,
            source_pattern_ids=[p.pattern_id for p in (patterns or [])],
        )

    def analyze_reference(self, image_path: Path) -> VisualReferenceProfile:
        """Run E04 Visual Reference Intelligence Engine on an approved PNG/JPEG/SVG."""
        return self.visual_engine.analyze_file(Path(image_path))

    def compose(
        self,
        context: RichProductContext,
        design_system: DesignSystemSpec,
        *,
        patterns: Optional[List[DesignPatternCard]] = None,
        visual_references: Optional[List[VisualReferenceProfile]] = None,
    ) -> UDCBundle:
        """Run E05 Design Composition Engine to produce a validated UDCBundle."""
        return self.composition_engine.compose(
            context,
            design_system,
            patterns=patterns,
            visual_references=visual_references,
        )

    def analyze(
        self,
        description: str,
        *,
        project_name: str = "UniApp",
        include_bundle: bool = True,
    ) -> Dict[str, Any]:
        """End-to-end offline Plane-A analysis (E01 -> E02 seed -> E03 -> E05)."""
        ctx = self.build_product_context(description, project_name=project_name)
        self.learning_engine.seed_offline_baselines()
        patterns = self.learning_engine.query(domain=ctx.domain, min_trust_tier=TrustTier.T2_CURATED)
        ds = self.generate_design_system(ctx, patterns=patterns)
        bundle = self.compose(ctx, ds, patterns=patterns) if include_bundle else None
        return {
            "product_context": ctx,
            "patterns": patterns,
            "design_system": ds,
            "udc_bundle": bundle,
        }

    def learn(
        self,
        source: Optional[ResearchSource] = None,
        *,
        raw_text: Optional[str] = None,
        offline: bool = True,
    ) -> Dict[str, Any]:
        """Run E02 offline seeding and/or provenance-gated source ingestion."""
        seeded = self.learning_engine.seed_offline_baselines() if offline else 0
        ingested: Optional[DesignPatternCard] = None
        inserted = False
        if source is not None:
            ingested = self.research_engine.ingest_source(source, raw_text=raw_text)
            ingested, inserted = self.learning_engine.add_pattern(ingested)
        if self.learning_engine.store_path is not None:
            self.learning_engine.save()
        return {
            "seeded_baselines": seeded,
            "ingested_pattern": ingested,
            "inserted_new": inserted,
            "total_trusted": len(self.learning_engine.query(min_trust_tier=TrustTier.T2_CURATED)),
        }

    def knowledge(
        self,
        query: str = "",
        *,
        domain: Optional[str] = None,
        layer: Optional[LayerId] = None,
        min_trust_tier: TrustTier = TrustTier.T2_CURATED,
        category: Optional[str] = None,
    ) -> List[DesignPatternCard]:
        """Query trusted design knowledge (never returns T0/T1 by default)."""
        if self.learning_engine.store_path is not None and self.learning_engine.store_path.is_file():
            self.learning_engine.load()
        return self.learning_engine.query(
            query,
            domain=domain,
            layer=layer,
            min_trust_tier=min_trust_tier,
            category=category,
        )

    def inspect_android_target(self) -> Dict[str, Any]:
        """Inspect available Android JDK/SDK/ADB/Gradle toolchain."""
        return get_android_engine().detect_toolchain().model_dump(mode="json")

    def compile_android(
        self,
        bundle: UDCBundle,
        design_system: DesignSystemSpec,
        configuration: Optional[AndroidTargetConfig] = None,
    ) -> AndroidCompilationResult:
        """Compile a UDCBundle + DesignSystemSpec into Android artifacts in memory."""
        return self.android_compiler.compile(bundle, design_system, configuration)

    def generate_android(
        self,
        bundle: UDCBundle,
        design_system: DesignSystemSpec,
        output_path: Path,
        configuration: Optional[AndroidTargetConfig] = None,
        *,
        force: bool = False,
        dry_run: bool = False,
    ) -> AndroidCompilationResult:
        """Compile, safely write, and validate generated Android sources."""
        return self.android_compiler.generate(
            bundle,
            design_system,
            Path(output_path),
            configuration,
            force=force,
            dry_run=dry_run,
        )

    def validate_android_output(
        self,
        contract: UniDesignContract | Mapping[str, Any] | Path | str,
        output_path: Path,
    ) -> Dict[str, Any]:
        """Run AndroidEngine compliance and P2 static 14-layer audit on generated output."""
        root = Path(output_path)
        comp = get_android_engine().check_compliance(root)
        rep = self.audit(contract, root)
        return {
            "android_compliance": comp.model_dump(mode="json"),
            "p2_audit": rep.model_dump(mode="json"),
        }

    def verify_environment(self) -> RuntimeEnvironmentReport:
        """Inspect host Android SDK, Gradle, and connected ADB devices truthfully."""
        return self.runtime_orchestrator.env_inspector.inspect()

    def compile_application(
        self,
        app_contract: Any,
        design_system: DesignSystemSpec,
        output_dir: Optional[Path] = None,
    ) -> AndroidCompilationResult:
        """P9: Compile an ApplicationContract into a complete multi-screen Android project."""
        return AndroidComposeCompiler().compile_application(
            app_contract,
            design_system,
            output_dir=output_dir,
        )

    def verify_android_runtime(
        self,
        contract: UniDesignContract | Mapping[str, Any] | Path | str,
        project_path: Path,
        *,
        device_serial: Optional[str] = None,
        artifacts_dir: Optional[Path] = None,
        baselines_dir: Optional[Path] = None,
    ) -> P5VerificationReport:
        """Run P5 build gate, privacy check, device capture, visual diff, and layer evidence."""
        resolved = self._resolve_contract(contract)
        return self.runtime_orchestrator.verify(
            resolved,
            Path(project_path),
            device_serial=device_serial,
            artifacts_dir=artifacts_dir,
            baselines_dir=baselines_dir,
        )

    def validate_contract(
        self,
        source: UniDesignContract | Mapping[str, Any] | Path | str,
    ) -> ContractValidationResult:
        """Validate a UDC instance, mapping, file path, or raw JSON/YAML string."""
        if isinstance(source, (UniDesignContract, Mapping)):
            return validate_udc(source)
        if isinstance(source, Path):
            try:
                model = load_contract_file(source)
                return validate_udc(model)
            except (OSError, ValueError, RuntimeError) as exc:
                return ContractValidationResult(valid=False, errors=[str(exc)])
        if isinstance(source, str):
            stripped = source.lstrip()
            try:
                model = from_json(source) if stripped.startswith("{") else from_yaml(source)
                return validate_udc(model)
            except (ValueError, RuntimeError) as exc:
                return ContractValidationResult(valid=False, errors=[str(exc)])
        return ContractValidationResult(valid=False, errors=["Unsupported contract input type"])

    def get_capabilities(self) -> List[CapabilityEntry]:
        """Return honest capability status across P1–P7."""
        return get_canonical_capabilities()

    def integration_registry(self):
        """Return default P6 IntegrationRegistry with all 11 ecosystem adapters."""
        from ui_designer.integrations import build_default_integration_registry

        return build_default_integration_registry()

    def workflow_orchestrator(self, *, state_dir: Optional[Path] = None):
        """Return P6 EcosystemWorkflowOrchestrator wired to the default integration registry."""
        from ui_designer.integrations import EcosystemWorkflowOrchestrator

        return EcosystemWorkflowOrchestrator(self.integration_registry(), state_dir=state_dir)

    def health(self) -> DesignerStatus:
        """Return deterministic readiness and capability report."""
        return DesignerStatus(
            pillar="UniUiDesigner",
            pillar_number=10,
            phase="P6",
            status="READY",
            supported_contract_versions=self.registry.list_contract_versions(),
            supported_platforms=self.registry.list_platforms(),
            supported_archetypes=self.registry.list_archetypes(),
            yaml_available=is_yaml_available(),
            capabilities=self.get_capabilities(),
        )


__all__ = [
    "DesignerVisualAndAutonomousMixin",
    "UniUiDesigner",
    "get_canonical_capabilities",
]
