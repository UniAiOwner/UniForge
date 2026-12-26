"""E03 (Part 3): Design-System Component Registry (`WS-05`)."""

from __future__ import annotations

from typing import Any, Dict, List

from ui_designer.core.intelligence_models import ComponentSpec
from ui_designer.core.models import TargetPlatform
from ui_designer.design_system.token_engine import _flatten_tokens


class ComponentRegistry:
    """Deterministic registry of atom/molecule/organism design-system components."""

    def __init__(self, seed_defaults: bool = True) -> None:
        self._components: Dict[str, ComponentSpec] = {}
        if seed_defaults:
            self._seed_defaults()

    def _seed_defaults(self) -> None:
        defaults = [
            ComponentSpec(
                component_id="primary_button",
                component_type="atom",
                token_refs={"background": "component.button.background", "foreground": "component.button.foreground"},
                variants=["filled", "tonal"],
                states=["default", "pressed", "disabled", "loading"],
                min_touch_target_dp=48,
                platforms=[TargetPlatform.ANDROID, TargetPlatform.WEB],
            ),
            ComponentSpec(
                component_id="text_input",
                component_type="atom",
                token_refs={"background": "component.input.background", "border": "component.input.border", "error": "component.input.error"},
                variants=["outlined", "filled"],
                states=["default", "focused", "error", "disabled"],
                min_touch_target_dp=48,
                platforms=[TargetPlatform.ANDROID, TargetPlatform.WEB],
            ),
            ComponentSpec(
                component_id="summary_card",
                component_type="molecule",
                token_refs={"background": "component.card.background", "border": "component.card.border"},
                variants=["elevated", "outlined"],
                states=["default", "loading", "empty", "error"],
                min_touch_target_dp=48,
                platforms=[TargetPlatform.ANDROID, TargetPlatform.WEB],
            ),
            ComponentSpec(
                component_id="nav_destination_bar",
                component_type="organism",
                token_refs={"surface": "semantic.surface-container", "active": "semantic.primary"},
                variants=["bottom_bar", "navigation_rail"],
                states=["default", "selected"],
                min_touch_target_dp=48,
                platforms=[TargetPlatform.ANDROID],
            ),
        ]
        for comp in defaults:
            self.register(comp)

    def register(self, spec: ComponentSpec) -> None:
        if spec.component_id in self._components:
            raise ValueError(f"Duplicate component registration: {spec.component_id}")
        if spec.component_type not in {"atom", "molecule", "organism"}:
            raise ValueError(f"Invalid component_type '{spec.component_type}'")
        if not spec.variants or not spec.states:
            raise ValueError(f"Component '{spec.component_id}' must declare variants and states")
        self._components[spec.component_id] = spec

    def list_components(self) -> List[ComponentSpec]:
        return [self._components[k] for k in sorted(self._components.keys())]

    def validate_against_tokens(self, dtcg_doc: Dict[str, Any]) -> List[str]:
        """Verify all registered component token_refs resolve to existing DTCG tokens."""
        leaves = _flatten_tokens(dtcg_doc)
        errors: List[str] = []
        for comp in self.list_components():
            for ref_name, token_path in comp.token_refs.items():
                if token_path not in leaves:
                    errors.append(f"{comp.component_id}.{ref_name}: unknown token ref '{token_path}'")
        return errors
