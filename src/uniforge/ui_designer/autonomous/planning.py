"""P12.2: Application Architecture Planning & Topological Dependency DAG Engine."""

from __future__ import annotations

import hashlib
import re
from collections import deque
from typing import Dict, List

from uniforge.ui_designer.autonomous.models import (
    ApplicationBrief,
    ApplicationEngineeringPlan,
    ApplicationRequirement,
    ArchitectureDecision,
    EngineeringExecutionState,
    EngineeringWorkItem,
    RequirementTrace,
)
from uniforge.ui_designer.architecture.device_profile import classify_device_profile
from uniforge.ui_designer.architecture.layout_decision import AdaptiveLayoutDecisionEngine
from uniforge.ui_designer.architecture.screen_graph import ScreenGraphEngine
from uniforge.ui_designer.core.application_contract import (
    ApplicationContract,
    ApplicationScreenSpec,
    ComponentRefSpec,
    NavigationEdgeSpec,
)
from uniforge.ui_designer.core.models import TargetPlatform


def topological_sort_work_items(items: List[EngineeringWorkItem]) -> List[str]:
    """Validate acyclic DAG and return deterministic topological work_item_id order."""
    by_id = {w.work_item_id: w for w in items}
    indegree: Dict[str, int] = {w.work_item_id: 0 for w in items}
    adj: Dict[str, List[str]] = {w.work_item_id: [] for w in items}

    for item in items:
        for dep in item.dependencies:
            if dep not in by_id:
                raise ValueError(f"Work item '{item.work_item_id}' depends on unknown item '{dep}'.")
            adj[dep].append(item.work_item_id)
            indegree[item.work_item_id] += 1

    queue: deque[str] = deque(sorted(wid for wid, deg in indegree.items() if deg == 0))
    order: List[str] = []
    while queue:
        curr = queue.popleft()
        order.append(curr)
        for nxt in sorted(adj[curr]):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)

    if len(order) != len(items):
        raise ValueError("Dependency DAG contains a cycle.")
    return order


