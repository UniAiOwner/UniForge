"""P11.6: Architecture-Aware Controlled Design Refinement Engine."""

from __future__ import annotations

import copy
from typing import Dict, List, Optional

from ui_designer.visual_intelligence.models import (
    RefinementExecutionResult,
    RefinementProposal,
    VisualFinding,
    VisualFindingCategory,
)

_ALLOWED_TARGET_LAYERS = {"design_tokens", "screen_spec", "adaptive_layout"}
_ALLOWED_TOKEN_KEYS = {
    "min_touch_target_dp",
    "min_contrast_ratio",
    "screen_horizontal_padding_dp",
    "vertical_item_spacing_dp",
    "top_bar_container_token",
    "primary_text_color_token",
}


class RefinementEngine:
    """Converts visual findings into reversible, approval-gated architecture/token refinements."""

    def __init__(self) -> None:
        self._snapshots: Dict[str, Dict[str, str]] = {}

    def generate_proposals(self, findings: List[VisualFinding]) -> List[RefinementProposal]:
        proposals: List[RefinementProposal] = []
        for idx, finding in enumerate(findings, start=1):
            if finding.category == VisualFindingCategory.CONTRAST:
                proposals.append(
                    RefinementProposal(
                        proposal_id=f"ref-{idx:03d}-{finding.screen_id}",
                        screen_id=finding.screen_id,
                        finding_id=finding.finding_id,
                        target_layer="design_tokens",
                        target_key="min_contrast_ratio",
                        current_value=finding.measured_value or "below_threshold",
                        proposed_value="4.5",
                        rationale=finding.remediation_hint,
                        risk_level="LOW",
                    )
                )
            elif finding.category == VisualFindingCategory.TOUCH_TARGET:
                proposals.append(
                    RefinementProposal(
                        proposal_id=f"ref-{idx:03d}-{finding.screen_id}",
                        screen_id=finding.screen_id,
                        finding_id=finding.finding_id,
                        target_layer="design_tokens",
                        target_key="min_touch_target_dp",
                        current_value=finding.measured_value or "sub_48dp",
                        proposed_value="48.0",
                        rationale=finding.remediation_hint,
                        risk_level="LOW",
                    )
                )
            elif finding.category == VisualFindingCategory.CLIPPING:
                proposals.append(
                    RefinementProposal(
                        proposal_id=f"ref-{idx:03d}-{finding.screen_id}",
                        screen_id=finding.screen_id,
                        finding_id=finding.finding_id,
                        target_layer="adaptive_layout",
                        target_key="screen_horizontal_padding_dp",
                        current_value="0",
                        proposed_value="16",
                        rationale=finding.remediation_hint,
                        risk_level="LOW",
                    )
                )
            elif finding.category in {VisualFindingCategory.CROWDING, VisualFindingCategory.ALIGNMENT}:
                proposals.append(
                    RefinementProposal(
                        proposal_id=f"ref-{idx:03d}-{finding.screen_id}",
                        screen_id=finding.screen_id,
                        finding_id=finding.finding_id,
                        target_layer="adaptive_layout",
                        target_key="vertical_item_spacing_dp",
                        current_value="4",
                        proposed_value="12",
                        rationale=finding.remediation_hint,
                        risk_level="LOW",
                    )
                )
            elif finding.category in {VisualFindingCategory.TOKEN_DRIFT, VisualFindingCategory.CONSISTENCY}:
                proposals.append(
                    RefinementProposal(
                        proposal_id=f"ref-{idx:03d}-{finding.screen_id}",
                        screen_id=finding.screen_id,
                        finding_id=finding.finding_id,
                        target_layer="design_tokens",
                        target_key="top_bar_container_token",
                        current_value=finding.measured_value or "unaligned",
                        proposed_value="color.semantic.surface.primary",
                        rationale=finding.remediation_hint,
                        risk_level="MEDIUM",
                    )
                )
        return proposals

    def execute(
        self,
        proposal: RefinementProposal,
        *,
        state: Dict[str, str],
        dry_run: bool = True,
        approved_by: Optional[str] = None,
    ) -> RefinementExecutionResult:
        """Apply or preview a bounded refinement with snapshot rollback support."""
        if proposal.target_layer not in _ALLOWED_TARGET_LAYERS:
            return RefinementExecutionResult(
                proposal_id=proposal.proposal_id,
                action="rejected",
                applied=False,
                details=f"Disallowed target_layer '{proposal.target_layer}'.",
            )
        if proposal.target_key not in _ALLOWED_TOKEN_KEYS:
            return RefinementExecutionResult(
                proposal_id=proposal.proposal_id,
                action="rejected",
                applied=False,
                details=f"Target key '{proposal.target_key}' is outside bounded refinement whitelist.",
            )

        if dry_run:
            preview = copy.deepcopy(state)
            preview[proposal.target_key] = proposal.proposed_value
            return RefinementExecutionResult(
                proposal_id=proposal.proposal_id,
                action="dry_run",
                applied=False,
                details="Dry-run preview only; state was not mutated.",
                updated_values=preview,
            )

        reviewer = (approved_by or proposal.approved_by or "").strip()
        if proposal.requires_explicit_approval and not reviewer:
            return RefinementExecutionResult(
                proposal_id=proposal.proposal_id,
                action="rejected",
                applied=False,
                details="Explicit approval (approved_by) is required before mutating design state.",
            )

        snap_id = f"snap-{proposal.proposal_id}"
        self._snapshots[snap_id] = copy.deepcopy(state)
        state[proposal.target_key] = proposal.proposed_value
        return RefinementExecutionResult(
            proposal_id=proposal.proposal_id,
            action="apply",
            applied=True,
            snapshot_id=snap_id,
            details=f"Applied refinement '{proposal.target_key}={proposal.proposed_value}' approved by {reviewer}.",
            updated_values=copy.deepcopy(state),
        )

    def rollback(self, snapshot_id: str, *, state: Dict[str, str]) -> RefinementExecutionResult:
        if snapshot_id not in self._snapshots:
            return RefinementExecutionResult(
                proposal_id="unknown",
                action="rejected",
                applied=False,
                details=f"Snapshot '{snapshot_id}' not found; cannot rollback.",
            )
        prior = self._snapshots.pop(snapshot_id)
        state.clear()
        state.update(prior)
        return RefinementExecutionResult(
            proposal_id=snapshot_id.removeprefix("snap-"),
            action="rollback",
            applied=True,
            snapshot_id=snapshot_id,
            details=f"Rolled back state to snapshot '{snapshot_id}'.",
            updated_values=copy.deepcopy(state),
        )
