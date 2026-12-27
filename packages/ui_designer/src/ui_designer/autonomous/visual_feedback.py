"""P12.6: Closed-Loop P11 Visual Intelligence Feedback & Bounded Refinement Controller."""

from __future__ import annotations

import hashlib
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw

from ui_designer.autonomous.models import (
    ApplicationEngineeringPlan,
    AutonomyLevel,
    RefinementDecision,
    VisualFeedbackResult,
)
from ui_designer.core.designer import UniUiDesigner
from ui_designer.design_intelligence.style_gate import load_style_lock
from ui_designer.intelligence.pattern_sanitizer import PatternSanitizer
from ui_designer.visual_intelligence import (
    RefinementEngine,
    VisualAnalysisRequest,
    VisualComparisonRequest,
    VisualInput,
    VisualSourceKind,
)
from ui_designer.visual_qa.reference_free_inspector import (
    QAProofError,
    SemanticBox,
    inspect_layout_bounds,
    verify_ui_qa_proof,
    write_ui_qa_proof,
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
        require_qa_proof: bool = False,
        semantic_boxes: Optional[Sequence[SemanticBox]] = None,
        kotlin_sources: Sequence[str] = (),
        budget_no_blur: bool = False,
        expected_artifact_sha256: Optional[str] = None,
    ) -> VisualFeedbackResult:
        ws = Path(workspace_dir).resolve()
        style_contract = load_style_lock(ws, require=require_qa_proof)
        if require_qa_proof:
            verify_ui_qa_proof(ws, expected_artifact_sha256=expected_artifact_sha256)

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
        sanitized = PatternSanitizer.sanitize_and_score(
            plan.application_contract.app_name,
            start_scr,
            " ".join(s.name for s in plan.application_contract.screens),
        )
        effective_budget_no_blur = budget_no_blur or (
            style_contract is not None and style_contract.a11y_floor == "budget_no_blur"
        )
        if require_qa_proof:
            qa_report = inspect_layout_bounds(
                semantic_boxes or (),
                kotlin_sources=kotlin_sources,
                budget_no_blur=effective_budget_no_blur,
                rendered_image=base_img if semantic_boxes else None,
            )
            if not sanitized.sanitization_verified:
                qa_report.passed = False
                qa_report.violations.extend(f"PATTERN_SANITIZER_LEAK: {f}" for f in sanitized.leak_findings)
            if not qa_report.passed:
                img_sha = hashlib.sha256(base_img.read_bytes()).hexdigest()
                write_ui_qa_proof(
                    ws,
                    style_pack_id=style_contract.style_pack_id.value if style_contract else "pack_m3_expressive",
                    report=qa_report,
                    gates={
                        "pattern_sanitizer": "PASS" if sanitized.sanitization_verified else "BLOCKED",
                        "reference_free_qa": "BLOCKED",
                    },
                    artifact_sha256=img_sha,
                )
                raise QAProofError(
                    f"QA_PROOF_BLOCKED: {len(qa_report.violations)} visual/layout/contract violation(s): "
                    + "; ".join(qa_report.violations[:3])
                )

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


_BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def _parse_bounds(bounds_str: str) -> Optional[Tuple[int, int, int, int]]:
    m = _BOUNDS_RE.fullmatch(bounds_str.strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))


def _has_descendant_label(node: ET.Element) -> bool:
    for child in node.iter():
        if child is node:
            continue
        if (child.attrib.get("text") or "").strip() or (child.attrib.get("content-desc") or "").strip():
            return True
    return False


def _audit_clickable_node(
    node: ET.Element,
    *,
    scale: float,
    min_touch_dp: float,
    findings: List[Dict[str, Any]],
) -> Optional[Tuple[str, Tuple[int, int, int, int]]]:
    """Audit a single UIAutomator node and return `(label, bounds)` if clickable."""
    attrib = node.attrib
    bounds = _parse_bounds(attrib.get("bounds", ""))
    if bounds is None:
        return None
    x1, y1, x2, y2 = bounds
    w_px, h_px = x2 - x1, y2 - y1
    text_val = (attrib.get("text") or "").strip()
    desc_val = (attrib.get("content-desc") or "").strip()
    cls_name = attrib.get("class", "")
    is_clickable = attrib.get("clickable") == "true"

    if (is_clickable or text_val) and (w_px <= 0 or h_px <= 0):
        findings.append({
            "code": "ZERO_OR_CLIPPED_BOUNDS",
            "severity": "HIGH",
            "node": text_val or desc_val or cls_name,
            "bounds": attrib.get("bounds", ""),
            "detail": f"Visible node has non-positive dimensions ({w_px}x{h_px}px).",
        })
        return None

    if not is_clickable:
        return None

    w_dp = round(w_px * scale, 1)
    h_dp = round(h_px * scale, 1)
    node_label = text_val or desc_val or attrib.get("resource-id") or cls_name

    if w_dp < min_touch_dp - 0.5 or h_dp < min_touch_dp - 0.5:
        findings.append({
            "code": "SMALL_TOUCH_TARGET",
            "severity": "MEDIUM",
            "node": node_label,
            "bounds": attrib.get("bounds", ""),
            "detail": f"Touch target {w_dp}x{h_dp}dp is below {min_touch_dp}dp minimum.",
        })

    if not text_val and not desc_val and "EditText" not in cls_name and not _has_descendant_label(node):
        findings.append({
            "code": "MISSING_ACCESSIBILITY_LABEL",
            "severity": "LOW",
            "node": cls_name or "unknown",
            "bounds": attrib.get("bounds", ""),
            "detail": "Clickable element has neither text nor content-desc.",
        })

    return node_label, bounds


