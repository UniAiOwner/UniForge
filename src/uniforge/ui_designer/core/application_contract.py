"""P9.1: Application-Level Design Contract (`ApplicationContract`) & Multi-Screen Spec."""

from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, model_validator

from uniforge.ui_designer.core.contracts import UniDesignContract, validate_udc
from uniforge.ui_designer.core.intelligence_models import (
    DesignSystemSpec,
    EngineMetadata,
    EngineStatus,
    NavigationEdge,
    NavigationTopology,
    RichProductContext,
    ScreenComposition,
    ScreenStateSpec,
    UDCBundle,
)
from uniforge.ui_designer.core.models import (
    AccessibilityConfiguration,
    ArchitectureConfiguration,
    ComponentContract,
    ContractProvenance,
    DesignTokenConfiguration,
    LayerId,
    NavigationConfiguration,
    ProductContext,
    SecurityPrivacyConfiguration,
    TargetConfiguration,
    TargetPlatform,
)

_ALL_P9_STATES = ("loading", "content", "empty", "error", "offline")
_PKG_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")


class NavigationArgumentSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: StrictStr = Field(min_length=1)
    arg_type: StrictStr = "string"
    required: StrictBool = True
    default_value: Optional[StrictStr] = None


class NavigationEdgeSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_screen_id: StrictStr = Field(min_length=1)
    to_screen_id: StrictStr = Field(min_length=1)
    action_id: StrictStr = Field(min_length=1)
    label: StrictStr = Field(min_length=1)
    arguments: List[NavigationArgumentSpec] = Field(default_factory=list)


class ComponentRefSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component_id: StrictStr = Field(min_length=1)
    category: StrictStr = Field(min_length=1)
    token_refs: List[StrictStr] = Field(default_factory=list)
    accessibility_label: StrictStr = Field(min_length=1)


class ApplicationScreenSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    screen_id: StrictStr = Field(min_length=1)
    name: StrictStr = Field(min_length=1)
    route: StrictStr = Field(min_length=1)
    screen_type: StrictStr = Field(min_length=1)  # dashboard | search | list | form | detail | settings
    purpose: StrictStr = Field(min_length=1)
    component_ids: List[StrictStr] = Field(min_length=1)
    token_refs: List[StrictStr] = Field(default_factory=lambda: ["color.primary", "color.surface", "spacing.md"])
    required_states: List[StrictStr] = Field(default_factory=lambda: list(_ALL_P9_STATES))
    events: List[StrictStr] = Field(default_factory=lambda: ["Refresh", "Retry", "PrimaryAction", "MarkEmpty", "ReportError"])
    navigation_targets: List[StrictStr] = Field(default_factory=list)
    permissions: List[StrictStr] = Field(default_factory=list)
    offline_enabled: StrictBool = True
    requires_confirm_dialog: StrictBool = False
    sensitive_screen: StrictBool = True
    demo_items: List[StrictStr] = Field(default_factory=list)


class ApplicationBuildSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    min_sdk: StrictInt = Field(default=26, ge=21, le=35)
    target_sdk: StrictInt = Field(default=35, ge=26, le=36)
    compile_sdk: StrictInt = Field(default=35, ge=26, le=36)
    kotlin_version: StrictStr = "2.0.21"
    agp_version: StrictStr = "8.7.2"
    compose_bom_version: StrictStr = "2024.10.01"


