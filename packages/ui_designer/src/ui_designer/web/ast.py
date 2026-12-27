"""Platform-neutral UniUI-AST intermediate representation (Phase R3.4)."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from ui_designer.core.intelligence_models import DesignSystemSpec, UDCBundle
from ui_designer.design_intelligence.style_gate import ProjectStyleContract, StylePackId

UniUiNodeKind = Literal[
    "screen",
    "layout_grid",
    "card",
    "metric",
    "table",
    "chart",
    "action_button",
    "state_view",
    "currency_text",
    "text",
    "slot",
]


def _to_pascal(name: str) -> str:
    parts = [p for p in re.split(r"[^a-zA-Z0-9]+", name) if p]
    if not parts:
        return "UniScreen"
    joined = "".join(p[0].upper() + p[1:] for p in parts)
    return f"Screen{joined}" if joined[0].isdigit() else joined


class UniUiAstNode(BaseModel):
    """Platform-neutral UI AST node lowered to Android Compose or @unidesign/web-sdk."""

    node_id: str
    kind: UniUiNodeKind
    title: Optional[str] = None
    route: Optional[str] = None
    component_id: Optional[str] = None
    token_refs: List[str] = Field(default_factory=list)
    props: Dict[str, Any] = Field(default_factory=dict)
    children: List[UniUiAstNode] = Field(default_factory=list)
    currency_paise_fields: List[str] = Field(default_factory=list)
    a11y_label: Optional[str] = None
    min_touch_dp: int = 48


class UniUiAstScreen(BaseModel):
    """Platform-neutral screen AST."""

    screen_id: str
    pascal_name: str
    route: str
    title: str
    purpose: str
    sensitive_screen: bool = False
    tabular_numerals: bool = False
    root: UniUiAstNode


class UniUiAstTree(BaseModel):
    """Complete platform-neutral UniUI-AST tree for a project."""

    schema_version: str = "1.0"
    project_name: str
    style_pack_id: str
    composition_mode: str
    a11y_floor: str = "aa_48dp"
    min_touch_dp: int = 48
    screens: List[UniUiAstScreen] = Field(default_factory=list)
    tokens_summary: Dict[str, str] = Field(default_factory=dict)


def _extract_tokens_summary(design_system: DesignSystemSpec) -> Dict[str, str]:
    tokens = design_system.dtcg_tokens
    prim = tokens.get("primitive", {})
    brand = prim.get("color", {}).get("brand", {})
    neutral = prim.get("color", {}).get("neutral", {})
    sem = tokens.get("semantic", {})
    elev = sem.get("elevation", {})
    border = sem.get("border", {})
    touch = sem.get("touch", {})
    radius = prim.get("radius", {})
    return {
        "primary": str(brand.get("light-primary", {}).get("$value", "#2563EB")),
        "on_primary": str(brand.get("on-light-primary", {}).get("$value", "#FFFFFF")),
        "surface": str(neutral.get("white", {}).get("$value", "#FFFFFF")),
        "on_surface": str(neutral.get("slate-900", {}).get("$value", "#0F172A")),
        "outline": str(neutral.get("slate-700", {}).get("$value", "#334155")),
        "elevation_mode": str(elev.get("mode", {}).get("$value", "flat_tonal")),
        "blur_radius": str(elev.get("blur-radius", {}).get("$value", "0dp")).replace("dp", "px"),
        "shadow_offset": str(elev.get("shadow-offset", {}).get("$value", "0dp")).replace("dp", "px"),
        "border_width": str(border.get("width", {}).get("$value", "1dp")).replace("dp", "px"),
        "radius_card": str(radius.get("card", {}).get("$value", "16dp")).replace("dp", "px"),
        "touch_min": str(touch.get("min-target", {}).get("$value", "48dp")).replace("dp", "px"),
    }


def build_uniui_ast(
    bundle: UDCBundle,
    design_system: DesignSystemSpec,
    *,
    style_contract: Optional[ProjectStyleContract] = None,
) -> UniUiAstTree:
    """Lower UDCBundle + DesignSystemSpec (+ optional ProjectStyleContract) into UniUI-AST."""
    ext = design_system.dtcg_tokens.get("$extensions", {})
    pack_id = (
        style_contract.style_pack_id.value
        if style_contract is not None
        else str(ext.get("uniforge.style_pack", StylePackId.BENTO_GRID.value))
    )
    comp_mode = (
        style_contract.composition_mode
        if style_contract is not None
        else str(ext.get("uniforge.composition_mode", "bento_grid"))
    )
    a11y_floor = style_contract.a11y_floor if style_contract is not None else "aa_48dp"
    min_touch_dp = (
        56
        if style_contract is not None
        and (style_contract.operator_speed == "pos_rapid" or style_contract.a11y_floor == "aaa_52dp")
        else 48
    )

    by_route = {c.navigation.route: c for c in bundle.contracts if c.navigation is not None}
    first_contract = bundle.contracts[0]
    ast_screens: List[UniUiAstScreen] = []

    for scr in bundle.screens:
        contract = by_route.get(scr.route, first_contract)
        tnum = bool(
            contract.design_tokens.tabular_numerals_required
            or (style_contract is not None and style_contract.numeric_precision == "financial_tabular")
        )
        sensitive = bool(contract.security_privacy.sensitive_screen or contract.security_privacy.flag_secure)
        pascal = _to_pascal(scr.screen_id)

        children: List[UniUiAstNode] = [
            UniUiAstNode(
                node_id=f"{scr.screen_id}_header_metric",
                kind="metric",
                title=scr.title,
                component_id="uni-metric-card",
                props={"subtitle": scr.purpose, "tabularNumerals": tnum},
                currency_paise_fields=["totalAmountPaise"] if tnum else [],
                a11y_label=f"{scr.title} summary metric",
                min_touch_dp=min_touch_dp,
            ),
            UniUiAstNode(
                node_id=f"{scr.screen_id}_state_view",
                kind="state_view",
                title=f"{scr.title} State",
                component_id="uni-state-card",
                props={"states": list(contract.states)},
                min_touch_dp=min_touch_dp,
            ),
        ]
        if tnum:
            children.append(
                UniUiAstNode(
                    node_id=f"{scr.screen_id}_amount_display",
                    kind="currency_text",
                    title="Total Amount",
                    props={"field": "totalAmountPaise", "formatter": "formatPaiseINR", "type": "bigint"},
                    currency_paise_fields=["totalAmountPaise"],
                    min_touch_dp=min_touch_dp,
                )
            )

        root = UniUiAstNode(
            node_id=f"{scr.screen_id}_root",
            kind="screen",
            title=scr.title,
            route=scr.route,
            props={"compositionMode": comp_mode, "stylePackId": pack_id},
            children=[
                UniUiAstNode(
                    node_id=f"{scr.screen_id}_grid",
                    kind="layout_grid",
                    props={"compositionMode": comp_mode},
                    children=children,
                    min_touch_dp=min_touch_dp,
                )
            ],
            min_touch_dp=min_touch_dp,
        )
        ast_screens.append(
            UniUiAstScreen(
                screen_id=scr.screen_id,
                pascal_name=pascal,
                route=scr.route,
                title=scr.title,
                purpose=scr.purpose,
                sensitive_screen=sensitive,
                tabular_numerals=tnum,
                root=root,
            )
        )

    return UniUiAstTree(
        project_name=bundle.project_name,
        style_pack_id=pack_id,
        composition_mode=comp_mode,
        a11y_floor=a11y_floor,
        min_touch_dp=min_touch_dp,
        screens=ast_screens,
        tokens_summary=_extract_tokens_summary(design_system),
    )
