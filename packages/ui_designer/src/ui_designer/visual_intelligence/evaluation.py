"""P11.4: Single-Screen & Multi-Screen Visual Quality Evaluation Engine."""

from __future__ import annotations

from typing import List, Tuple

from ui_designer.core.models import AuditSeverity
from ui_designer.visual_intelligence.models import (
    VerificationScope,
    VisualDocument,
    VisualElement,
    VisualElementRole,
    VisualFinding,
    VisualFindingCategory,
    VisualQualityReport,
)


def _boxes_overlap(a: VisualElement, b: VisualElement) -> bool:
    if a.parent_region_id == b.element_id or b.parent_region_id == a.element_id:
        return False
    ix1 = max(a.bounds.x1, b.bounds.x1)
    iy1 = max(a.bounds.y1, b.bounds.y1)
    ix2 = min(a.bounds.x2, b.bounds.x2)
    iy2 = min(a.bounds.y2, b.bounds.y2)
    if ix2 <= ix1 or iy2 <= iy1:
        return False
    inter = (ix2 - ix1) * (iy2 - iy1)
    min_area = max(1, min(a.bounds.area, b.bounds.area))
    return (inter / min_area) > 0.25


class VisualQualityEvaluator:
    """Evaluates hierarchy, alignment, clipping, crowding, and cross-screen consistency."""

    def evaluate_single(
        self,
        doc: VisualDocument,
        accessibility_findings: List[VisualFinding] | None = None,
    ) -> VisualQualityReport:
        findings: List[VisualFinding] = list(accessibility_findings or [])
        w = doc.metadata.width

        # 1. Hierarchy check
        roles = {el.role for el in doc.elements}
        hierarchy_score = 100.0
        if not doc.elements:
            hierarchy_score = 0.0 if not doc.metadata.flag_secure_active else 50.0
            findings.append(
                VisualFinding(
                    finding_id=f"vq-empty-{doc.screen_id}",
                    screen_id=doc.screen_id,
                    category=VisualFindingCategory.HIERARCHY,
                    severity=AuditSeverity.HIGH if not doc.metadata.flag_secure_active else AuditSeverity.INFO,
                    title="No structural UI elements detected",
                    description="Visual segmentation found 0 foreground UI regions/elements.",
                    verification_scope=VerificationScope.VISUAL_PIXEL_HEURISTIC,
                    confidence=0.9,
                    limitations=list(doc.limitations),
                    remediation_hint="Verify screen renders non-empty content or check FLAG_SECURE capture mode.",
                )
            )
        elif VisualElementRole.TOP_BAR not in roles:
            hierarchy_score -= 15.0
            findings.append(
                VisualFinding(
                    finding_id=f"vq-notop-{doc.screen_id}",
                    screen_id=doc.screen_id,
                    category=VisualFindingCategory.HIERARCHY,
                    severity=AuditSeverity.LOW,
                    title="Top bar visual band not prominent",
                    description="No wide top-edge header band detected; confirm screen title hierarchy.",
                    verification_scope=VerificationScope.VISUAL_PIXEL_HEURISTIC,
                    confidence=0.65,
                    remediation_hint="Ensure clear top-level header/title region for primary orientation.",
                )
            )

        # 2. Edge clipping & overlap / crowding checks
        alignment_score = 100.0
        for el in doc.elements:
            if el.bounds.x2 >= w - 1 or el.bounds.x1 <= 0:
                if el.role not in {VisualElementRole.TOP_BAR, VisualElementRole.NAVIGATION}:
                    alignment_score -= 6.0
                    findings.append(
                        VisualFinding(
                            finding_id=f"vq-clip-{doc.screen_id}-{el.element_id}",
                            screen_id=doc.screen_id,
                            category=VisualFindingCategory.CLIPPING,
                            severity=AuditSeverity.MEDIUM,
                            title="Element touches horizontal screen edge",
                            description=f"Element {el.element_id} ({el.role.value}) reaches viewport boundary without inset margin.",
                            bounds=el.bounds,
                            verification_scope=VerificationScope.VISUAL_PIXEL_HEURISTIC,
                            confidence=0.72,
                            remediation_hint="Apply horizontal screen padding (>=16dp) in layout container.",
                        )
                    )

        # Peer overlap check
        for i, el_a in enumerate(doc.elements):
            for el_b in doc.elements[i + 1 :]:
                if _boxes_overlap(el_a, el_b):
                    alignment_score -= 10.0
                    findings.append(
                        VisualFinding(
                            finding_id=f"vq-ovl-{doc.screen_id}-{el_a.element_id}-{el_b.element_id}",
                            screen_id=doc.screen_id,
                            category=VisualFindingCategory.CROWDING,
                            severity=AuditSeverity.HIGH,
                            title="Sibling UI elements overlap visually",
                            description=f"{el_a.element_id} and {el_b.element_id} overlap by >25% of smaller area.",
                            bounds=el_a.bounds,
                            verification_scope=VerificationScope.VISUAL_PIXEL_HEURISTIC,
                            confidence=0.80,
                            remediation_hint="Increase vertical/horizontal spacing or constrain flex weights.",
                        )
                    )

        # Alignment grid check on left edges
        if len(doc.elements) >= 3:
            left_edges = sorted({el.bounds.x1 for el in doc.elements if el.role != VisualElementRole.ICON})
            if len(left_edges) > max(4, len(doc.elements) // 2):
                alignment_score -= 8.0
                findings.append(
                    VisualFinding(
                        finding_id=f"vq-align-{doc.screen_id}",
                        screen_id=doc.screen_id,
                        category=VisualFindingCategory.ALIGNMENT,
                        severity=AuditSeverity.LOW,
                        title="Inconsistent left-edge alignment columns",
                        description=f"Detected {len(left_edges)} distinct left-edge x-coordinates across elements.",
                        verification_scope=VerificationScope.VISUAL_PIXEL_HEURISTIC,
                        confidence=0.68,
                        remediation_hint="Snap cards and list items to canonical 16dp/24dp column grid.",
                    )
                )

        # 3. Token alignment penalty
        consistency_score = 100.0
        if doc.token_mapping is not None and doc.token_mapping.token_alignment_score < 0.5:
            consistency_score -= 15.0
            findings.append(
                VisualFinding(
                    finding_id=f"vq-tok-{doc.screen_id}",
                    screen_id=doc.screen_id,
                    category=VisualFindingCategory.TOKEN_DRIFT,
                    severity=AuditSeverity.MEDIUM,
                    title="Visual palette diverges from expected DTCG tokens",
                    description=(
                        f"Token alignment score {doc.token_mapping.token_alignment_score:.2f} "
                        f"(unmatched: {', '.join(doc.token_mapping.unmatched_colors[:4])})."
                    ),
                    measured_value=str(doc.token_mapping.token_alignment_score),
                    expected_value=">= 0.50",
                    verification_scope=VerificationScope.VISUAL_PIXEL_HEURISTIC,
                    confidence=0.75,
                    remediation_hint="Bind screen surface/accent colors to TokenEngine semantic roles.",
                )
            )

        a11y_penalty = sum(
            18.0 if f.severity == AuditSeverity.CRITICAL else 12.0 if f.severity == AuditSeverity.HIGH else 5.0
            for f in (accessibility_findings or [])
        )
        accessibility_score = max(0.0, 100.0 - a11y_penalty)
        hierarchy_score = max(0.0, min(100.0, hierarchy_score))
        alignment_score = max(0.0, min(100.0, alignment_score))
        consistency_score = max(0.0, min(100.0, consistency_score))

        overall = round(
            0.25 * hierarchy_score
            + 0.25 * alignment_score
            + 0.25 * accessibility_score
            + 0.25 * consistency_score,
            2,
        )
        return VisualQualityReport(
            report_id=f"vqr-{doc.screen_id}",
            screen_ids=[doc.screen_id],
            overall_score=overall,
            hierarchy_score=round(hierarchy_score, 2),
            alignment_score=round(alignment_score, 2),
            accessibility_score=round(accessibility_score, 2),
            consistency_score=round(consistency_score, 2),
            findings=findings,
            verification_scopes=[VerificationScope.VISUAL_PIXEL_HEURISTIC]
            + ([VerificationScope.UI_HIERARCHY_XML] if doc.xml_node_count > 0 else []),
            limitations=list(doc.limitations),
        )

    def evaluate_suite(
        self,
        docs_and_reports: List[Tuple[VisualDocument, VisualQualityReport]],
    ) -> VisualQualityReport:
        """Aggregate single-screen reports and detect cross-screen design drift."""
        if not docs_and_reports:
            return VisualQualityReport(
                report_id="vqr-suite-empty",
                overall_score=0.0,
                hierarchy_score=0.0,
                alignment_score=0.0,
                accessibility_score=0.0,
                consistency_score=0.0,
                verification_scopes=[VerificationScope.UNVERIFIED],
                limitations=["No screens provided for suite evaluation."],
            )

        findings: List[VisualFinding] = []
        for _, rep in docs_and_reports:
            findings.extend(rep.findings)

        # Cross-screen primary palette & top-bar height consistency
        top_bar_heights: List[int] = []
        primary_bgs: List[str] = []
        for doc, _ in docs_and_reports:
            for el in doc.elements:
                if el.role == VisualElementRole.TOP_BAR:
                    top_bar_heights.append(el.bounds.height)
                    primary_bgs.append(el.dominant_bg_hex)
                    break

        consistency_penalty = 0.0
        if len(set(primary_bgs)) > 2:
            consistency_penalty += 15.0
            findings.append(
                VisualFinding(
                    finding_id="vq-suite-topbar-color",
                    screen_id="suite",
                    category=VisualFindingCategory.CONSISTENCY,
                    severity=AuditSeverity.MEDIUM,
                    title="Cross-screen header color inconsistency",
                    description=f"Detected {len(set(primary_bgs))} distinct header background hues across suite.",
                    verification_scope=VerificationScope.VISUAL_PIXEL_HEURISTIC,
                    confidence=0.74,
                    remediation_hint="Standardize TopAppBar containerColor to semantic surface/primary token.",
                )
            )
        if top_bar_heights and (max(top_bar_heights) - min(top_bar_heights)) > 24:
            consistency_penalty += 10.0
            findings.append(
                VisualFinding(
                    finding_id="vq-suite-topbar-height",
                    screen_id="suite",
                    category=VisualFindingCategory.CONSISTENCY,
                    severity=AuditSeverity.LOW,
                    title="Cross-screen top bar height variance",
                    description=f"Top bar heights vary from {min(top_bar_heights)}px to {max(top_bar_heights)}px.",
                    verification_scope=VerificationScope.VISUAL_PIXEL_HEURISTIC,
                    confidence=0.70,
                    remediation_hint="Use uniform TopAppBar height across peer screens.",
                )
            )

        n = len(docs_and_reports)
        h_avg = round(sum(r.hierarchy_score for _, r in docs_and_reports) / n, 2)
        a_avg = round(sum(r.alignment_score for _, r in docs_and_reports) / n, 2)
        acc_avg = round(sum(r.accessibility_score for _, r in docs_and_reports) / n, 2)
        c_avg = round(max(0.0, (sum(r.consistency_score for _, r in docs_and_reports) / n) - consistency_penalty), 2)
        overall = round(0.25 * (h_avg + a_avg + acc_avg + c_avg), 2)

        return VisualQualityReport(
            report_id="vqr-suite",
            screen_ids=[d.screen_id for d, _ in docs_and_reports],
            overall_score=overall,
            hierarchy_score=h_avg,
            alignment_score=a_avg,
            accessibility_score=acc_avg,
            consistency_score=c_avg,
            findings=findings,
            verification_scopes=[VerificationScope.VISUAL_PIXEL_HEURISTIC],
            limitations=[
                "Visual suite evaluation cannot verify spoken TalkBack traversal, dynamic animation jank, or live IME behavior."
            ],
        )
