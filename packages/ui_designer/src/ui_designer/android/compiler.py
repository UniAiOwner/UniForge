"""WS-02 & WS-14/15: End-to-End Deterministic Android Jetpack Compose Compiler."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, List, Optional

from ui_designer.android.toolchain_bridge import get_android_engine
from ui_designer.android.camera_generator import CameraGenerator
from ui_designer.android.component_compiler import ComponentCompiler
from ui_designer.android.ir import (
    AndroidAdaptiveLayoutIR,
    AndroidCompilationResult,
    AndroidNavigationIR,
    AndroidProjectIR,
    AndroidScreenIR,
    AndroidShellIR,
    AndroidStateIR,
    AndroidTargetConfig,
    CompilationDiagnostic,
    CompilationStatus,
    GeneratedSourceArtifact,
    ProjectMode,
)
from ui_designer.android.os_shell import OsShellGenerator
from ui_designer.android.screen_generator import ScreenGenerator
from ui_designer.android.source_writer import SafeSourceWriter
from ui_designer.android.theme_generator import ThemeGenerator
from ui_designer.android.validation import (
    check_unique_normalized_names,
    enforce_compiler_bounds,
    to_pascal_identifier,
    validate_package_name,
)
from ui_designer.architecture.adaptive_layout import AdaptiveLayoutCompiler
from ui_designer.architecture.navigation import NavigationCompiler
from ui_designer.architecture.screen_graph import ScreenGraphEngine
from ui_designer.architecture.screen_states import ScreenStateCompiler
from ui_designer.core.application_contract import ApplicationContract
from ui_designer.core.contracts import validate_udc
from ui_designer.core.intelligence_models import DesignSystemSpec, UDCBundle
from ui_designer.core.models import LayerId, LayerStatus
from ui_designer.design_intelligence.style_gate import ProjectStyleContract
from ui_designer.design_system.token_engine import TokenEngine
from ui_designer.verification.layer_audit import LayerAuditEngine
from ui_designer.visual_qa.reference_free_inspector import check_law_acc_001_kotlin


def _artifact(rel_path: str, content: str, owner_stage: str) -> GeneratedSourceArtifact:
    return GeneratedSourceArtifact(
        rel_path=rel_path,
        content=content,
        sha256=hashlib.sha256(content.encode("utf-8")).hexdigest()[:16],
        owner_stage=owner_stage,
    )


class AndroidComposeCompiler:
    """UDC-driven deterministic compiler producing multi-screen Android Jetpack Compose projects."""

    COMPILER_VERSION = "1.0.0-p4"

    def __init__(self) -> None:
        self.theme_gen = ThemeGenerator()
        self.comp_compiler = ComponentCompiler()
        self.nav_compiler = NavigationCompiler()
        self.state_compiler = ScreenStateCompiler()
        self.adaptive_compiler = AdaptiveLayoutCompiler()
        self.screen_gen = ScreenGenerator()
        self.shell_gen = OsShellGenerator()
        self.camera_gen = CameraGenerator()
        self.writer = SafeSourceWriter()
        self.audit_engine = LayerAuditEngine()

    def _check_law_acc_001(self, artifacts: List[GeneratedSourceArtifact]) -> List[CompilationDiagnostic]:
        diagnostics: List[CompilationDiagnostic] = []
        for art in artifacts:
            if not art.rel_path.endswith(".kt"):
                continue
            for violation in check_law_acc_001_kotlin(art.content):
                diagnostics.append(
                    CompilationDiagnostic(
                        code="LAW-ACC-001",
                        severity="ERROR",
                        stage="law_acc_001_guard",
                        message=violation,
                        file_path=art.rel_path,
                    )
                )
        return diagnostics

    def build_ir(
        self,
        bundle: UDCBundle,
        design_system: DesignSystemSpec,
        config: Optional[AndroidTargetConfig] = None,
        style_contract: Optional[ProjectStyleContract] = None,
    ) -> AndroidProjectIR:
        """Normalize UDCBundle + DesignSystemSpec into a validated AndroidProjectIR."""
        cfg = config or AndroidTargetConfig(
            mode=ProjectMode.EXISTING,
            package_name=f"com.uniforge.{to_pascal_identifier(bundle.project_name).lower()}",
            application_id=f"com.uniforge.{to_pascal_identifier(bundle.project_name).lower()}",
        )
        if not cfg.package_name or not cfg.application_id:
            raise ValueError("REQUIRES_INPUT: package_name and application_id are required")

        pkg = validate_package_name(cfg.package_name)
        app_id = validate_package_name(cfg.application_id)

        for c in bundle.contracts:
            res = validate_udc(c)
            if not res.valid:
                raise ValueError(f"Invalid UDC contract '{c.contract_id}': {'; '.join(res.errors)}")
            if c.target.platform.value != "android":
                raise ValueError(f"UNSUPPORTED target platform '{c.target.platform.value}' for Android compiler")

        enforce_compiler_bounds(len(bundle.screens), len(design_system.components))

        theme_ir = self.theme_gen.build_ir(design_system, pkg, style_contract=style_contract)
        comp_irs = self.comp_compiler.build_ir(design_system.components)
        first_contract = bundle.contracts[0]
        nav_spec = self.nav_compiler.compile_spec(
            bundle.navigation,
            bundle.contracts,
            form_factors=first_contract.target.form_factors,
        )
        nav_ir = AndroidNavigationIR(package_name=pkg, **nav_spec)

        screen_names = check_unique_normalized_names([s.screen_id for s in bundle.screens])
        by_route = {c.navigation.route: c for c in bundle.contracts if c.navigation is not None}

        screens_ir: List[AndroidScreenIR] = []
        any_sensitive = False
        needs_camera_perm = False
        for scr in bundle.screens:
            c = by_route.get(scr.route, first_contract)
            pascal = screen_names[scr.screen_id]
            sensitive = bool(c.security_privacy.sensitive_screen or c.security_privacy.flag_secure)
            any_sensitive = any_sensitive or sensitive
            if LayerId.L11 in c.architecture.applicable_layers:
                needs_camera_perm = True
            state_ir = AndroidStateIR(
                screen_id=scr.screen_id,
                kotlin_prefix=pascal,
                states=list(c.states),
                offline_enabled=("offline" in c.states),
                saved_state_keys=["summary"],
                requires_confirm_dialog=bool(c.security_privacy.destructive_confirm_required and sensitive),
            )
            screens_ir.append(
                AndroidScreenIR(
                    screen_id=scr.screen_id,
                    kotlin_name=pascal,
                    route=scr.route,
                    title=scr.title,
                    purpose=scr.purpose,
                    component_names=[comp.kotlin_name for comp in comp_irs],
                    state_ir=state_ir,
                    sensitive_screen=sensitive,
                    flag_secure=bool(c.security_privacy.flag_secure),
                    tabular_numerals=bool(c.design_tokens.tabular_numerals_required),
                    hardware_dependencies=["android.permission.CAMERA"] if LayerId.L11 in c.architecture.applicable_layers else [],
                )
            )

        permissions = ["android.permission.CAMERA"] if needs_camera_perm else []
        adaptive_ir = AndroidAdaptiveLayoutIR(
            form_factors=list(first_contract.target.form_factors),
            navigation_container=nav_ir.container_type,
            ime_padding_required=True,
        )
        shell_ir = AndroidShellIR(
            package_name=pkg,
            application_id=app_id,
            app_name=bundle.project_name,
            sensitive_flag_secure=any_sensitive,
            permissions=permissions,
            min_sdk=cfg.min_sdk,
            target_sdk=cfg.target_sdk,
            compile_sdk=cfg.compile_sdk,
        )
        in_hash = hashlib.sha256(
            f"{bundle.bundle_id}:{pkg}:{app_id}:{cfg.mode.value}".encode("utf-8")
        ).hexdigest()[:16]

        return AndroidProjectIR(
            project_name=bundle.project_name,
            package_name=pkg,
            application_id=app_id,
            mode=cfg.mode,
            input_hash=in_hash,
            theme=theme_ir,
            components=comp_irs,
            navigation=nav_ir,
            adaptive=adaptive_ir,
            shell=shell_ir,
            screens=screens_ir,
        )

    def compile(
        self,
        bundle: UDCBundle,
        design_system: DesignSystemSpec,
        config: Optional[AndroidTargetConfig] = None,
        style_contract: Optional[ProjectStyleContract] = None,
    ) -> AndroidCompilationResult:
        """Compile UDCBundle + DesignSystemSpec into deterministic Android source artifacts (in-memory)."""
        cfg = config or AndroidTargetConfig(
            mode=ProjectMode.EXISTING,
            package_name=f"com.uniforge.{to_pascal_identifier(bundle.project_name).lower()}",
            application_id=f"com.uniforge.{to_pascal_identifier(bundle.project_name).lower()}",
        )
        if not cfg.package_name or not cfg.application_id:
            return AndroidCompilationResult(
                compilation_id="comp-requires-input",
                status=CompilationStatus.REQUIRES_INPUT,
                contract_ids=[c.contract_id for c in bundle.contracts],
                input_hash=bundle.metadata.input_hash,
                target_config=cfg,
                diagnostics=[
                    CompilationDiagnostic(
                        code="P4-INPUT-001",
                        severity="ERROR",
                        stage="target_validation",
                        message="package_name and application_id are required for Android compilation.",
                    )
                ],
            )

        ir = self.build_ir(bundle, design_system, cfg, style_contract=style_contract)
        app_pascal = to_pascal_identifier(ir.project_name)
        java_base = f"app/src/main/java/{ir.package_name.replace('.', '/')}"
        artifacts: List[GeneratedSourceArtifact] = []

        for rel, content in self.theme_gen.emit_files(ir.theme, app_pascal, style_contract=style_contract):
            artifacts.append(_artifact(f"{java_base}/{rel}", content, "theme_generator"))

        for rel, content in self.comp_compiler.emit_files(ir.package_name, ir.components):
            artifacts.append(_artifact(f"{java_base}/{rel}", content, "component_compiler"))

        adaptive_kt = self.adaptive_compiler.emit_adaptive_kotlin(
            package_name=ir.package_name,
            form_factors=ir.adaptive.form_factors,
            ime_padding_required=ir.adaptive.ime_padding_required,
        )
        artifacts.append(_artifact(f"{java_base}/adaptive/AdaptiveLayoutScaffold.kt", adaptive_kt, "adaptive_compiler"))

        camera_enabled = "android.permission.CAMERA" in ir.shell.permissions
        screen_symbols: Dict[str, str] = {}
        for idx, scr in enumerate(ir.screens):
            state_kt = self.state_compiler.emit_state_kotlin(
                package_name=ir.package_name,
                pascal_prefix=scr.kotlin_name,
                declared_states=scr.state_ir.states,
                offline_enabled=scr.state_ir.offline_enabled,
            )
            artifacts.append(_artifact(f"{java_base}/state/{scr.kotlin_name}State.kt", state_kt, "state_compiler"))
            rel_scr, scr_kt = self.screen_gen.emit_screen_file(
                ir.package_name,
                scr,
                has_camera_scanner=camera_enabled and idx == 0,
            )
            artifacts.append(_artifact(f"{java_base}/{rel_scr}", scr_kt, "screen_generator"))
            screen_symbols[scr.route] = f"{scr.kotlin_name}Screen"

        if camera_enabled:
            for rel_cam, cam_kt in self.camera_gen.emit_files(ir.package_name, app_name=ir.project_name):
                artifacts.append(_artifact(rel_cam, cam_kt, "camera_generator"))

        nav_kt = self.nav_compiler.emit_kotlin(ir.package_name, ir.navigation.model_dump(), screen_symbols)
        artifacts.append(_artifact(f"{java_base}/navigation/AppNavigation.kt", nav_kt, "navigation_compiler"))

        for rel, content in self.shell_gen.emit_files(ir.shell, app_pascal, cfg):
            artifacts.append(_artifact(rel, content, "os_shell"))

        artifacts.append(
            _artifact(
                "generated/design_tokens/design_tokens.json",
                self.theme_gen and __import__("json").dumps(
                    {
                        "light": ir.theme.light_colors | {"text_primary": ir.theme.light_colors["on-surface"], "text_secondary": ir.theme.light_colors["on-surface"], "secondary": ir.theme.light_colors["primary"]},
                        "dark": ir.theme.dark_colors | {"text_primary": ir.theme.dark_colors["on-surface"], "text_secondary": ir.theme.dark_colors["on-surface"], "secondary": ir.theme.dark_colors["primary"]},
                    },
                    indent=2,
                    sort_keys=True,
                ) + "\n",
                "token_mapping",
            )
        )

        artifacts.sort(key=lambda a: a.rel_path)
        acc_diagnostics = self._check_law_acc_001(artifacts)
        return AndroidCompilationResult(
            compilation_id=f"comp-{ir.input_hash}",
            status=CompilationStatus.FAILED if acc_diagnostics else CompilationStatus.SUCCESS,
            contract_ids=[c.contract_id for c in bundle.contracts],
            input_hash=ir.input_hash,
            target_config=cfg,
            artifacts=artifacts,
            diagnostics=acc_diagnostics,
        )

    def generate(
        self,
        bundle: UDCBundle,
        design_system: DesignSystemSpec,
        output_path: Path,
        config: Optional[AndroidTargetConfig] = None,
        *,
        style_contract: Optional[ProjectStyleContract] = None,
        force: bool = False,
        dry_run: bool = False,
    ) -> AndroidCompilationResult:
        """Compile, write safely (unless dry_run), and run AndroidEngine + P2 static audit."""
        result = self.compile(bundle, design_system, config, style_contract=style_contract)
        if result.status in {CompilationStatus.REQUIRES_INPUT, CompilationStatus.FAILED, CompilationStatus.UNSUPPORTED}:
            return result
        if dry_run:
            return result

        out_root = Path(output_path).resolve()
        written = self.writer.write_artifacts(
            out_root,
            result.artifacts,
            compilation_id=result.compilation_id,
            input_hash=result.input_hash,
            force=force,
        )
        result.written_files = written

        # Run AndroidEngine compliance & P2 static audit
        compliance = get_android_engine().check_compliance(out_root)
        result.android_compliance_passed = compliance.passed
        if not compliance.passed:
            for v in compliance.violations:
                result.diagnostics.append(
                    CompilationDiagnostic(
                        code=v.rule,
                        severity="WARNING",
                        stage="android_engine_compliance",
                        message=v.detail,
                        file_path=v.file,
                    )
                )

        audit_rep = self.audit_engine.audit(bundle.contracts[0], out_root)
        result.p2_audit_static_status = audit_rep.static_overall_status
        result.p2_audit_runtime_status = audit_rep.runtime_overall_status

        if audit_rep.static_overall_status == LayerStatus.FAIL:
            result.status = CompilationStatus.FAILED
        elif result.diagnostics or audit_rep.static_overall_status == LayerStatus.WARN:
            result.status = CompilationStatus.SUCCESS_WITH_WARNINGS

        # Honest Gradle check: only run if gradlew exists inside output_root
        gradlew = out_root / "gradlew"
        if gradlew.is_file():
            build_rep = get_android_engine().run_gradle(out_root, task=":app:compileDebugKotlin")
            result.gradle_build_status = "PASS" if build_rep.passed else "FAIL"
        else:
            result.gradle_build_status = "UNVERIFIED (gradlew/Gradle unavailable in output)"
        return result

    def compile_application(
        self,
        app_contract: ApplicationContract,
        design_system: DesignSystemSpec,
        *,
        output_dir: Optional[Path] = None,
    ) -> AndroidCompilationResult:
        """P9.6: Compile an ApplicationContract into a complete multi-screen Compose project."""
        graph_report = ScreenGraphEngine().validate(app_contract)
        if not graph_report.valid:
            raise ValueError(f"Invalid ScreenGraph: {'; '.join(graph_report.errors)}")

        tok_engine = TokenEngine()
        all_token_refs = [ref for sc in app_contract.shared_components for ref in sc.token_refs]
        for s in app_contract.screens:
            all_token_refs.extend(s.token_refs)
        missing_tokens = tok_engine.validate_token_references(all_token_refs, design_system.dtcg_tokens)
        if missing_tokens:
            raise ValueError(f"Invalid design token references: {'; '.join(missing_tokens)}")

        from ui_designer.core.intelligence_models import ComponentSpec
        existing_cids = {c.component_id for c in design_system.components}
        augmented_ds = design_system.model_copy(deep=True)
        for ref in app_contract.shared_components:
            if ref.component_id not in existing_cids:
                augmented_ds.components.append(
                    ComponentSpec(
                        component_id=ref.component_id,
                        component_type=ref.category,
                        variants=["default"],
                        states=["enabled", "disabled"],
                        min_touch_target_dp=48,
                    )
                )

        bundle = app_contract.to_udc_bundle(augmented_ds)
        cfg = AndroidTargetConfig(
            mode=ProjectMode.NEW,
            package_name=app_contract.package_name,
            application_id=app_contract.application_id,
            min_sdk=app_contract.build_config.min_sdk,
            target_sdk=app_contract.build_config.target_sdk,
            compile_sdk=app_contract.build_config.compile_sdk,
            kotlin_version=app_contract.build_config.kotlin_version,
            agp_version=app_contract.build_config.agp_version,
            compose_bom_version=app_contract.build_config.compose_bom_version,
        )
        ir = self.build_ir(bundle, augmented_ds, config=cfg)
        java_base = f"app/src/main/java/{ir.package_name.replace('.', '/')}"
        app_pascal = to_pascal_identifier(ir.project_name)
        artifacts: List[GeneratedSourceArtifact] = []

        for rel, content in self.theme_gen.emit_files(ir.theme, app_pascal):
            artifacts.append(_artifact(f"{java_base}/{rel}", content, "theme_generator"))
        for rel, content in self.comp_compiler.emit_files(ir.package_name, ir.components):
            artifacts.append(_artifact(f"{java_base}/{rel}", content, "component_compiler"))
        adaptive_kt = self.adaptive_compiler.emit_adaptive_kotlin(
            package_name=ir.package_name,
            form_factors=ir.adaptive.form_factors,
            ime_padding_required=ir.adaptive.ime_padding_required,
        )
        artifacts.append(_artifact(f"{java_base}/adaptive/AdaptiveLayoutScaffold.kt", adaptive_kt, "adaptive_compiler"))

        app_screens_by_id = {s.screen_id: s for s in app_contract.screens}
        camera_enabled = "android.permission.CAMERA" in ir.shell.permissions
        screen_symbols: Dict[str, str] = {}
        for scr in ir.screens:
            spec = app_screens_by_id[scr.screen_id]
            state_kt = self.state_compiler.emit_state_kotlin(
                package_name=ir.package_name,
                pascal_prefix=scr.kotlin_name,
                declared_states=scr.state_ir.states,
                offline_enabled=scr.state_ir.offline_enabled,
            )
            artifacts.append(_artifact(f"{java_base}/state/{scr.kotlin_name}State.kt", state_kt, "state_compiler"))
            nav_actions = [
                (app_screens_by_id[t].name, app_screens_by_id[t].route)
                for t in spec.navigation_targets
            ]
            rel_scr, scr_kt = self.screen_gen.emit_screen_file(
                ir.package_name,
                scr,
                has_camera_scanner=camera_enabled and ("android.permission.CAMERA" in spec.permissions),
                navigation_actions=nav_actions,
                demo_items=list(spec.demo_items),
                use_shared_feedback_views=True,
            )
            artifacts.append(_artifact(f"{java_base}/{rel_scr}", scr_kt, "screen_generator"))
            screen_symbols[scr.route] = f"{scr.kotlin_name}Screen"

        if camera_enabled:
            for rel_cam, cam_kt in self.camera_gen.emit_files(ir.package_name, app_name=ir.project_name):
                artifacts.append(_artifact(rel_cam, cam_kt, "camera_generator"))

        nav_kt = self.nav_compiler.emit_kotlin(ir.package_name, ir.navigation.model_dump(), screen_symbols)
        artifacts.append(_artifact(f"{java_base}/navigation/AppNavigation.kt", nav_kt, "navigation_compiler"))
        for rel, content in self.shell_gen.emit_files(ir.shell, app_pascal, cfg):
            artifacts.append(_artifact(rel, content, "os_shell"))

        artifacts.sort(key=lambda a: a.rel_path)
        acc_diagnostics = self._check_law_acc_001(artifacts)
        if acc_diagnostics:
            return AndroidCompilationResult(
                compilation_id=f"app-{ir.input_hash}",
                status=CompilationStatus.FAILED,
                contract_ids=[c.contract_id for c in bundle.contracts],
                input_hash=ir.input_hash,
                target_config=cfg,
                artifacts=artifacts,
                written_files=[],
                diagnostics=acc_diagnostics,
            )

        written: List[str] = []
        diagnostics: List[CompilationDiagnostic] = []
        status = CompilationStatus.SUCCESS
        android_ok: Optional[bool] = None
        audit_static: LayerStatus = LayerStatus.UNVERIFIED
        audit_runtime: LayerStatus = LayerStatus.UNVERIFIED

        if output_dir is not None:
            target_root = Path(output_dir).resolve()
            written = self.writer.write_artifacts(
                target_root,
                artifacts,
                compilation_id=f"app-{ir.input_hash}",
                input_hash=ir.input_hash,
                force=False,
            )
            comp = get_android_engine().check_compliance(target_root)
            android_ok = comp.passed
            audit_rep = self.audit_engine.audit(bundle.contracts[0], target_root)
            audit_static = audit_rep.static_overall_status
            audit_runtime = audit_rep.runtime_overall_status
            if not comp.passed or audit_static == LayerStatus.WARN:
                status = CompilationStatus.SUCCESS_WITH_WARNINGS
            if audit_static == LayerStatus.FAIL:
                status = CompilationStatus.FAILED

        return AndroidCompilationResult(
            compilation_id=f"app-{ir.input_hash}",
            status=status,
            contract_ids=[c.contract_id for c in bundle.contracts],
            input_hash=ir.input_hash,
            target_config=cfg,
            artifacts=artifacts,
            written_files=written,
            diagnostics=diagnostics,
            android_compliance_passed=android_ok,
            p2_audit_static_status=audit_static,
            p2_audit_runtime_status=audit_runtime,
        )
