"""E05: Deterministic Design Composition Engine & UDC Bundle Synthesizer (`WS-07`)."""

from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Optional, Tuple

from ui_designer.core.contracts import UniDesignContract, validate_udc
from ui_designer.core.intelligence_models import (
    DesignPatternCard,
    DesignSystemSpec,
    EngineMetadata,
    EngineStatus,
    NavigationEdge,
    NavigationTopology,
    RichProductContext,
    ScreenComposition,
    ScreenStateSpec,
    UDCBundle,
    VisualReferenceProfile,
)
from ui_designer.core.models import (
    AccessibilityConfiguration,
    ArchitectureConfiguration,
    ComponentContract,
    ContractProvenance,
    DesignTokenConfiguration,
    NavigationConfiguration,
    ProductContext,
    SecurityPrivacyConfiguration,
    TargetConfiguration,
)

_SCREEN_TEMPLATES: Dict[str, Tuple[Tuple[str, str, str, str], ...]] = {
    "RETAIL_POS": (
        ("billing_pos", "pos/billing", "New Sale", "High-frequency POS cart and payment checkout"),
        ("inventory_dashboard", "pos/inventory", "Inventory", "Stock levels, low-stock alerts, and inward bills"),
        ("customer_khata", "pos/khata", "Customer Khata", "Due balances and settlement ledger"),
    ),
    "PHARMACY": (
        ("dispense_cart", "pharmacy/dispense", "Dispense Cart", "FEFO batch dispensing and billing"),
        ("batch_expiry", "pharmacy/expiry", "Batch & Expiry", "Medicine batch inventory and expiry alerts"),
        ("purchase_bill", "pharmacy/purchase", "Purchase Bill", "Supplier inward bill entry"),
    ),
    "FINTECH": (
        ("ledger_overview", "fintech/overview", "Ledger Overview", "Net balance hero card and daily cashflow"),
        ("journal_entries", "fintech/journal", "Journal", "Double-entry debit/credit ledger"),
    ),
    "CLI": (
        ("cli_status", "cli/status", "Suite Status", "Terminal status and diagnostic summary"),
    ),
}


def _slug_id(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_.-]+", "_", text.strip().lower()).strip("_")
    return cleaned or "uniapp"