class ApplicationContract(BaseModel):
    """P9.1 Application-Level Design Contract (reusable across any multi-screen app)."""

    model_config = ConfigDict(extra="forbid")

    contract_version: StrictStr = "1.0"
    application_id: StrictStr = Field(min_length=3)
    package_name: StrictStr = Field(min_length=3)
    project_name: StrictStr = Field(min_length=1)
    app_name: StrictStr = Field(min_length=1)
    target_platform: TargetPlatform = TargetPlatform.ANDROID
    design_system_ref: StrictStr = Field(min_length=1)
    start_screen_id: StrictStr = Field(min_length=1)
    screens: List[ApplicationScreenSpec] = Field(min_length=1)
    navigation_edges: List[NavigationEdgeSpec] = Field(default_factory=list)
    shared_components: List[ComponentRefSpec] = Field(min_length=1)
    permissions: List[StrictStr] = Field(default_factory=list)
    flag_secure: StrictBool = True
    build_config: ApplicationBuildSpec = Field(default_factory=ApplicationBuildSpec)

    @model_validator(mode="after")
    def _validate_structure(self) -> "ApplicationContract":
        if not _PKG_RE.fullmatch(self.package_name):
            raise ValueError(f"Invalid Android package_name '{self.package_name}'")
        if not _PKG_RE.fullmatch(self.application_id):
            raise ValueError(f"Invalid Android application_id '{self.application_id}'")

        screen_ids = [s.screen_id for s in self.screens]
        if len(set(screen_ids)) != len(screen_ids):
            raise ValueError("Duplicate screen_id detected in ApplicationContract")

        routes = [s.route for s in self.screens]
        if len(set(routes)) != len(routes):
            raise ValueError("Duplicate route detected in ApplicationContract")

        comp_ids = [c.component_id for c in self.shared_components]
        if len(set(comp_ids)) != len(comp_ids):
            raise ValueError("Duplicate component_id detected in shared_components")

        screen_id_set = set(screen_ids)
        if self.start_screen_id not in screen_id_set:
            raise ValueError(f"start_screen_id '{self.start_screen_id}' does not exist in screens")

        comp_id_set = set(comp_ids)
        for s in self.screens:
            for cid in s.component_ids:
                if cid not in comp_id_set:
                    raise ValueError(f"Screen '{s.screen_id}' references unknown component '{cid}'")
            for tgt in s.navigation_targets:
                if tgt not in screen_id_set:
                    raise ValueError(f"Screen '{s.screen_id}' references unknown navigation target '{tgt}'")

        for edge in self.navigation_edges:
            if edge.from_screen_id not in screen_id_set:
                raise ValueError(f"Navigation edge references unknown source '{edge.from_screen_id}'")
            if edge.to_screen_id not in screen_id_set:
                raise ValueError(f"Navigation edge references unknown target '{edge.to_screen_id}'")

        return self

    def to_udc_bundle(self, design_system: DesignSystemSpec, context: Optional[RichProductContext] = None) -> UDCBundle:
        """Compile ApplicationContract + DesignSystemSpec into a P1-validated UDCBundle."""
        by_id: Dict[str, ApplicationScreenSpec] = {s.screen_id: s for s in self.screens}
        start_route = by_id[self.start_screen_id].route
        routes = [s.route for s in self.screens]

        nav_edges: List[NavigationEdge] = []
        for e in self.navigation_edges:
            nav_edges.append(
                NavigationEdge(
                    source_route=by_id[e.from_screen_id].route,
                    target_route=by_id[e.to_screen_id].route,
                    auth_required=by_id[e.to_screen_id].sensitive_screen,
                )
            )

        topology = NavigationTopology(
            entry_route=start_route,
            container="adaptive_navigation_suite" if len(routes) > 1 else "single_screen",
            routes=routes,
            edges=nav_edges,
            predictive_back=True,
        )

        # Build canonical Layer list: include L11 when CAMERA permission is declared
        all_layers = [
            LayerId.L01, LayerId.L02, LayerId.L03, LayerId.L04,
            LayerId.L05, LayerId.L06, LayerId.L07, LayerId.L08,
            LayerId.L09, LayerId.L10, LayerId.L12, LayerId.L13, LayerId.L14,
        ]
        if "android.permission.CAMERA" in self.permissions:
            all_layers.insert(10, LayerId.L11)
            excluded_layers = {}
        else:
            excluded_layers = {LayerId.L11: "No camera/hardware media permission declared."}

        state_contracts = [
            ScreenStateSpec(state_id="loading", trigger="initial_fetch", behavior="Show skeleton placeholder"),
            ScreenStateSpec(state_id="content", trigger="data_ready", behavior="Render interactive screen content"),
            ScreenStateSpec(state_id="empty", trigger="zero_items", behavior="Show empty state with primary CTA", recovery_action="create_or_refresh"),
            ScreenStateSpec(state_id="error", trigger="operation_failed", behavior="Show actionable error banner", recovery_action="retry"),
            ScreenStateSpec(state_id="offline", trigger="network_unavailable", behavior="Use local cache and show sync badge", recovery_action="queue_sync"),
        ]
        comp_contracts = [
            ComponentContract(
                id=c.component_id,
                type=c.component_type,
                min_touch_target_dp=c.min_touch_target_dp,
                states=c.states,
            )
            for c in design_system.components
        ]
        app_lower = self.app_name.lower()
        if "pharmacy" in app_lower:
            domain_val = "PHARMACY"
        elif "retail" in app_lower or "pos" in app_lower:
            domain_val = "RETAIL_POS"
        else:
            domain_val = "WORKSPACE"

        contracts: List[UniDesignContract] = []
        screen_compositions: List[ScreenComposition] = []
        for s in self.screens:
            cid = f"udc.{self.project_name.lower()}.{s.screen_id}.v1"
            contract = UniDesignContract(
                contract_version="1.0",
                contract_id=cid,
                product_context=ProductContext(
                    project_name=self.project_name,
                    domain=domain_val,
                    archetype=design_system.archetype,
                    offline_first=s.offline_enabled,
                ),
                target=TargetConfiguration(
                    platform=self.target_platform,
                    stack="kotlin_compose" if self.target_platform.value == "android" else self.target_platform.value,
                    form_factors=["compact", "medium", "expanded"],
                ),
                design_tokens=DesignTokenConfiguration(
                    dtcg_version=design_system.dtcg_version,
                    themes=["light", "dark"],
                    tabular_numerals_required=design_system.typography.tabular_numerals_required,
                ),
                architecture=ArchitectureConfiguration(
                    applicable_layers=all_layers,
                    excluded_layers=excluded_layers,
                ),
                navigation=NavigationConfiguration(
                    route=s.route,
                    container=topology.container,
                    predictive_back=True,
                ),
                states=list(s.required_states),
                components=comp_contracts,
                accessibility=AccessibilityConfiguration(
                    touch_target_min_dp=48,
                    min_contrast_ratio=4.5,
                    rtl_required=True,
                    font_scale_max=2.0,
                ),
                security_privacy=SecurityPrivacyConfiguration(
                    sensitive_screen=s.sensitive_screen,
                    flag_secure=self.flag_secure,
                    destructive_confirm_required=s.requires_confirm_dialog,
                ),
                provenance=ContractProvenance(
                    generated_by="uniforge.ui_designer.application_contract",
                    source_patterns=[],
                ),
            )
            vres = validate_udc(contract)
            if not vres.valid:
                raise ValueError(f"Contract validation failed for '{s.screen_id}': {'; '.join(vres.errors)}")
            contracts.append(contract)
            screen_compositions.append(
                ScreenComposition(
                    screen_id=s.screen_id,
                    title=s.name,
                    route=s.route,
                    purpose=s.purpose,
                    component_ids=list(s.component_ids),
                    state_contracts=state_contracts,
                )
            )

        bid = hashlib.sha256(f"{self.application_id}:{','.join(routes)}".encode("utf-8")).hexdigest()[:12]
        meta = EngineMetadata(
            engine_id="P9_APP_CONTRACT",
            engine_version="1.0.0",
            operation_id=f"op-{bid}",
            input_hash=bid,
            status=EngineStatus.SUCCESS,
        )
        return UDCBundle(
            bundle_id=f"app-{bid}",
            project_name=self.project_name,
            navigation=topology,
            screens=screen_compositions,
            contracts=contracts,
            assumptions=[],
            metadata=meta,
        )

