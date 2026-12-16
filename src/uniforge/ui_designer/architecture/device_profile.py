"""P10.1: Device Environment Profiler & Window/Accessibility Classification."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, model_validator


class WindowWidthClass(str, Enum):
    COMPACT = "compact"
    MEDIUM = "medium"
    EXPANDED = "expanded"
    UNKNOWN = "unknown"


class DisplayBand(str, Enum):
    """Fine-grained runtime display band including narrow (<360dp) compact phones."""

    COMPACT_NARROW = "compact_narrow"
    COMPACT = "compact"
    MEDIUM = "medium"
    EXPANDED = "expanded"
    UNKNOWN = "unknown"


class WindowHeightClass(str, Enum):
    COMPACT = "compact"
    MEDIUM = "medium"
    EXPANDED = "expanded"


class DeviceFormFactor(str, Enum):
    PHONE = "phone"
    TABLET = "tablet"
    FOLDABLE = "foldable"
    EXTERNAL_DISPLAY = "external_display"
    UNKNOWN = "unknown"


class FoldPosture(str, Enum):
    NONE = "none"
    FLAT = "flat"
    HALF_OPEN_BOOK = "half_open_book"
    HALF_OPEN_TABLETOP = "half_open_tabletop"
    UNKNOWN = "unknown"


class HingeType(str, Enum):
    NONE = "none"
    SEPARATING = "separating"
    OCCLUDING = "occluding"
    NON_SEPARATING = "non_separating"


class OrientationMode(str, Enum):
    PORTRAIT = "portrait"
    LANDSCAPE = "landscape"
    SQUARE = "square"


class ThemePreference(str, Enum):
    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


class AccessibilityProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    font_scale: StrictFloat = Field(default=1.0, gt=0.0, le=4.0)
    reduced_motion: StrictBool = False
    touch_exploration_enabled: StrictBool = False
    high_contrast_requested: StrictBool = False
    min_touch_target_dp: StrictInt = Field(default=48, ge=48, le=96)


class DeviceEnvironmentProfile(BaseModel):
    """P10.1 runtime device & window profile (derived from configuration, never model-name hardcoded)."""

    model_config = ConfigDict(extra="forbid")

    width_dp: StrictInt = Field(gt=0)
    height_dp: StrictInt = Field(gt=0)
    density_dpi: StrictInt = Field(default=420, ge=120, le=800)
    form_factor: DeviceFormFactor = DeviceFormFactor.PHONE
    fold_posture: FoldPosture = FoldPosture.NONE
    hinge_type: HingeType = HingeType.NONE
    hinge_width_dp: StrictInt = Field(default=0, ge=0, le=200)
    has_touch: StrictBool = True
    has_keyboard: StrictBool = False
    has_pointer: StrictBool = False
    theme_preference: ThemePreference = ThemePreference.SYSTEM
    dynamic_color_available: StrictBool = True
    insets_top_dp: StrictInt = Field(default=24, ge=0, le=200)
    insets_bottom_dp: StrictInt = Field(default=24, ge=0, le=200)
    accessibility: AccessibilityProfile = Field(default_factory=AccessibilityProfile)

    @model_validator(mode="after")
    def _validate_hinge(self) -> "DeviceEnvironmentProfile":
        if self.hinge_width_dp >= self.width_dp and self.fold_posture == FoldPosture.HALF_OPEN_BOOK:
            raise ValueError("Hinge width cannot exceed available window width")
        return self

    @property
    def width_class(self) -> WindowWidthClass:
        if self.form_factor == DeviceFormFactor.UNKNOWN and self.width_dp <= 0:
            return WindowWidthClass.UNKNOWN
        if self.width_dp >= 840:
            return WindowWidthClass.EXPANDED
        if self.width_dp >= 600:
            return WindowWidthClass.MEDIUM
        return WindowWidthClass.COMPACT

    @property
    def display_band(self) -> DisplayBand:
        """Classify viewport width into fine-grained DisplayBand."""
        if self.form_factor == DeviceFormFactor.UNKNOWN and self.width_dp <= 0:
            return DisplayBand.UNKNOWN
        if self.width_dp >= 840:
            return DisplayBand.EXPANDED
        if self.width_dp >= 600:
            return DisplayBand.MEDIUM
        if self.width_dp < 360:
            return DisplayBand.COMPACT_NARROW
        return DisplayBand.COMPACT

    @property
    def height_class(self) -> WindowHeightClass:
        if self.height_dp >= 900:
            return WindowHeightClass.EXPANDED
        if self.height_dp >= 480:
            return WindowHeightClass.MEDIUM
        return WindowHeightClass.COMPACT

    @property
    def orientation(self) -> OrientationMode:
        if self.width_dp > self.height_dp:
            return OrientationMode.LANDSCAPE
        if self.height_dp > self.width_dp:
            return OrientationMode.PORTRAIT
        return OrientationMode.SQUARE


def classify_device_profile(
    *,
    width_dp: int,
    height_dp: int,
    density_dpi: int = 420,
    form_factor: Optional[DeviceFormFactor] = None,
    fold_posture: FoldPosture = FoldPosture.NONE,
    hinge_type: HingeType = HingeType.NONE,
    hinge_width_dp: int = 0,
    font_scale: float = 1.0,
    reduced_motion: bool = False,
    touch_exploration_enabled: bool = False,
    theme_preference: ThemePreference = ThemePreference.SYSTEM,
) -> DeviceEnvironmentProfile:
    """Deterministically build and classify a DeviceEnvironmentProfile."""
    inferred_ff = form_factor
    if inferred_ff is None:
        if fold_posture != FoldPosture.NONE or hinge_type != HingeType.NONE:
            inferred_ff = DeviceFormFactor.FOLDABLE
        elif min(width_dp, height_dp) >= 600:
            inferred_ff = DeviceFormFactor.TABLET
        else:
            inferred_ff = DeviceFormFactor.PHONE
    return DeviceEnvironmentProfile(
        width_dp=width_dp,
        height_dp=height_dp,
        density_dpi=density_dpi,
        form_factor=inferred_ff,
        fold_posture=fold_posture,
        hinge_type=hinge_type,
        hinge_width_dp=hinge_width_dp,
        theme_preference=theme_preference,
        accessibility=AccessibilityProfile(
            font_scale=float(font_scale),
            reduced_motion=reduced_motion,
            touch_exploration_enabled=touch_exploration_enabled,
            min_touch_target_dp=52 if touch_exploration_enabled else 48,
        ),
    )