class DesignCompositionEngine:
    """Synthesizes E01-E04 outputs into validated UDC v1.0 screen bundles."""

    ENGINE_ID = "E05_DESIGN_COMPOSITION"
    ENGINE_VERSION = "1.0.0"

    def compose(
        self,
        context: RichProductContext,
        design_system: DesignSystemSpec,
        *,
        patterns: Optional[List[DesignPatternCard]] = None,
        visual_references: Optional[List[VisualReferenceProfile]] = None,
    ) -> UDCBundle:
        """Compose a deterministic, P1-validated UDCBundle from Plane-A artifacts."""
        if not design_system.validation.valid:
            raise ValueError(f"Cannot compose with invalid DesignSystemSpec: {design_system.validation.errors}")

        templates = _SCREEN_TEMPLATES.get(
            context.domain,
            (
                ("workspace_home", "workspace/home", "Workspace Home", "Primary metrics and quick actions"),
                ("detail_inspector", "workspace/detail", "Detail View", "Structured item editor and states"),
            ),
        )

        base_states = ["loading", "content", "empty", "error"]
        if context.offline_first:
            base_states.append("offline")

        routes = [t[1] for t in templates]
        if len(set(routes)) != len(routes):
            raise ValueError("Duplicate navigation routes in composition templates")

        entry_route = routes[0]
        edges = [
            NavigationEdge(source_route=entry_route, target_route=r, auth_required=("sensitive_screen_flag_secure_recommended" in context.security_constraints))
            for r in routes[1:]
        ]
        nav_topology = NavigationTopology(
            entry_route=entry_route,
            container="adaptive_rail_or_bottom_bar",
            routes=routes,
            edges=edges,
            predictive_back=True,
        )

        # Validate topology connectivity
        for edge in nav_topology.edges:
            if edge.target_route not in routes or edge.source_route not in routes:
                raise ValueError(f"Orphan navigation edge: {edge.source_route} -> {edge.target_route}")

        state_contracts = [
            ScreenStateSpec(state_id="loading", trigger="initial_fetch", behavior="Show skeleton placeholder"),
            ScreenStateSpec(state_id="content", trigger="data_ready", behavior="Render interactive screen content"),
            ScreenStateSpec(state_id="empty", trigger="zero_items", behavior="Show empty state with primary CTA", recovery_action="create_or_refresh"),
            ScreenStateSpec(state_id="error", trigger="operation_failed", behavior="Show actionable error banner", recovery_action="retry"),
        ]
        if context.offline_first:
            state_contracts.append(
                ScreenStateSpec(state_id="offline", trigger="network_unavailable", behavior="Use local cache and show sync badge", recovery_action="queue_sync")
            )

        proj_slug = _slug_id(context.project_name)
        pattern_ids = sorted({p.pattern_id for p in (patterns or [])} | set(design_system.source_pattern_ids))
        ref_ids = [r.reference_id for r in (visual_references or [])]

        screens: List[ScreenComposition] = []
        contracts: List[UniDesignContract] = []
        comp_contracts = [
            ComponentContract(
                id=c.component_id,
                type=c.component_type,
                min_touch_target_dp=c.min_touch_target_dp,
                states=c.states,
            )
            for c in design_system.components
        ]

        sensitive = bool(context.security_constraints)
        for screen_id, route, title, purpose in templates:
            screens.append(
                ScreenComposition(
                    screen_id=screen_id,
                    route=route,
                    title=title,
                    purpose=purpose,
                    component_ids=[c.component_id for c in design_system.components],
                    state_contracts=state_contracts,
                )
            )
            udc = UniDesignContract(
                contract_version="1.0",
                contract_id=f"udc.{proj_slug}.{screen_id}.v1",
                product_context=ProductContext(
                    project_name=context.project_name,
                    domain=context.domain,
                    archetype=context.archetype,
                    offline_first=context.offline_first,
                ),
                target=TargetConfiguration(
                    platform=context.platforms[0],
                    stack="kotlin_compose" if context.platforms[0].value == "android" else context.platforms[0].value,
                    form_factors=context.form_factors,
                ),
                design_tokens=DesignTokenConfiguration(
                    dtcg_version=design_system.dtcg_version,
                    themes=["light", "dark"],
                    tabular_numerals_required=design_system.typography.tabular_numerals_required,
                ),
                architecture=ArchitectureConfiguration(
                    applicable_layers=context.applicable_layers,
                    excluded_layers=context.excluded_layers,
                ),
                navigation=NavigationConfiguration(
                    route=route,
                    container=nav_topology.container,
                    predictive_back=True,
                ),
                states=base_states,
                components=comp_contracts,
                accessibility=AccessibilityConfiguration(
                    touch_target_min_dp=48,
                    min_contrast_ratio=4.5,
                    rtl_required=True,
                    font_scale_max=2.0,
                ),
                security_privacy=SecurityPrivacyConfiguration(
                    sensitive_screen=sensitive,
                    flag_secure=sensitive,
                    destructive_confirm_required=True,
                ),
                provenance=ContractProvenance(
                    generated_by="ui_designer.composition",
                    source_patterns=pattern_ids,
                ),
                extensions={"visual_reference_ids": ref_ids} if ref_ids else {},
            )
            val = validate_udc(udc)
            if not val.valid:
                raise ValueError(f"Composed UDC failed P1 validation: {val.errors}")
            contracts.append(udc)

        in_hash = hashlib.sha256(
            f"{context.metadata.input_hash}:{design_system.archetype}:{','.join(pattern_ids)}".encode("utf-8")
        ).hexdigest()[:16]

        return UDCBundle(
            bundle_id=f"bundle-{proj_slug}-{in_hash[:10]}",
            project_name=context.project_name,
            navigation=nav_topology,
            screens=screens,
            contracts=contracts,
            assumptions=list(context.assumptions),
            metadata=EngineMetadata(
                engine_id=self.ENGINE_ID,
                engine_version=self.ENGINE_VERSION,
                operation_id=f"comp-{in_hash}",
                status=EngineStatus.SUCCESS,
                input_hash=in_hash,
                assumptions=list(context.assumptions),
                limitations=["Screen specifications only; Kotlin/Compose emission is deferred to P4."],
            ),
        )
