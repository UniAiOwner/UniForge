"""P12.1: Application Requirements Intelligence Engine."""

from __future__ import annotations

import hashlib
import re
from typing import List, Tuple

from ui_designer.autonomous.models import (
    ApplicationBrief,
    ApplicationRequirement,
    RequirementOrigin,
)

_PACKAGE_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")
_SHELL_INJECTION_RE = re.compile(r"[;&|`$]|\brm\s+-rf\b", re.IGNORECASE)


class RequirementsIntelligenceEngine:
    """Extracts, classifies, and validates structured requirements from an ApplicationBrief."""

    def analyze(self, brief: ApplicationBrief) -> Tuple[List[ApplicationRequirement], List[str]]:
        """Return `(requirements, validation_errors)`. Never fabricates silent critical rules."""
        errors: List[str] = []
        reqs: List[ApplicationRequirement] = []

        if not _PACKAGE_RE.match(brief.package_name):
            errors.append(f"Invalid Android package_name '{brief.package_name}'.")

        if _SHELL_INJECTION_RE.search(brief.purpose) or _SHELL_INJECTION_RE.search(brief.app_name):
            errors.append("Application brief contains disallowed shell control characters.")

        # Explicit functional purpose requirement
        reqs.append(
            ApplicationRequirement(
                req_id="REQ-FUNC-001",
                category="functional",
                title=f"Core Domain Purpose: {brief.app_name}",
                description=brief.purpose.strip(),
                origin=RequirementOrigin.EXPLICIT,
                confidence=1.0,
                acceptance_criteria=[
                    f"Application '{brief.app_name}' implements primary {brief.domain} domain workflow."
                ],
            )
        )

        # Screen requirements (from existing_contract, explicit screen_names, or safe default)
        screens = (
            [s.screen_id for s in brief.existing_contract.screens]
            if brief.existing_contract is not None
            else list(brief.screen_names)
        )
        if not screens:
            screens = ["dashboard", "items", "settings"]
            reqs.append(
                ApplicationRequirement(
                    req_id="REQ-SCR-DEFAULT",
                    category="screen",
                    title="Default starter screen topology",
                    description="No explicit screens listed; defaulted to dashboard, items, settings.",
                    origin=RequirementOrigin.DEFAULT_ASSUMPTION,
                    confidence=0.72,
                    acceptance_criteria=["At least 3 reachable screens generated with start route."],
                )
            )
        else:
            seen: set[str] = set()
            for idx, name in enumerate(screens, start=1):
                norm = re.sub(r"[^a-z0-9_]+", "_", name.strip().lower()).strip("_")
                if not norm:
                    errors.append(f"Blank or invalid screen name '{name}'.")
                    continue
                if norm in seen:
                    errors.append(f"Duplicate screen requirement '{norm}'.")
                    continue
                seen.add(norm)
                reqs.append(
                    ApplicationRequirement(
                        req_id=f"REQ-SCR-{idx:03d}",
                        category="screen",
                        title=f"Screen: {name}",
                        description=f"Multi-screen Compose UI and MVI state for '{norm}'.",
                        origin=RequirementOrigin.EXPLICIT,
                        confidence=1.0,
                        acceptance_criteria=[f"Screen '{norm}' is reachable and renders MVI states."],
                    )
                )

        # Contradiction check: navigation flows referencing unknown screens
        norm_screens = {
            re.sub(r"[^a-z0-9_]+", "_", s.strip().lower()).strip("_")
            for s in screens
            if s.strip()
        }
        for idx, flow in enumerate(brief.navigation_flows, start=1):
            if "->" not in flow:
                errors.append(f"Invalid navigation flow syntax '{flow}'; expected 'src -> dst'.")
                continue
            src, dst = (part.strip().lower().replace(" ", "_") for part in flow.split("->", 1))
            if src not in norm_screens or dst not in norm_screens:
                errors.append(f"Contradictory navigation flow '{flow}': unknown screen endpoint.")
                reqs.append(
                    ApplicationRequirement(
                        req_id=f"REQ-NAV-{idx:03d}",
                        category="navigation",
                        title=f"Conflicting navigation flow: {flow}",
                        description=f"Flow references missing endpoint(s) in '{flow}'.",
                        origin=RequirementOrigin.CONFLICTING,
                        confidence=0.0,
                        blocked_reason=f"Navigation endpoint missing for '{flow}'.",
                    )
                )
            else:
                reqs.append(
                    ApplicationRequirement(
                        req_id=f"REQ-NAV-{idx:03d}",
                        category="navigation",
                        title=f"Navigation {src} -> {dst}",
                        description=f"Directed navigation edge from '{src}' to '{dst}'.",
                        origin=RequirementOrigin.EXPLICIT,
                        confidence=1.0,
                        acceptance_criteria=[f"ScreenGraph contains reachable edge {src} -> {dst}."],
                    )
                )

        # Non-functional: offline, adaptive devices, accessibility, security
        reqs.append(
            ApplicationRequirement(
                req_id="REQ-NFR-OFFLINE",
                category="non_functional",
                title="Offline-first state resilience",
                description="Screens support Loading/Empty/Error/Offline/Content states locally.",
                origin=RequirementOrigin.EXPLICIT if brief.offline_first else RequirementOrigin.DEFAULT_ASSUMPTION,
                confidence=0.95 if brief.offline_first else 0.75,
                acceptance_criteria=["MVI state contracts include offline/empty/error handling."],
            )
        )
        reqs.append(
            ApplicationRequirement(
                req_id="REQ-DEV-ADAPTIVE",
                category="device_support",
                title="Adaptive form-factor support",
                description=f"Support device classes: {', '.join(brief.device_targets)}.",
                origin=RequirementOrigin.EXPLICIT,
                confidence=1.0,
                acceptance_criteria=["AdaptiveLayoutDecisionEngine resolves layouts for target device classes."],
            )
        )
        reqs.append(
            ApplicationRequirement(
                req_id="REQ-A11Y-WCAG",
                category="accessibility",
                title="WCAG contrast & 48dp touch targets",
                description=f"Minimum contrast {brief.accessibility_min_contrast}:1 and 48dp interactive bounds.",
                origin=RequirementOrigin.EXPLICIT,
                confidence=1.0,
                acceptance_criteria=["Static + visual accessibility checks verify contrast and 48dp bounds."],
            )
        )
        if brief.flag_secure or brief.requires_auth:
            reqs.append(
                ApplicationRequirement(
                    req_id="REQ-SEC-001",
                    category="security",
                    title="Screen security & least-privilege controls",
                    description="Enforce FLAG_SECURE on sensitive screens and explicit permission boundaries.",
                    origin=RequirementOrigin.EXPLICIT,
                    confidence=1.0,
                    acceptance_criteria=["FLAG_SECURE / permission checks verified without bypass."],
                )
            )

        return reqs, errors

    @staticmethod
    def checksum_brief(brief: ApplicationBrief) -> str:
        return hashlib.sha256(brief.model_dump_json().encode("utf-8")).hexdigest()[:16]
