"""P11.5: Visual Accessibility Intelligence (honest, non-substitutive)."""

from __future__ import annotations

from typing import List

from ui_designer.core.models import AuditSeverity
from ui_designer.visual_intelligence.models import (
    VerificationScope,
    VisualDocument,
    VisualElementRole,
    VisualFinding,
    VisualFindingCategory,
)

_INTERACTIVE_ROLES = {
    VisualElementRole.BUTTON,
    VisualElementRole.INPUT,
    VisualElementRole.ICON,
    VisualElementRole.NAVIGATION,
}


class VisualAccessibilityAnalyzer:
    """Evaluates contrast and touch-target geometry from visual captures."""

    def analyze(
        self,
        doc: VisualDocument,
        *,
        min_contrast_ratio: float = 4.5,
        min_touch_dp: float = 48.0,
    ) -> List[VisualFinding]:
        findings: List[VisualFinding] = []
        dp_scale = doc.metadata.density_dpi / 160.0
        min_touch_px = min_touch_dp * dp_scale

        for el in doc.elements:
            if el.contrast_ratio < min_contrast_ratio:
                sev = AuditSeverity.HIGH if el.contrast_ratio < 3.0 else AuditSeverity.MEDIUM
                findings.append(
                    VisualFinding(
                        finding_id=f"va-contrast-{doc.screen_id}-{el.element_id}",
                        screen_id=doc.screen_id,
                        category=VisualFindingCategory.CONTRAST,
                        severity=sev,
                        title="Low visual foreground/background contrast",
                        description=(
                            f"{el.role.value} {el.element_id} measured contrast {el.contrast_ratio:.2f}:1 "
                            f"({el.dominant_fg_hex} on {el.dominant_bg_hex}) below {min_contrast_ratio:.1f}:1."
                        ),
                        bounds=el.bounds,
                        measured_value=f"{el.contrast_ratio:.2f}",
                        expected_value=f">= {min_contrast_ratio:.1f}",
                        verification_scope=VerificationScope.VISUAL_PIXEL_HEURISTIC,
                        confidence=0.80,
                        limitations=[
                            "Pixel-sampled contrast is an estimate; verify semantic token pair and text anti-aliasing."
                        ],
                        remediation_hint="Increase foreground/background luminance separation using WCAG-validated tokens.",
                    )
                )

            if el.role in _INTERACTIVE_ROLES:
                if el.bounds.width < min_touch_px or el.bounds.height < min_touch_px:
                    findings.append(
                        VisualFinding(
                            finding_id=f"va-touch-{doc.screen_id}-{el.element_id}",
                            screen_id=doc.screen_id,
                            category=VisualFindingCategory.TOUCH_TARGET,
                            severity=AuditSeverity.HIGH,
                            title="Interactive control below 48dp touch-target minimum",
                            description=(
                                f"{el.role.value} {el.element_id} visual box is {el.bounds.width}x{el.bounds.height}px "
                                f"(requires >= {int(round(min_touch_px))}x{int(round(min_touch_px))}px at {doc.metadata.density_dpi}dpi)."
                            ),
                            bounds=el.bounds,
                            measured_value=f"{el.bounds.width}x{el.bounds.height}px",
                            expected_value=f">= {int(round(min_touch_px))}x{int(round(min_touch_px))}px",
                            verification_scope=(
                                VerificationScope.UI_HIERARCHY_XML
                                if el.xml_class_name
                                else VerificationScope.VISUAL_PIXEL_HEURISTIC
                            ),
                            confidence=0.82 if el.xml_class_name else 0.70,
                            limitations=[
                                "Screenshot bounds do not capture invisible Compose Modifier.minimumInteractiveComponentSize padding.",
                                "TalkBack focus order and spoken announcements remain UNVERIFIED.",
                            ],
                            remediation_hint="Enforce Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp).",
                        )
                    )

        return findings
