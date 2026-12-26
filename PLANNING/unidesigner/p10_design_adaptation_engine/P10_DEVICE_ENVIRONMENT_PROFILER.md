# P10.1 Device Environment Profiler

**Source:** [device_profile.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/architecture/device_profile.py)

- `DeviceEnvironmentProfile` (`extra="forbid"`): captures `width_dp`, `height_dp`, `density_dpi`, `form_factor`, `fold_posture`, `hinge_type`, `hinge_width_dp`, `has_touch`, `has_keyboard`, `has_pointer`, `theme_preference`, `dynamic_color_available`, `insets_top_dp`, `insets_bottom_dp`, and `AccessibilityProfile`.
- Deterministic `width_class` (`COMPACT < 600dp`, `MEDIUM 600..839dp`, `EXPANDED >= 840dp`), `height_class`, and `orientation` (`PORTRAIT`, `LANDSCAPE`, `SQUARE`).
- Zero-dimension and `hinge_width_dp >= width_dp` adversarial inputs fail closed.
