"""Typed P5 Visual QA & Runtime Verification Contracts (`WS-01`)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StrictStr

from ui_designer.core.models import LayerId, LayerStatus


class BuildGateStatus(str, Enum):
    """Distinct build-and-install verification outcomes."""

    BUILD_PASS = "BUILD_PASS"
    BUILD_FAIL = "BUILD_FAIL"
    BUILD_BLOCKED_TOOLING = "BUILD_BLOCKED_TOOLING"
    BUILD_BLOCKED_ENVIRONMENT = "BUILD_BLOCKED_ENVIRONMENT"
    BUILD_NOT_APPLICABLE = "BUILD_NOT_APPLICABLE"


class VisualComparisonStatus(str, Enum):
    """Visual baseline comparison outcomes."""

    BASELINE_MISSING = "BASELINE_MISSING"
    VISUAL_PASS = "VISUAL_PASS"
    VISUAL_WARN = "VISUAL_WARN"
    VISUAL_FAIL = "VISUAL_FAIL"
    VISUAL_UNVERIFIED = "VISUAL_UNVERIFIED"


class AccessibilityRuntimeStatus(str, Enum):
    """Distinguishes automated runtime semantics from TalkBack validation."""

    SEMANTICS_PASS = "SEMANTICS_PASS"
    TOUCH_TARGET_PASS = "TOUCH_TARGET_PASS"
    TALKBACK_UNVERIFIED = "TALKBACK_UNVERIFIED"
    ACCESSIBILITY_FAIL = "ACCESSIBILITY_FAIL"
    UNVERIFIED = "UNVERIFIED"


class AndroidDeviceInfo(BaseModel):
    """Truthful Android device/emulator descriptor (None when unavailable)."""

    model_config = ConfigDict(extra="forbid")

    serial: StrictStr
    state: StrictStr  # device | offline | unauthorized | unknown
    is_emulator: bool = False
    api_level: Optional[StrictInt] = None
    android_release: Optional[StrictStr] = None
    model: Optional[StrictStr] = None
    manufacturer: Optional[StrictStr] = None
    resolution: Optional[StrictStr] = None
    density_dpi: Optional[StrictInt] = None


class RuntimeEnvironmentReport(BaseModel):
    """Snapshot of host SDK, build tools, and connected ADB targets."""

    model_config = ConfigDict(extra="forbid")

    java_available: bool = False
    java_version: Optional[str] = None
    android_home: Optional[str] = None
    adb_path: Optional[str] = None
    adb_version: Optional[str] = None
    gradle_available: bool = False
    gradle_path: Optional[str] = None
    gradle_version: Optional[str] = None
    gradle_source: Optional[str] = None
    kotlinc_available: bool = False
    emulator_available: bool = False
    devices: List[AndroidDeviceInfo] = Field(default_factory=list)
    ready_device_serials: List[str] = Field(default_factory=list)


class BuildGateResult(BaseModel):
    """Outcome of WS-03 Android build and install gate."""

    model_config = ConfigDict(extra="forbid")

    status: BuildGateStatus
    project_path: str
    gradlew_path: Optional[str] = None
    apk_path: Optional[str] = None
    apk_sha256: Optional[str] = None
    installed_on_device: Optional[str] = None
    exit_code: Optional[int] = None
    details: str
    limitations: List[str] = Field(default_factory=list)


class RuntimeTestCase(BaseModel):
    """Single deterministic runtime test plan item."""

    model_config = ConfigDict(extra="forbid")

    test_id: StrictStr
    layer_id: LayerId
    category: StrictStr  # navigation | state | adaptive | accessibility | lifecycle | performance | privacy | visual
    expected_behavior: StrictStr
    route_or_target: Optional[StrictStr] = None


class RuntimeTestResult(BaseModel):
    """Observed runtime execution outcome for a RuntimeTestCase."""

    model_config = ConfigDict(extra="forbid")

    test_id: StrictStr
    layer_id: LayerId
    category: StrictStr
    expected_behavior: StrictStr
    actual_behavior: StrictStr
    status: LayerStatus
    environment_fingerprint: StrictStr
    artifact_refs: List[str] = Field(default_factory=list)
    failure_details: Optional[str] = None
    limitations: List[str] = Field(default_factory=list)
    executed_at: StrictStr
    project_hash: StrictStr


class ScreenshotArtifact(BaseModel):
    """Metadata and SHA-256 provenance for a real device/emulator screenshot."""

    model_config = ConfigDict(extra="forbid")

    screenshot_id: StrictStr
    test_id: StrictStr
    file_path: StrictStr
    device_serial: StrictStr
    api_level: Optional[StrictInt] = None
    android_release: Optional[StrictStr] = None
    resolution: Optional[StrictStr] = None
    density_dpi: Optional[StrictInt] = None
    orientation: StrictStr = "portrait"
    route: StrictStr = "entry"
    build_hash: StrictStr
    captured_at: StrictStr
    sha256: StrictStr


class VisualComparisonResult(BaseModel):
    """Pixel-level visual regression comparison outcome."""

    model_config = ConfigDict(extra="forbid")

    comparison_id: StrictStr
    screenshot_id: StrictStr
    status: VisualComparisonStatus
    baseline_path: Optional[str] = None
    diff_image_path: Optional[str] = None
    diff_ratio: Optional[StrictFloat] = None
    changed_pixels: Optional[StrictInt] = None
    total_pixels: Optional[StrictInt] = None
    warn_threshold: StrictFloat = 0.005
    fail_threshold: StrictFloat = 0.02
    ignored_regions: List[str] = Field(default_factory=list)
    details: str


class LayerEvidence(BaseModel):
    """Separated static vs runtime/visual/accessibility/performance evidence per layer."""

    model_config = ConfigDict(extra="forbid")

    layer_id: LayerId
    static_status: LayerStatus
    runtime_status: LayerStatus = LayerStatus.UNVERIFIED
    visual_status: LayerStatus = LayerStatus.UNVERIFIED
    accessibility_status: LayerStatus = LayerStatus.UNVERIFIED
    performance_status: LayerStatus = LayerStatus.UNVERIFIED
    evidence_refs: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


class RuntimeVerificationPlan(BaseModel):
    """Machine-readable P5 verification plan derived from UDC + P4 project."""

    model_config = ConfigDict(extra="forbid")

    plan_id: StrictStr
    project_path: str
    contract_id: str
    project_hash: str
    test_cases: List[RuntimeTestCase] = Field(default_factory=list)


class P5VerificationReport(BaseModel):
    """Complete deterministic P5 Visual QA & Runtime Verification report."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    project_path: str
    contract_id: str
    environment: RuntimeEnvironmentReport
    build_gate: BuildGateResult
    plan: RuntimeVerificationPlan
    test_results: List[RuntimeTestResult] = Field(default_factory=list)
    screenshots: List[ScreenshotArtifact] = Field(default_factory=list)
    visual_comparisons: List[VisualComparisonResult] = Field(default_factory=list)
    layer_evidence: List[LayerEvidence] = Field(default_factory=list)
    privacy_findings: List[Dict[str, Any]] = Field(default_factory=list)
    overall_runtime_status: LayerStatus = LayerStatus.UNVERIFIED
    limitations: List[str] = Field(default_factory=list)