class ApplicationPlanningEngine:
    """Converts validated requirements + brief into an executable ApplicationEngineeringPlan."""

    def build_plan(
        self,
        brief: ApplicationBrief,
        requirements: List[ApplicationRequirement],
    ) -> ApplicationEngineeringPlan:
        contract = brief.existing_contract or self._build_contract_from_brief(brief)
        graph_res = ScreenGraphEngine().validate(contract)

        # Adaptive layout verification across requested device targets
        adaptive_engine = AdaptiveLayoutDecisionEngine()
        adaptive_profiles: List[str] = []
        width_map = {"compact": 390, "medium": 720, "expanded": 1280}
        for dev_cls in brief.device_targets:
            prof = classify_device_profile(width_dp=width_map[dev_cls], height_dp=844)
            plan = adaptive_engine.decide("dashboard", prof)
            adaptive_profiles.append(f"{dev_cls}:{plan.navigation_mode}")

        decisions = [
            ArchitectureDecision(
                decision_id="ADR-P12-ARCH-001",
                context=f"Multi-screen architecture for {brief.app_name} ({brief.domain})",
                alternatives=["Single-activity monolithic screen", "Contract-first ApplicationContract + ScreenGraph"],
                selected_option="Contract-first ApplicationContract + ScreenGraph",
                reason="Preserves P9 multi-screen navigation topology and MVI state contracts.",
                consequences="All screens remain traceable to ApplicationContract and validated before compilation.",
                related_requirements=[r.req_id for r in requirements[:3]],
                confidence=0.96,
            ),
            ArchitectureDecision(
                decision_id="ADR-P12-ADAPT-002",
                context="Device form-factor adaptation across compact/medium/expanded screens",
                alternatives=["Hardcoded phone layouts", "AdaptiveLayoutDecisionEngine + Material 3 tokens"],
                selected_option="AdaptiveLayoutDecisionEngine + Material 3 tokens",
                reason="P10 layout decision engine handles NavigationBar vs NavigationRail without duplicating screens.",
                consequences="Requires P10 adaptive parameters in compiled screens.",
                related_requirements=["REQ-DEV-ADAPTIVE"],
                confidence=0.94,
            ),
        ]

        work_items = [
            EngineeringWorkItem(
                work_item_id="WI-01-CONTRACT",
                stage=EngineeringExecutionState.CONTRACT_VALIDATION,
                title="Validate ApplicationContract and ScreenGraph",
                required_inputs=["ApplicationBrief"],
                expected_outputs=["ApplicationContract", "ScreenGraph"],
            ),
            EngineeringWorkItem(
                work_item_id="WI-02-GENERATE",
                stage=EngineeringExecutionState.GENERATION,
                title="Generate Multi-Screen Kotlin/Compose Project",
                dependencies=["WI-01-CONTRACT"],
                required_inputs=["ApplicationContract"],
                expected_outputs=["GeneratedSourceManifest"],
            ),
            EngineeringWorkItem(
                work_item_id="WI-03-COMPILE",
                stage=EngineeringExecutionState.COMPILATION,
                title="Compile Android Debug APK via Gradle",
                dependencies=["WI-02-GENERATE"],
                required_inputs=["GeneratedSourceManifest"],
                expected_outputs=["BuildExecutionResult"],
            ),
            EngineeringWorkItem(
                work_item_id="WI-04-TEST",
                stage=EngineeringExecutionState.TESTING,
                title="Run Requirement-Linked Verification Tests",
                dependencies=["WI-02-GENERATE"],
                required_inputs=["GeneratedSourceManifest"],
                expected_outputs=["TestExecutionResult"],
            ),
            EngineeringWorkItem(
                work_item_id="WI-05-VISUAL",
                stage=EngineeringExecutionState.VISUAL_ANALYSIS,
                title="Run P11 Visual Intelligence & Refinement Loop",
                dependencies=["WI-02-GENERATE"],
                required_inputs=["GeneratedSourceManifest"],
                expected_outputs=["VisualFeedbackResult"],
            ),
            EngineeringWorkItem(
                work_item_id="WI-06-CERTIFY",
                stage=EngineeringExecutionState.CERTIFICATION,
                title="Aggregate Evidence & Issue Engineering Certification",
                dependencies=["WI-03-COMPILE", "WI-04-TEST", "WI-05-VISUAL"],
                required_inputs=["BuildExecutionResult", "TestExecutionResult", "VisualFeedbackResult"],
                expected_outputs=["EngineeringCertification", "ReleaseReadinessReport"],
            ),
        ]
        topo = topological_sort_work_items(work_items)

        traces = [
            RequirementTrace(
                req_id=req.req_id,
                screen_ids=[s.screen_id for s in contract.screens],
                work_item_ids=["WI-01-CONTRACT", "WI-02-GENERATE", "WI-04-TEST", "WI-06-CERTIFY"],
            )
            for req in requirements
        ]

        plan_id = "plan-" + hashlib.sha256(f"{brief.app_name}:{brief.package_name}".encode()).hexdigest()[:10]
        blocked = list(graph_res.errors) if not graph_res.valid else []

        return ApplicationEngineeringPlan(
            plan_id=plan_id,
            app_name=brief.app_name,
            package_name=brief.package_name,
            requirements=requirements,
            traces=traces,
            decisions=decisions,
            work_items=work_items,
            topological_order=topo,
            application_contract=contract,
            screen_graph_valid=graph_res.valid,
            screen_graph_errors=graph_res.errors,
            adaptive_profiles_planned=adaptive_profiles,
            blocked_reasons=blocked,
        )

    def _build_contract_from_brief(self, brief: ApplicationBrief) -> ApplicationContract:
        raw_names = list(brief.screen_names) or ["Dashboard", "Items", "Settings"]
        screens: List[ApplicationScreenSpec] = []
        nav_edges: List[NavigationEdgeSpec] = []
        norm_ids: List[str] = []

        app_slug = re.sub(r"[^a-z0-9_]+", "_", brief.app_name.strip().lower()).strip("_") or "app"
        default_shared = [
            ComponentRefSpec(component_id="primary_button", category="input", token_refs=["color.primary"], accessibility_label="Primary Action Button"),
            ComponentRefSpec(component_id="text_input", category="input", token_refs=["color.surface"], accessibility_label="Text Input Field"),
            ComponentRefSpec(component_id="summary_card", category="data", token_refs=["color.surface", "spacing.md"], accessibility_label="Summary Card"),
            ComponentRefSpec(component_id="nav_destination_bar", category="navigation", token_refs=["color.primary"], accessibility_label="Navigation Bar"),
            ComponentRefSpec(component_id="search_field", category="input", token_refs=["color.surface"], accessibility_label="Search Field"),
            ComponentRefSpec(component_id="entity_list_item", category="data", token_refs=["color.surface", "spacing.sm"], accessibility_label="Directory List Item"),
            ComponentRefSpec(component_id="state_feedback_views", category="feedback", token_refs=["color.error", "spacing.md"], accessibility_label="State Feedback View"),
        ]
        shared_ids = [c.component_id for c in default_shared]

        for idx, raw in enumerate(raw_names):
            sid = re.sub(r"[^a-z0-9_]+", "_", raw.strip().lower()).strip("_") or f"screen_{idx + 1}"
            norm_ids.append(sid)
            stype = "dashboard" if idx == 0 else ("settings" if "setting" in sid else "list")
            screens.append(
                ApplicationScreenSpec(
                    screen_id=sid,
                    name=raw.strip().title(),
                    route=f"{app_slug}/{sid}",
                    screen_type=stype,
                    purpose=f"{raw.strip().title()} workflow for {brief.app_name}",
                    component_ids=shared_ids,
                    token_refs=["color.primary", "color.surface", "spacing.md"],
                    required_states=["loading", "content", "empty", "error", "offline"],
                    events=["Refresh", "Retry", "PrimaryAction", "MarkEmpty", "ReportError"],
                    navigation_targets=[
                        re.sub(r"[^a-z0-9_]+", "_", n.strip().lower()).strip("_")
                        for n in raw_names
                        if n.strip().lower() != raw.strip().lower()
                    ],
                    offline_enabled=brief.offline_first,
                    sensitive_screen=brief.flag_secure,
                    demo_items=[f"Demo: {raw.strip().title()} Item 1", f"Demo: {raw.strip().title()} Item 2"],
                )
            )

        if brief.navigation_flows:
            for flow in brief.navigation_flows:
                if "->" in flow:
                    src, dst = (p.strip().lower().replace(" ", "_") for p in flow.split("->", 1))
                    if src in norm_ids and dst in norm_ids:
                        nav_edges.append(
                            NavigationEdgeSpec(
                                from_screen_id=src,
                                to_screen_id=dst,
                                action_id=f"open_{dst}",
                                label=f"Open {dst.title()}",
                            )
                        )
        start_id = norm_ids[0]
        existing_pairs = {(e.from_screen_id, e.to_screen_id) for e in nav_edges}
        for target_id in norm_ids[1:]:
            if (start_id, target_id) not in existing_pairs:
                nav_edges.append(
                    NavigationEdgeSpec(
                        from_screen_id=start_id,
                        to_screen_id=target_id,
                        action_id=f"open_{target_id}",
                        label=f"Go to {target_id.title()}",
                    )
                )

        return ApplicationContract(
            application_id=brief.package_name,
            project_name=brief.app_name,
            app_name=brief.app_name,
            package_name=brief.package_name,
            target_platform=TargetPlatform.ANDROID,
            design_system_ref=f"{app_slug}_ds_v1",
            start_screen_id=start_id,
            screens=screens,
            navigation_edges=nav_edges,
            shared_components=default_shared,
            permissions=["android.permission.CAMERA"] if brief.requires_camera else [],
            flag_secure=brief.flag_secure,
        )
