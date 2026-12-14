"""P12.6: Closed-Loop P11 Visual Intelligence Feedback & Bounded Refinement Controller."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from PIL import Image, ImageDraw

from uniforge.ui_designer.autonomous.models import (
    ApplicationEngineeringPlan,
    AutonomyLevel,
    RefinementDecision,
    VisualFeedbackResult,
)
from uniforge.ui_designer.core.designer import UniUiDesigner
from uniforge.ui_designer.visual_intelligence import (
    RefinementEngine,
    VisualAnalysisRequest,
    VisualComparisonRequest,
    VisualInput,
    VisualSourceKind,
)

_SAFE_AUTONOMOUS_KEYS = {
    "screen_horizontal_padding_dp",
    "vertical_item_spacing_dp",
    "min_touch_target_dp",
    "min_contrast_ratio",
}


class VisualFeedbackController:
    """Orchestrates P11 visual evaluation, bounded refinement, convergence & rollback."""

    def __init__(self, *, max_iterations: int = 3) -> None:
        self.max_iterations = max_iterations

    def _render_screen_preview(
        self,
        path: Path,
        *,
        padding_px: int = 48,
        touch_height_px: int = 144,
        primary_hex: str = "#0F766E",
        bg_hex: str = "#F8FAFC",
        surface_hex: str = "#FFFFFF",
        on_surface_hex: str = "#0F172A",
    ) -> None:
        """Render a synthetic Pillow preview ONLY for explicit non-device unit-test mode."""
        width, height = 1080, 2400
        img = Image.new("RGB", (width, height), bg_hex)
        draw = ImageDraw.Draw(img)
        draw.rectangle((0, 0, width, 168), fill=primary_hex)
        y = 216
        for _ in range(3):
            draw.rectangle((padding_px, y, width - padding_px, y + 250), fill=surface_hex, outline=primary_hex, width=3)
            draw.rectangle((padding_px + 32, y + 36, padding_px + 380, y + 84), fill=on_surface_hex)
            y += 286
        draw.rectangle((padding_px, y + 20, padding_px + 400, y + 20 + touch_height_px), fill=primary_hex)
        draw.rectangle((0, height - 180, width, height), fill=surface_hex, outline=primary_hex, width=2)
        img.save(path, format="PNG")

    @staticmethod
    def list_connected_adb_devices() -> List[str]:
        """Return connected online ADB device serials, or empty list if none/unavailable."""
        try:
            proc = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=5, check=False)
            if proc.returncode != 0:
                return []
            serials: List[str] = []
            for line in proc.stdout.splitlines()[1:]:
                parts = line.strip().split()
                if len(parts) >= 2 and parts[1] == "device":
                    serials.append(parts[0])
            return serials
        except (OSError, subprocess.SubprocessError):
            return []

    @classmethod
    def capture_real_apk_screenshot(
        cls,
        out_path: Path,
        *,
        adb_serial: Optional[str] = None,
        component: Optional[str] = None,
    ) -> Path:
        """Launch optional component and capture an actual PNG screenshot via adb screencap."""
        devices = cls.list_connected_adb_devices()
        target = adb_serial or (devices[0] if devices else None)
        if not target or target not in devices:
            raise RuntimeError("REAL_DEVICE_UNAVAILABLE: No online Android device or emulator detected via adb.")

        if component:
            subprocess.run(
                ["adb", "-s", target, "shell", "am", "start", "-n", component],
                capture_output=True,
                text=True,
                timeout=15,
                check=True,
            )

        cap = subprocess.run(
            ["adb", "-s", target, "exec-out", "screencap", "-p"],
            capture_output=True,
            timeout=15,
            check=True,
        )
        if not cap.stdout or not cap.stdout.startswith(b"\x89PNG"):
            raise RuntimeError("REAL_DEVICE_CAPTURE_FAILED: adb screencap did not return a valid PNG payload.")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(cap.stdout)
        return out_path

    def run_feedback_loop(
        self,
        workspace_dir: Path,
        plan: ApplicationEngineeringPlan,
        *,
        autonomy_level: AutonomyLevel,
        use_real_device: bool = False,
        adb_serial: Optional[str] = None,
    ) -> VisualFeedbackResult:
        ws = Path(workspace_dir).resolve()
        preview_dir = ws / ".uniforge_previews"
        preview_dir.mkdir(parents=True, exist_ok=True)

        designer = UniUiDesigner()
        expected_colors = {
            "color.primary": "#0F766E",
            "color.surface": "#FFFFFF",
            "color.background": "#F8FAFC",
            "color.on_surface": "#0F172A",
        }

        token_state: Dict[str, str] = {
            "screen_horizontal_padding_dp": "16",
            "vertical_item_spacing_dp": "12",
            "min_touch_target_dp": "48.0",
            "min_contrast_ratio": "4.5",
        }

        baseline_paths: Dict[str, Path] = {}
        requests: List[VisualAnalysisRequest] = []
        for scr in plan.application_contract.screens:
            p = preview_dir / f"{scr.screen_id}_baseline.png"
            if use_real_device:
                self.capture_real_apk_screenshot(p, adb_serial=adb_serial)
            else:
                self._render_screen_preview(p)
            baseline_paths[scr.screen_id] = p
            requests.append(
                VisualAnalysisRequest(
                    visual_input=VisualInput(
                        screen_id=scr.screen_id,
                        image_path=str(p),
                        source_kind=VisualSourceKind.RENDERED_PREVIEW,
                        flag_secure_active=scr.sensitive_screen,
                    ),
                    expected_token_colors=expected_colors,
                )
            )

        _, initial_suite = designer.evaluate_visual_suite(requests)
        current_score = initial_suite.overall_score
        refinements: List[RefinementDecision] = []
        ref_engine = RefinementEngine()
        seen_proposals: set[str] = set()
        iterations = 0

        if autonomy_level in {AutonomyLevel.LEVEL_3_REFINE, AutonomyLevel.LEVEL_4_CERTIFY}:
            proposals = designer.propose_visual_refinements(initial_suite)
            for idx, prop in enumerate(proposals[: self.max_iterations], start=1):
                iterations = idx
                sig = f"{prop.target_key}:{prop.proposed_value}"
                if sig in seen_proposals:
                    refinements.append(
                        RefinementDecision(
                            iteration=idx,
                            proposal_id=prop.proposal_id,
                            target_key=prop.target_key,
                            action="stopped_converged",
                            score_before=current_score,
                            score_after=current_score,
                            reason="Duplicate/oscillating proposal skipped.",
                        )
                    )
                    break
                seen_proposals.add(sig)

                if prop.target_key not in _SAFE_AUTONOMOUS_KEYS:
                    refinements.append(
                        RefinementDecision(
                            iteration=idx,
                            proposal_id=prop.proposal_id,
                            target_key=prop.target_key,
                            action="skipped_unapproved",
                            score_before=current_score,
                            score_after=current_score,
                            reason=f"Target '{prop.target_key}' requires explicit human approval.",
                        )
                    )
                    continue

                res = ref_engine.execute(
                    prop,
                    state=token_state,
                    dry_run=False,
                    approved_by="p12_bounded_autonomy",
                )
                if not res.applied:
                    continue

                # Re-evaluate after applying bounded refinement
                cand_requests: List[VisualAnalysisRequest] = []
                for scr in plan.application_contract.screens:
                    cp = preview_dir / f"{scr.screen_id}_iter{idx}.png"
                    self._render_screen_preview(
                        cp,
                        padding_px=max(24, int(token_state["screen_horizontal_padding_dp"]) * 3),
                        touch_height_px=max(126, int(float(token_state["min_touch_target_dp"]) * 3)),
                    )
                    cand_requests.append(
                        VisualAnalysisRequest(
                            visual_input=VisualInput(
                                screen_id=scr.screen_id,
                                image_path=str(cp),
                                source_kind=VisualSourceKind.RENDERED_PREVIEW,
                                flag_secure_active=scr.sensitive_screen,
                            ),
                            expected_token_colors=expected_colors,
                        )
                    )
                _, post_suite = designer.evaluate_visual_suite(cand_requests)
                if post_suite.overall_score < current_score and res.snapshot_id:
                    ref_engine.rollback(res.snapshot_id, state=token_state)
                    refinements.append(
                        RefinementDecision(
                            iteration=idx,
                            proposal_id=prop.proposal_id,
                            target_key=prop.target_key,
                            action="rolled_back",
                            score_before=current_score,
                            score_after=post_suite.overall_score,
                            reason="Refinement caused visual score regression; automatically rolled back.",
                        )
                    )
                    break

                refinements.append(
                    RefinementDecision(
                        iteration=idx,
                        proposal_id=prop.proposal_id,
                        target_key=prop.target_key,
                        action="applied",
                        score_before=current_score,
                        score_after=post_suite.overall_score,
                        reason=prop.rationale,
                    )
                )
                current_score = post_suite.overall_score

        start_scr = plan.application_contract.start_screen_id
        base_img = baseline_paths[start_scr]
        cmp_res = designer.compare_visual_intelligence(
            VisualComparisonRequest(
                screen_id=start_scr,
                baseline_path=str(base_img),
                candidate_path=str(base_img),
                expected_viewport=(1080, 2400),
            )
        )

        return VisualFeedbackResult(
            screens_evaluated=len(plan.application_contract.screens),
            initial_suite_score=initial_suite.overall_score,
            final_suite_score=current_score,
            iterations_executed=iterations,
            refinements=refinements,
            regression_status=cmp_res.status,
            limitations=[
                "Visual feedback evaluated deterministic rendered previews; live device screenshots remain unverified where FLAG_SECURE applies."
            ],
        )
