"""Wave 4 Invariant Tests: `ui_designer.{integrations.adapters._base, autonomous.models, design_intelligence.models, visual_intelligence}`."""

from __future__ import annotations

from ui_designer.autonomous.models import (
    ApplicationBrief,
    AutonomyLevel,
    EngineeringExecutionState,
)
from ui_designer.design_intelligence.models import (
    DesignDirectionProfile,
    DesignSource,
    DesignSystemProfile,
)
from ui_designer.integrations.adapters._base import (
    BasePillarAdapter,
    module_available,
    resolve_pillar_symbol,
)
from ui_designer.visual_intelligence.refinement import RefinementEngine
from ui_designer.visual_intelligence.regression import VisualRegressionEngine


def test_adapters_base_and_design_autonomous_models() -> None:
    assert module_available("json") is True
    assert module_available("nonexistent_xyz_module_123") is False
    dumps_fn = resolve_pillar_symbol("json", "dumps")
    assert dumps_fn({"a": 1}) == '{"a": 1}'
    adapter = BasePillarAdapter()
    assert adapter is not None

    brief = ApplicationBrief(
        app_name="DemoRetail",
        package_name="com.demo.retail",
        purpose="Offline POS billing and GST khata",
    )
    assert brief.app_name == "DemoRetail"
    assert AutonomyLevel.LEVEL_1_PLAN.value == "LEVEL_1_PLAN"
    assert EngineeringExecutionState.CREATED.value == "CREATED"

    src = DesignSource(
        source_id="src-1",
        name="Material 3",
        category="official_design_system",
        url="https://m3.material.io",
        credibility_score=0.98,
    )
    assert src.source_id == "src-1"
    assert DesignDirectionProfile.ENTERPRISE_PRO.value == "ENTERPRISE_PRO"
    assert "light_palette" in DesignSystemProfile.model_fields


def test_visual_refinement_and_regression_engines_instantiate() -> None:
    ref = RefinementEngine()
    reg = VisualRegressionEngine()
    assert ref.generate_proposals([]) == []
    assert hasattr(reg, "compare")
