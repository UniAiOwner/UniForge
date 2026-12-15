"""Shared test fixtures for UniUiDesigner P9-P12 test suites."""

from __future__ import annotations

from typing import List, Tuple

from uniforge.ui_designer.core.application_contract import (
    ApplicationContract,
    ApplicationScreenSpec,
    ComponentRefSpec,
    NavigationEdgeSpec,
)
from uniforge.ui_designer.core.models import TargetPlatform


def build_unimed_application_contract() -> ApplicationContract:
    """Construct the canonical 9-screen UniMed Pharmacy Reference ApplicationContract."""
    shared_components = [
        ComponentRefSpec(component_id="primary_button", category="input", token_refs=["color.primary"], accessibility_label="Primary Action Button"),
        ComponentRefSpec(component_id="text_input", category="input", token_refs=["color.surface"], accessibility_label="Text Input Field"),
        ComponentRefSpec(component_id="summary_card", category="data", token_refs=["color.surface", "spacing.md"], accessibility_label="Summary Card"),
        ComponentRefSpec(component_id="nav_destination_bar", category="navigation", token_refs=["color.primary"], accessibility_label="Navigation Bar"),
        ComponentRefSpec(component_id="search_field", category="input", token_refs=["color.surface"], accessibility_label="Search Field"),
        ComponentRefSpec(component_id="entity_list_item", category="data", token_refs=["color.surface", "spacing.sm"], accessibility_label="Directory List Item"),
        ComponentRefSpec(component_id="state_feedback_views", category="feedback", token_refs=["color.error", "spacing.md"], accessibility_label="State Feedback View"),
    ]
    all_cids = [c.component_id for c in shared_components]

    screen_defs: Tuple[Tuple[str, str, str, str, str, bool, List[str], List[str]], ...] = (
        ("dashboard", "Dashboard", "unimed/dashboard", "dashboard", "Overview, KPIs and quick pharmacy navigation", False,
         ["medicine_search", "inventory", "purchase", "sales", "customers", "suppliers", "reports", "settings"],
         ["Demo: Today Dispensed — 42 bills", "Demo: Expiring <=30d — 6 batches", "Demo: Low Stock — 4 items"]),
        ("medicine_search", "Medicine Search", "unimed/medicines", "search", "Search medicines, salt composition and batch availability", False,
         ["dashboard", "inventory", "sales"],
         ["Demo: Paracetamol 650mg (Tab) — In Stock", "Demo: Amoxicillin 500mg (Cap) — Batch B204", "Demo: Azithromycin 500mg — 18 strips"]),
        ("inventory", "Inventory", "unimed/inventory", "list", "Batch-wise stock overview, FEFO status and expiry alerts", False,
         ["dashboard", "medicine_search", "purchase"],
         ["Demo: Batch #B204 | Exp: 2027-08 | Qty: 120", "Demo: Batch #B118 | Exp: 2026-11 | Low Stock", "Demo: Batch #C092 | Exp: 2028-02 | Ok"]),
        ("purchase", "Purchase", "unimed/purchase", "form", "Supplier purchase entry and inward bill preview", True,
         ["dashboard", "suppliers", "inventory"],
         ["Demo: Supplier: MedLine Distributors", "Demo: Draft Invoice #PUR-104 (preview only)"]),
        ("sales", "Sales", "unimed/sales", "form", "Medicine selection, cart summary and dispense confirmation", True,
         ["dashboard", "medicine_search", "customers"],
         ["Demo: Cart Item — Paracetamol 650mg x2", "Demo: Cart Preview — Confirm Action gated"]),
        ("customers", "Customers", "unimed/customers", "list", "Customer directory, search and prescription history preview", False,
         ["dashboard", "sales"],
         ["Demo: Aarav Sharma — Regular", "Demo: Meera Patel — Chronic Care"]),
        ("suppliers", "Suppliers", "unimed/suppliers", "list", "Distributor directory, GSTIN info and lead-time preview", False,
         ["dashboard", "purchase"],
         ["Demo: MedLine Pharma Distributors", "Demo: Apollo Wholesale Depot"]),
        ("reports", "Reports", "unimed/reports", "list", "Operational report categories and summary metrics preview", False,
         ["dashboard", "inventory", "sales"],
         ["Demo: FEFO Expiry Risk Summary", "Demo: Daily Sales & Purchase Overview"]),
        ("settings", "Settings", "unimed/settings", "settings", "Application preferences, scanner privacy and system info", False,
         ["dashboard"],
         ["Demo: Local-Only CameraX GS1 Processing", "Demo: Offline Queue Mode: Enabled"]),
    )

    screens = [
        ApplicationScreenSpec(
            screen_id=sid,
            name=name,
            route=route,
            screen_type=stype,
            purpose=purpose,
            component_ids=all_cids,
            navigation_targets=targets,
            permissions=["android.permission.CAMERA"] if sid in {"dashboard", "medicine_search", "sales"} else [],
            requires_confirm_dialog=confirm,
            demo_items=demo,
        )
        for sid, name, route, stype, purpose, confirm, targets, demo in screen_defs
    ]

    edges: List[NavigationEdgeSpec] = []
    for s in screens:
        for tgt in s.navigation_targets:
            edges.append(
                NavigationEdgeSpec(
                    from_screen_id=s.screen_id,
                    to_screen_id=tgt,
                    action_id=f"open_{tgt}",
                    label=f"Open {tgt.replace('_', ' ').title()}",
                )
            )

    return ApplicationContract(
        application_id="com.uniforge.unimed",
        package_name="com.uniforge.unimed",
        project_name="UniMed",
        app_name="UniMed Pharmacy",
        target_platform=TargetPlatform.ANDROID,
        design_system_ref="PHARMACY_PRECISION",
        start_screen_id="dashboard",
        screens=screens,
        navigation_edges=edges,
        shared_components=shared_components,
        permissions=["android.permission.CAMERA"],
        flag_secure=True,
    )