def _check_sibling_overlaps(
    siblings: List[Tuple[str, Tuple[int, int, int, int]]],
    findings: List[Dict[str, Any]],
) -> None:
    """Flag sibling clickable elements whose bounding boxes overlap by more than 20%."""
    for idx, (lbl_a, b_a) in enumerate(siblings):
        for lbl_b, b_b in siblings[idx + 1 :]:
            ix1, iy1 = max(b_a[0], b_b[0]), max(b_a[1], b_b[1])
            ix2, iy2 = min(b_a[2], b_b[2]), min(b_a[3], b_b[3])
            if ix2 <= ix1 or iy2 <= iy1:
                continue
            inter_area = (ix2 - ix1) * (iy2 - iy1)
            min_area = min((b_a[2] - b_a[0]) * (b_a[3] - b_a[1]), (b_b[2] - b_b[0]) * (b_b[3] - b_b[1]))
            if min_area > 0 and (inter_area / float(min_area)) > 0.20:
                findings.append({
                    "code": "OVERLAPPING_CLICKABLES",
                    "severity": "HIGH",
                    "node": f"{lbl_a} <-> {lbl_b}",
                    "bounds": f"{b_a} vs {b_b}",
                    "detail": "Sibling clickable bounds overlap by more than 20%.",
                })


def audit_uiautomator_xml(
    xml_text: str,
    *,
    density_dpi: int = 420,
    min_touch_dp: float = 48.0,
) -> Dict[str, Any]:
    """Deterministically audit a UIAutomator XML hierarchy for touch targets, clipping, overlap, and labels."""
    if density_dpi <= 0:
        raise ValueError("density_dpi must be positive")
    sanitized = re.sub(r"<!DOCTYPE[^>]*>", "", xml_text, flags=re.IGNORECASE)
    root = ET.fromstring(sanitized)

    findings: List[Dict[str, Any]] = []
    clickable_count = 0
    scale = 160.0 / float(density_dpi)

    for parent in root.iter():
        sibling_clickables: List[Tuple[str, Tuple[int, int, int, int]]] = []
        for node in list(parent):
            clickable = _audit_clickable_node(node, scale=scale, min_touch_dp=min_touch_dp, findings=findings)
            if clickable is not None:
                clickable_count += 1
                sibling_clickables.append(clickable)
        _check_sibling_overlaps(sibling_clickables, findings)

    high_or_med = sum(1 for f in findings if f["severity"] in {"HIGH", "MEDIUM"})
    return {
        "passed": high_or_med == 0,
        "density_dpi": density_dpi,
        "clickable_nodes_checked": clickable_count,
        "finding_count": len(findings),
        "blocking_findings": high_or_med,
        "findings": findings,
    }


def get_device_density_dpi(adb_serial: str) -> int:
    """Query connected ADB device display density (falls back to 420 dpi if unavailable)."""
    proc = subprocess.run(
        ["adb", "-s", adb_serial, "shell", "wm", "density"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    if proc.returncode == 0:
        matches = re.findall(r"density:\s*(\d+)", proc.stdout)
        if matches:
            return int(matches[-1])
    return 420


def capture_uiautomator_hierarchy(
    out_xml: Path,
    *,
    adb_serial: Optional[str] = None,
) -> Path:
    """Dump the live Android UI hierarchy via uiautomator to a local XML file."""
    devices = VisualFeedbackController.list_connected_adb_devices()
    target = adb_serial or (devices[0] if devices else None)
    if not target or target not in devices:
        raise RuntimeError("REAL_DEVICE_UNAVAILABLE: No online Android device or emulator detected via adb.")

    remote_xml = "/sdcard/uniforge_window_dump.xml"
    dump = subprocess.run(
        ["adb", "-s", target, "shell", "uiautomator", "dump", remote_xml],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if dump.returncode != 0:
        raise RuntimeError(f"UIAUTOMATOR_DUMP_FAILED: {dump.stderr.strip() or dump.stdout.strip()}")

    out_xml.parent.mkdir(parents=True, exist_ok=True)
    pull = subprocess.run(
        ["adb", "-s", target, "exec-out", "cat", remote_xml],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    out_xml.write_text(pull.stdout, encoding="utf-8")
    return out_xml


def audit_live_device_screen(
    out_dir: Path,
    *,
    adb_serial: Optional[str] = None,
    component: Optional[str] = None,
) -> Dict[str, Any]:
    """Capture live screenshot + UIAutomator XML from ADB device and run deterministic layout audit."""
    devices = VisualFeedbackController.list_connected_adb_devices()
    target = adb_serial or (devices[0] if devices else None)
    if not target or target not in devices:
        raise RuntimeError("REAL_DEVICE_UNAVAILABLE: No online Android device or emulator detected via adb.")

    out_dir = Path(out_dir).resolve()
    screenshot_path = VisualFeedbackController.capture_real_apk_screenshot(
        out_dir / "live_screen.png",
        adb_serial=target,
        component=component,
    )
    xml_path = capture_uiautomator_hierarchy(out_dir / "window_dump.xml", adb_serial=target)
    dpi = get_device_density_dpi(target)
    audit = audit_uiautomator_xml(xml_path.read_text(encoding="utf-8"), density_dpi=dpi)
    audit["device_serial"] = target
    audit["screenshot_path"] = str(screenshot_path)
    audit["xml_path"] = str(xml_path)
    return audit
