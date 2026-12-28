"""Typed Compiler Intermediate Representation (IR) for Android Jetpack Compose (`WS-02`)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

from ui_designer.core.models import LayerStatus


class CompilationStatus(str, Enum):
    """Status of a P4 Android compilation run."""

    SUCCESS = "SUCCESS"
    SUCCESS_WITH_WARNINGS = "SUCCESS_WITH_WARNINGS"
    REQUIRES_INPUT = "REQUIRES_INPUT"
    UNSUPPORTED = "UNSUPPORTED"
    FAILED = "FAILED"


class ProjectMode(str, Enum):
    """Target output mode for generated Android files."""

    EXISTING = "existing"
    NEW = "new"


class AndroidTargetConfig(BaseModel):
    """Explicit Android target configuration."""

    model_config = ConfigDict(extra="forbid")

    mode: ProjectMode = ProjectMode.EXISTING
    package_name: Optional[StrictStr] = None
    application_id: Optional[StrictStr] = None
    min_sdk: StrictInt = Field(default=26, ge=21, le=35)
    target_sdk: StrictInt = Field(default=36, ge=26, le=36)
    compile_sdk: StrictInt = Field(default=36, ge=26, le=36)
    kotlin_version: StrictStr = "2.2.20"
    agp_version: StrictStr = "8.13.2"
    compose_bom_version: StrictStr = "2025.10.01"


class CompilationDiagnostic(BaseModel):
    """Structured compiler diagnostic emitted by any pipeline stage."""

    model_config = ConfigDict(extra="forbid")

    code: str
    severity: str  # INFO | WARNING | ERROR
    stage: str
    message: str
    file_path: Optional[str] = None


class SurfacePhysicsIR(BaseModel):
    """Normalized 9-axis surface physics IR for Compose & PlatformSurfaceEffect."""

    model_config = ConfigDict(extra="forbid")

    elevation_mode: str = "flat_tonal"
    card_radius_dp: int = 20
    border_width_dp: int = 1
    blur_dp: float = 0.0
    shadow_offset_dp: int = 0
    min_touch_target_dp: int = 48
    budget_no_blur: bool = False
    composition_mode: str = "bento_grid"


class AndroidThemeIR(BaseModel):
    """Normalized DTCG-to-Compose theme IR."""

    model_config = ConfigDict(extra="forbid")

    package_name: str
    light_colors: Dict[str, str]
    dark_colors: Dict[str, str]
    spacing_dp: Dict[str, int]
    radius_dp: Dict[str, int]
    font_family: str
    tabular_numerals_required: bool
    typography_styles: List[Dict[str, Any]] = Field(default_factory=list)
    motion_physics: str
    motion_stiffness: float
    motion_damping_ratio: float
    style_pack_id: Optional[str] = None
    style_lock_sha256: Optional[str] = None
    surface_physics: SurfacePhysicsIR = Field(default_factory=SurfacePhysicsIR)


class AndroidComponentIR(BaseModel):
    """Normalized reusable Compose component IR."""

    model_config = ConfigDict(extra="forbid")

    component_id: str
    kotlin_name: str
    component_type: str
    variants: List[str]
    states: List[str]
    min_touch_target_dp: int = 48


class AndroidStateIR(BaseModel):
    """Normalized MVI/UDF state and event IR for a screen."""

    model_config = ConfigDict(extra="forbid")

    screen_id: str
    kotlin_prefix: str
    states: List[str]
    offline_enabled: bool = False
    saved_state_keys: List[str] = Field(default_factory=list)
    requires_confirm_dialog: bool = False


class AndroidAdaptiveLayoutIR(BaseModel):
    """Centralized adaptive WindowSizeClass & inset layout IR."""

    model_config = ConfigDict(extra="forbid")

    form_factors: List[str]
    navigation_container: str
    ime_padding_required: bool = True
    foldable_extension_hook: bool = False


class AndroidNavigationIR(BaseModel):
    """Normalized Compose navigation graph IR."""

    model_config = ConfigDict(extra="forbid")

    package_name: str
    entry_route: str
    container_type: str
    routes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]
    deep_links: List[Dict[str, str]] = Field(default_factory=list)
    predictive_back: bool = True


class AndroidShellIR(BaseModel):
    """Normalized Android application shell & manifest IR."""

    model_config = ConfigDict(extra="forbid")

    package_name: str
    application_id: str
    app_name: str
    enable_edge_to_edge: bool = True
    splash_enabled: bool = True
    sensitive_flag_secure: bool = False
    permissions: List[str] = Field(default_factory=list)
    min_sdk: int = 26
    target_sdk: int = 36
    compile_sdk: int = 36


class AndroidScreenIR(BaseModel):
    """Normalized multi-screen Compose IR."""

    model_config = ConfigDict(extra="forbid")

    screen_id: str
    kotlin_name: str
    route: str
    title: str
    purpose: str
    component_names: List[str]
    state_ir: AndroidStateIR
    sensitive_screen: bool = False
    flag_secure: bool = False
    tabular_numerals: bool = False
    hardware_dependencies: List[str] = Field(default_factory=list)


class AndroidProjectIR(BaseModel):
    """Root typed Intermediate Representation for P4 Android compilation."""

    model_config = ConfigDict(extra="forbid")

    project_name: str
    package_name: str
    application_id: str
    mode: ProjectMode
    input_hash: str
    theme: AndroidThemeIR
    components: List[AndroidComponentIR]
    navigation: AndroidNavigationIR
    adaptive: AndroidAdaptiveLayoutIR
    shell: AndroidShellIR
    screens: List[AndroidScreenIR]


class GeneratedSourceArtifact(BaseModel):
    """Deterministic generated file artifact with content hash."""

    model_config = ConfigDict(extra="forbid")

    rel_path: str
    content: str
    sha256: str
    owner_stage: str


class AndroidCompilationResult(BaseModel):
    """Complete typed result of P4 Android Compose compilation & validation."""

    model_config = ConfigDict(extra="forbid")

    compilation_id: str
    status: CompilationStatus
    compiler_version: str = "1.0.0-p4"
    contract_ids: List[str] = Field(default_factory=list)
    input_hash: str
    target_config: AndroidTargetConfig
    artifacts: List[GeneratedSourceArtifact] = Field(default_factory=list)
    written_files: List[str] = Field(default_factory=list)
    diagnostics: List[CompilationDiagnostic] = Field(default_factory=list)
    unsupported_requirements: List[str] = Field(default_factory=list)
    android_compliance_passed: Optional[StrictBool] = None
    p2_audit_static_status: Optional[LayerStatus] = None
    p2_audit_runtime_status: LayerStatus = LayerStatus.UNVERIFIED
    gradle_build_status: str = "UNVERIFIED"


class BentoGridSpec(BaseModel):
    """Typed Bento Grid geometry contract for GATE-BENTO-SPAN (`S_k = k*u + (k-1)*g`)."""

    model_config = ConfigDict(extra="forbid")

    columns: StrictInt = Field(ge=1, le=12)
    unit_dp: float = Field(gt=0.0)
    gutter_dp: StrictInt = Field(ge=0)
    module_count: StrictInt = Field(ge=1, le=9)
    span_widths_dp: List[float] = Field(default_factory=list)


class SurfaceContainerSpec(BaseModel):
    """Typed concentric corner radius contract for GATE-RADIUS-MATH (`|R_outer - (R_inner + P)| <= 0.5dp`)."""

    model_config = ConfigDict(extra="forbid")

    surface_id: StrictStr
    outer_radius_dp: float = Field(ge=0.0)
    inner_radius_dp: float = Field(ge=0.0)
    padding_dp: float = Field(ge=0.0)

