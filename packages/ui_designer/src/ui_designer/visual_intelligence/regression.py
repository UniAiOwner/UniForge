"""P11.7: Viewport-Checked, Masked & Structural Visual Regression Engine."""

from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image

from ui_designer.verification.models import VisualComparisonStatus
from ui_designer.visual_intelligence.ingestion import VisualIngestionEngine
from ui_designer.visual_intelligence.models import (
    VisualComparisonReport,
    VisualComparisonRequest,
    VisualInput,
    VisualSourceKind,
)
from ui_designer.visual_intelligence.structure import VisualStructureExtractor
from ui_designer.visual_qa.comparison import VisualComparisonEngine


class VisualRegressionEngine:
    """Extends VisualComparisonEngine with viewport validation and structural/geometry drift."""

    def __init__(self) -> None:
        self._pixel_engine = VisualComparisonEngine()
        self._ingestion = VisualIngestionEngine()
        self._extractor = VisualStructureExtractor()

    def compare(self, request: VisualComparisonRequest) -> VisualComparisonReport:
        base_p = Path(request.baseline_path)
        cand_p = Path(request.candidate_path)

        if not base_p.is_file():
            return VisualComparisonReport(
                comparison_id=f"vcmp-{request.screen_id}",
                screen_id=request.screen_id,
                status=VisualComparisonStatus.BASELINE_MISSING,
                viewport_matched=False,
                pixel_diff_ratio=0.0,
                structural_region_delta=0,
                element_count_delta=0,
                geometry_drift_score=0.0,
                details=f"Baseline image missing: {base_p}",
            )
        if not cand_p.is_file():
            return VisualComparisonReport(
                comparison_id=f"vcmp-{request.screen_id}",
                screen_id=request.screen_id,
                status=VisualComparisonStatus.VISUAL_UNVERIFIED,
                viewport_matched=False,
                pixel_diff_ratio=0.0,
                structural_region_delta=0,
                element_count_delta=0,
                geometry_drift_score=0.0,
                details=f"Candidate image missing: {cand_p}",
            )

        with Image.open(base_p) as bi, Image.open(cand_p) as ci:
            b_size = bi.size
            c_size = ci.size

        viewport_matched = b_size == c_size
        if request.expected_viewport is not None:
            viewport_matched = viewport_matched and (c_size == tuple(request.expected_viewport))

        pixel_res = self._pixel_engine.compare(
            screenshot_path=cand_p,
            baseline_path=base_p,
            screenshot_id=request.screen_id,
            diff_output_path=Path(request.diff_output_path) if request.diff_output_path else None,
            warn_threshold=request.warn_threshold,
            fail_threshold=request.fail_threshold,
            ignored_regions=request.ignored_regions or None,
        )

        # Structural & geometry comparison
        base_meta, base_arr = self._ingestion.ingest(
            VisualInput(
                screen_id=request.screen_id,
                image_path=str(base_p),
                source_kind=VisualSourceKind.RENDERED_PREVIEW,
            )
        )
        cand_meta, cand_arr = self._ingestion.ingest(
            VisualInput(
                screen_id=request.screen_id,
                image_path=str(cand_p),
                source_kind=VisualSourceKind.RENDERED_PREVIEW,
            )
        )
        b_regs, b_els, _, _, _ = self._extractor.extract(
            visual_input=VisualInput(screen_id=request.screen_id, image_path=str(base_p)),
            metadata=base_meta,
            rgb_array=base_arr,
        )
        c_regs, c_els, _, _, _ = self._extractor.extract(
            visual_input=VisualInput(screen_id=request.screen_id, image_path=str(cand_p)),
            metadata=cand_meta,
            rgb_array=cand_arr,
        )

        reg_delta = len(c_regs) - len(b_regs)
        el_delta = len(c_els) - len(b_els)
        geom_drift = self._compute_geometry_drift(b_els, c_els, base_meta.width, base_meta.height)

        status = pixel_res.status
        if not viewport_matched:
            status = VisualComparisonStatus.VISUAL_FAIL

        return VisualComparisonReport(
            comparison_id=pixel_res.comparison_id,
            screen_id=request.screen_id,
            status=status,
            viewport_matched=viewport_matched,
            pixel_diff_ratio=pixel_res.diff_ratio,
            structural_region_delta=reg_delta,
            element_count_delta=el_delta,
            geometry_drift_score=geom_drift,
            baseline_sha256=hashlib.sha256(base_p.read_bytes()).hexdigest()[:16],
            candidate_sha256=hashlib.sha256(cand_p.read_bytes()).hexdigest()[:16],
            diff_image_path=pixel_res.diff_image_path,
            details=pixel_res.details,
        )

    def _compute_geometry_drift(self, base_els, cand_els, width: int, height: int) -> float:
        paired = min(len(base_els), len(cand_els))
        if paired == 0:
            return 0.0 if len(base_els) == len(cand_els) else 1.0
        total_shift = 0.0
        diag = max(1.0, (width**2 + height**2) ** 0.5)
        for b, c in zip(base_els[:paired], cand_els[:paired]):
            dx = abs(b.bounds.x1 - c.bounds.x1) + abs(b.bounds.x2 - c.bounds.x2)
            dy = abs(b.bounds.y1 - c.bounds.y1) + abs(b.bounds.y2 - c.bounds.y2)
            total_shift += ((dx + dy) / 2.0) / diag
        return round(min(1.0, total_shift / paired), 4)
