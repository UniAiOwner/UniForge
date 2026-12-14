"""Canonical UniUiDesigner entrypoint (P1 Core Foundation)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Dict, List, Optional

from uniforge.android_engine import AndroidEngine
from uniforge.ui_designer.android.compiler import AndroidComposeCompiler
from uniforge.ui_designer.android.ir import AndroidCompilationResult, AndroidTargetConfig
from uniforge.ui_designer.core.contracts import (
    UniDesignContract,
    from_json,
    from_yaml,
    is_yaml_available,
    load_contract_file,
    validate_udc,
)
from uniforge.ui_designer.core.intelligence_models import (
    DesignPatternCard,
    DesignSystemSpec,
    ResearchSource,
    RichProductContext,
    TrustTier,
    UDCBundle,
    VisualReferenceProfile,
)
from uniforge.ui_designer.core.models import (
    AuditReport,
    CapabilityEntry,
    CapabilityStatus,
    ContractValidationResult,
    DesignerStatus,
    LayerId,
    TargetPlatform,
)
from uniforge.ui_designer.core.registry import DesignerRegistry
from uniforge.ui_designer.design_system.component_registry import ComponentRegistry
from uniforge.ui_designer.design_system.token_engine import TokenEngine
from uniforge.ui_designer.design_system.typography_engine import TypographyEngine
from uniforge.ui_designer.intelligence.composition import DesignCompositionEngine
from uniforge.ui_designer.intelligence.design_learning import DesignKnowledgeSink, DesignLearningEngine
from uniforge.ui_designer.intelligence.evolution import DesignEvolutionEngine
from uniforge.ui_designer.intelligence.product_context import ProductContextEngine
from uniforge.ui_designer.intelligence.research import DesignResearchEngine, ResearchSourceProvider
from uniforge.ui_designer.intelligence.visual_reference import VisualReferenceEngine
from uniforge.ui_designer.verification.layer_audit import LayerAuditEngine
from uniforge.ui_designer.verification.models import (
    P5VerificationReport,
    RuntimeEnvironmentReport,
    VisualComparisonResult,
)
from uniforge.ui_designer.verification.orchestrator import P5RuntimeOrchestrator


class UniUiDesigner:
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
    ) -> DesignSystemSpec:
        """Run E03 Design System Intelligence (4-tier DTCG, typography, components)."""
        dtcg_doc, adjustments = self.token_engine.generate_dtcg(
            context.archetype, allow_contrast_healing=allow_contrast_healing
        )
        validation = self.token_engine.validate_dtcg(dtcg_doc)
        comp_errors = self.component_registry.validate_against_tokens(dtcg_doc)
        if comp_errors:
            validation.errors.extend(comp_errors)
            validation.valid = False

        tnum_req = context.domain in {"RETAIL_POS", "PHARMACY", "FINTECH"}
        typography = self.typography_engine.build_typography(
            context.archetype, tabular_numerals_required=tnum_req
        )
        motion = self.typography_engine.build_motion(context.archetype)
        return DesignSystemSpec(
            project_name=context.project_name,
            archetype=context.archetype,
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
        return AndroidEngine().detect_toolchain().model_dump(mode="json")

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
        comp = AndroidEngine().check_compliance(root)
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

    def compare_visual(
        self,
        screenshot_path: Path,
        baseline_path: Optional[Path],
        *,
        diff_output_path: Optional[Path] = None,
        warn_threshold: float = 0.005,
        fail_threshold: float = 0.02,
    ) -> VisualComparisonResult:
        """Compare a runtime screenshot against an approved visual baseline."""
        return self.runtime_orchestrator.visual_engine.compare(
            screenshot_path=Path(screenshot_path),
            baseline_path=Path(baseline_path) if baseline_path is not None else None,
            diff_output_path=diff_output_path,
            warn_threshold=warn_threshold,
            fail_threshold=fail_threshold,
        )

    def analyze_visual(self, request: Any) -> tuple[Any, Any]:
        """P11: Analyze a visual artifact into VisualDocument and VisualQualityReport."""
        from uniforge.ui_designer.visual_intelligence import (
            VisualAccessibilityAnalyzer,
            VisualDesignMapper,
            VisualIngestionEngine,
            VisualQualityEvaluator,
            VisualStructureExtractor,
        )

        metadata, rgb_array = VisualIngestionEngine().ingest(request.visual_input)
        regions, elements, xml_count, ocr_used, limitations = VisualStructureExtractor().extract(
            visual_input=request.visual_input,
            metadata=metadata,
            rgb_array=rgb_array,
            enable_ocr=request.enable_ocr,
        )
        token_mapping = VisualDesignMapper().map_to_tokens(
            screen_id=request.visual_input.screen_id,
            rgb_array=rgb_array,
            elements=elements,
            expected_token_colors=request.expected_token_colors,
            expected_spacing_grid_px=request.expected_spacing_grid_px,
        )
        from uniforge.ui_designer.visual_intelligence.models import VisualDocument

        doc = VisualDocument(
            document_id=f"vdoc-{metadata.asset_id}",
            screen_id=request.visual_input.screen_id,
            metadata=metadata,
            regions=regions,
            elements=elements,
            token_mapping=token_mapping,
            xml_node_count=xml_count,
            ocr_used=ocr_used,
            limitations=limitations,
        )
        a11y_findings = VisualAccessibilityAnalyzer().analyze(
            doc,
            min_contrast_ratio=request.min_contrast_ratio,
            min_touch_dp=request.expected_min_touch_dp,
        )
        report = VisualQualityEvaluator().evaluate_single(doc, a11y_findings)
        return doc, report

    def evaluate_visual_suite(self, requests: List[Any]) -> tuple[List[Any], Any]:
        """P11: Analyze and cross-evaluate a multi-screen visual suite."""
        from uniforge.ui_designer.visual_intelligence import VisualQualityEvaluator

        pairs = [self.analyze_visual(req) for req in requests]
        suite_report = VisualQualityEvaluator().evaluate_suite(pairs)
        return pairs, suite_report

    def propose_visual_refinements(self, report: Any) -> List[Any]:
        """P11: Generate bounded, reversible refinement proposals from visual findings."""
        from uniforge.ui_designer.visual_intelligence import RefinementEngine

        return RefinementEngine().generate_proposals(report.findings)

    def compare_visual_intelligence(self, request: Any) -> Any:
        """P11: Viewport-aware, masked, structural visual regression comparison."""
        from uniforge.ui_designer.visual_intelligence import VisualRegressionEngine

        return VisualRegressionEngine().compare(request)

    def plan_application_from_brief(self, brief: Any) -> Any:
        """P12: Parse an ApplicationBrief and produce an executable ApplicationEngineeringPlan."""
        from uniforge.ui_designer.autonomous import (
            ApplicationPlanningEngine,
            RequirementsIntelligenceEngine,
        )

        reqs, errors = RequirementsIntelligenceEngine().analyze(brief)
        plan = ApplicationPlanningEngine().build_plan(brief, reqs)
        if errors:
            plan = plan.model_copy(update={"blocked_reasons": list(plan.blocked_reasons) + errors})
        return plan

    def run_autonomous_engineering(
        self,
        brief: Any,
        workspace_dir: Path,
        *,
        autonomy_level: Any = None,
        run_real_gradle: bool = False,
    ) -> Any:
        """P12: Execute end-to-end governed autonomous application engineering."""
        from uniforge.ui_designer.autonomous import (
            AutonomousEngineeringOrchestrator,
            AutonomyLevel,
        )

        level = autonomy_level or AutonomyLevel.LEVEL_4_CERTIFY
        return AutonomousEngineeringOrchestrator().execute(
            brief,
            Path(workspace_dir),
            autonomy_level=level,
            run_real_gradle=run_real_gradle,
        )

    def resume_autonomous_engineering(
        self,
        workspace_dir: Path,
        *,
        run_real_gradle: bool = False,
    ) -> Any:
        """P12: Resume an interrupted autonomous engineering run from checkpoint."""
        from uniforge.ui_designer.autonomous import AutonomousEngineeringOrchestrator

        return AutonomousEngineeringOrchestrator().resume_run(
            Path(workspace_dir),
            run_real_gradle=run_real_gradle,
        )

    def recommend_design_directions(
        self,
        *,
        domain: str,
        purpose: str = "",
        density_preference: str = "balanced",
        accessibility_priority: bool = False,
        top_k: int = 5,
    ) -> List[Any]:
        """Recommend multiple distinct, provenance-backed design directions for a product."""
        from uniforge.ui_designer.design_intelligence import DesignDecisionEngine

        return DesignDecisionEngine().recommend_directions(
            domain=domain,
            purpose=purpose,
            density_preference=density_preference,
            accessibility_priority=accessibility_priority,
            top_k=top_k,
        )

    def get_design_direction_profile(self, profile: Any) -> Any:
        """Build a complete DesignSystemProfile for a named DesignDirectionProfile."""
        from uniforge.ui_designer.design_intelligence import DesignDecisionEngine

        return DesignDecisionEngine().build_profile(profile)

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
        return [
            CapabilityEntry(
                name="udc_v1_validation",
                phase="P1",
                status=CapabilityStatus.IMPLEMENTED,
                detail="Strict Pydantic v2 UDC v1.0 schema, version check, JSON/YAML serialization.",
            ),
            CapabilityEntry(
                name="wcag_color_engine",
                phase="P1",
                status=CapabilityStatus.IMPLEMENTED,
                detail="Deterministic sRGB relative luminance, contrast ratio, and auto-heal.",
            ),
            CapabilityEntry(
                name="legacy_design_engine_facade",
                phase="P1",
                status=CapabilityStatus.IMPLEMENTED,
                detail="Backward-compatible DesignEngine API and uniforge design CLI.",
            ),
            CapabilityEntry(
                name="14_layer_audit_engine",
                phase="P2",
                status=CapabilityStatus.IMPLEMENTED,
                detail="Deterministic L01-L14 static audit engine with UDC applicability and evidence model.",
            ),
            CapabilityEntry(
                name="static_accessibility_analysis",
                phase="P2",
                status=CapabilityStatus.IMPLEMENTED,
                detail="Static contrast, Compose semantics, 48dp bounds, RTL, and typography checks (runtime UNVERIFIED).",
            ),
            CapabilityEntry(
                name="audit_report_generation",
                phase="P2",
                status=CapabilityStatus.IMPLEMENTED,
                detail="Deterministic JSON and Markdown 14-layer audit reports.",
            ),
            CapabilityEntry(
                name="product_context_engine",
                phase="P3",
                status=CapabilityStatus.IMPLEMENTED,
                detail="Deterministic E01 domain, persona, workflow, and layer-applicability classifier.",
            ),
            CapabilityEntry(
                name="design_research_and_learning",
                phase="P3",
                status=CapabilityStatus.IMPLEMENTED,
                detail="E02 provenance-enforced research, prompt-injection sanitizer, and offline seed library.",
            ),
            CapabilityEntry(
                name="four_tier_dtcg_design_system",
                phase="P3",
                status=CapabilityStatus.IMPLEMENTED,
                detail="E03 W3C DTCG 2025.10 4-tier tokens, alias/cycle checks, typography, and components.",
            ),
            CapabilityEntry(
                name="visual_reference_intelligence",
                phase="P3",
                status=CapabilityStatus.IMPLEMENTED,
                detail="E04 deterministic PNG/JPEG/SVG palette and geometric region extraction (no VLM/OCR).",
            ),
            CapabilityEntry(
                name="design_composition_and_udc_bundles",
                phase="P3",
                status=CapabilityStatus.IMPLEMENTED,
                detail="E05 multi-screen topology, state contracts, and P1-validated UDCBundle synthesis.",
            ),
            CapabilityEntry(
                name="controlled_evolution_and_memory_sync",
                phase="P3",
                status=CapabilityStatus.PARTIAL,
                detail="E06 proposals & provenance-gated DesignKnowledgeSink implemented; full UniMemory/UniGov adapters in P6.",
            ),
            CapabilityEntry(
                name="android_compose_compiler",
                phase="P4",
                status=CapabilityStatus.IMPLEMENTED,
                detail="UDC-driven multi-screen Kotlin/Jetpack Compose compiler with Theme, Components, Navigation, MVI, Adaptive & OS Shell.",
            ),
            CapabilityEntry(
                name="visual_qa_and_runtime_verification",
                phase="P5",
                status=CapabilityStatus.PARTIAL,
                detail="P5 environment, build gate, screenshot, pixel-diff, privacy & L01-L14 evidence pipeline implemented; live device/Gradle execution depends on host environment.",
            ),
            CapabilityEntry(
                name="cross_pillar_adapters",
                phase="P6",
                status=CapabilityStatus.IMPLEMENTED,
                detail="P6 typed integration registry, 11 ecosystem adapters, and fail-closed workflow orchestrator.",
            ),
        ]

    def integration_registry(self):
        """Return default P6 IntegrationRegistry with all 11 ecosystem adapters."""
        from uniforge.ui_designer.integrations import build_default_integration_registry

        return build_default_integration_registry()

    def workflow_orchestrator(self, *, state_dir: Optional[Path] = None):
        """Return P6 EcosystemWorkflowOrchestrator wired to the default integration registry."""
        from uniforge.ui_designer.integrations import EcosystemWorkflowOrchestrator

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
