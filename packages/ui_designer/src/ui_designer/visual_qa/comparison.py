"""WS-06: Deterministic Pixel-Level Visual Regression Comparison Engine."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import List, Optional, Tuple

from ui_designer.verification.models import VisualComparisonResult, VisualComparisonStatus


class VisualComparisonEngine:
    """Compares runtime PNG screenshots against approved visual baselines."""

    def compare(
        self,
        *,
        screenshot_path: Path,
        baseline_path: Optional[Path],
        screenshot_id: str = "shot-local",
        diff_output_path: Optional[Path] = None,
        warn_threshold: float = 0.005,
        fail_threshold: float = 0.02,
        ignored_regions: Optional[List[Tuple[int, int, int, int]]] = None,
    ) -> VisualComparisonResult:
        if warn_threshold < 0 or fail_threshold < warn_threshold or fail_threshold > 1.0:
            raise ValueError("Invalid visual comparison thresholds; require 0 <= warn <= fail <= 1.0")

        if baseline_path is None or not Path(baseline_path).is_file():
            return VisualComparisonResult(
                comparison_id=f"cmp-{screenshot_id}",
                screenshot_id=screenshot_id,
                status=VisualComparisonStatus.BASELINE_MISSING,
                warn_threshold=warn_threshold,
                fail_threshold=fail_threshold,
                details="Approved visual baseline is missing.",
            )

        shot_p = Path(screenshot_path)
        if not shot_p.is_file():
            return VisualComparisonResult(
                comparison_id=f"cmp-{screenshot_id}",
                screenshot_id=screenshot_id,
                status=VisualComparisonStatus.VISUAL_UNVERIFIED,
                baseline_path=str(baseline_path),
                warn_threshold=warn_threshold,
                fail_threshold=fail_threshold,
                details=f"Runtime screenshot file missing: {shot_p}",
            )

        try:
            from PIL import Image, ImageChops, ImageDraw
        except ImportError:
            return VisualComparisonResult(
                comparison_id=f"cmp-{screenshot_id}",
                screenshot_id=screenshot_id,
                status=VisualComparisonStatus.VISUAL_UNVERIFIED,
                baseline_path=str(baseline_path),
                warn_threshold=warn_threshold,
                fail_threshold=fail_threshold,
                details="Pillow unavailable for image comparison.",
            )

        try:
            with Image.open(baseline_path) as b_img, Image.open(shot_p) as s_img:
                base_rgb = b_img.convert("RGB")
                shot_rgb = s_img.convert("RGB")
        except (OSError, ValueError) as exc:
            return VisualComparisonResult(
                comparison_id=f"cmp-{screenshot_id}",
                screenshot_id=screenshot_id,
                status=VisualComparisonStatus.VISUAL_FAIL,
                baseline_path=str(baseline_path),
                warn_threshold=warn_threshold,
                fail_threshold=fail_threshold,
                details=f"Corrupt or unreadable image during visual comparison: {exc}",
            )

        if base_rgb.size != shot_rgb.size:
            return VisualComparisonResult(
                comparison_id=f"cmp-{screenshot_id}",
                screenshot_id=screenshot_id,
                status=VisualComparisonStatus.VISUAL_FAIL,
                baseline_path=str(baseline_path),
                warn_threshold=warn_threshold,
                fail_threshold=fail_threshold,
                details=f"Image dimension mismatch: baseline={base_rgb.size} vs actual={shot_rgb.size}",
            )

        diff = ImageChops.difference(base_rgb, shot_rgb)
        ignored_labels: List[str] = []
        if ignored_regions:
            draw = ImageDraw.Draw(diff)
            for box in ignored_regions:
                draw.rectangle(box, fill=(0, 0, 0))
                ignored_labels.append(f"box{box}")

        raw_pixels = list(diff.get_flattened_data() if hasattr(diff, "get_flattened_data") else diff.getdata())
        total = len(raw_pixels)
        changed = sum(1 for r, g, b in raw_pixels if r > 8 or g > 8 or b > 8)
        ratio = round(changed / total, 6) if total > 0 else 0.0

        diff_out_str: Optional[str] = None
        if diff_output_path is not None:
            dp = Path(diff_output_path)
            dp.parent.mkdir(parents=True, exist_ok=True)
            diff.save(dp)
            diff_out_str = str(dp)

        if ratio > fail_threshold:
            status = VisualComparisonStatus.VISUAL_FAIL
            detail = f"Diff ratio {ratio:.6f} > fail_threshold {fail_threshold}"
        elif ratio > warn_threshold:
            status = VisualComparisonStatus.VISUAL_WARN
            detail = f"Diff ratio {ratio:.6f} > warn_threshold {warn_threshold}"
        else:
            status = VisualComparisonStatus.VISUAL_PASS
            detail = f"Diff ratio {ratio:.6f} within threshold {warn_threshold}"

        cmp_hash = hashlib.sha256(f"{screenshot_id}:{ratio}".encode("utf-8")).hexdigest()[:10]
        return VisualComparisonResult(
            comparison_id=f"cmp-{cmp_hash}",
            screenshot_id=screenshot_id,
            status=status,
            baseline_path=str(baseline_path),
            diff_image_path=diff_out_str,
            diff_ratio=ratio,
            changed_pixels=changed,
            total_pixels=total,
            warn_threshold=warn_threshold,
            fail_threshold=fail_threshold,
            ignored_regions=ignored_labels,
            details=detail,
        )
