"""P11.2: Deterministic UI Structural Extraction & Component Recognition."""

from __future__ import annotations

import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from ui_designer.core.intelligence_models import MeasurementMethod
from ui_designer.design_system.color_engine import contrast_ratio
from ui_designer.visual_intelligence.models import (
    BoundingBox,
    RecognitionEvidence,
    VisualAssetMetadata,
    VisualElement,
    VisualElementRole,
    VisualInput,
    VisualRegion,
)

_BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    r, g, b = (max(0, min(255, int(c))) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def _dominant_bg_rgb(arr: np.ndarray) -> Tuple[int, int, int]:
    """Estimate dominant canvas background color using border/coarse histogram."""
    h, w, _ = arr.shape
    step_y = max(1, h // 40)
    step_x = max(1, w // 40)
    sampled = arr[::step_y, ::step_x].reshape(-1, 3)
    quantized = (sampled // 16) * 16 + 8
    vals, counts = np.unique(quantized, axis=0, return_counts=True)
    best = vals[int(np.argmax(counts))]
    return int(best[0]), int(best[1]), int(best[2])


def _extract_foreground_boxes(
    arr: np.ndarray,
    bg_rgb: Tuple[int, int, int],
    *,
    min_box_w: int = 16,
    min_box_h: int = 12,
    max_boxes: int = 64,
) -> List[BoundingBox]:
    """Connected-component bounding box segmentation on downsampled delta mask."""
    h, w, _ = arr.shape
    scale = max(1, max(w, h) // 240)
    small = arr[::scale, ::scale].astype(np.int16)
    bg_vec = np.array(bg_rgb, dtype=np.int16)
    diff = np.abs(small - bg_vec).sum(axis=2)
    mask = diff > 36

    sh, sw = mask.shape
    visited = np.zeros((sh, sw), dtype=bool)
    boxes: List[BoundingBox] = []

    for sy in range(sh):
        for sx in range(sw):
            if not mask[sy, sx] or visited[sy, sx]:
                continue
            q: deque[Tuple[int, int]] = deque([(sy, sx)])
            visited[sy, sx] = True
            min_x, max_x = sx, sx
            min_y, max_y = sy, sy
            while q:
                cy, cx = q.popleft()
                if cx < min_x:
                    min_x = cx
                if cx > max_x:
                    max_x = cx
                if cy < min_y:
                    min_y = cy
                if cy > max_y:
                    max_y = cy
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < sh and 0 <= nx < sw and mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))

            x1 = min_x * scale
            y1 = min_y * scale
            x2 = min(w, (max_x + 1) * scale)
            y2 = min(h, (max_y + 1) * scale)
            if (x2 - x1) >= min_box_w and (y2 - y1) >= min_box_h:
                boxes.append(BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2))

    boxes.sort(key=lambda b: (b.y1, b.x1))
    return boxes[:max_boxes]


def _classify_box(box: BoundingBox, canvas_w: int, canvas_h: int) -> Tuple[VisualElementRole, float, str]:
    """Classify UI element/region role from normalized geometry & aspect ratio."""
    w_ratio = box.width / max(1, canvas_w)
    h_ratio = box.height / max(1, canvas_h)
    y_center = (box.y1 + box.y2) / (2.0 * max(1, canvas_h))
    aspect = box.width / max(1, box.height)

    if box.y1 <= int(canvas_h * 0.08) and w_ratio >= 0.70 and h_ratio <= 0.14:
        return VisualElementRole.TOP_BAR, 0.88, "Top-edge wide header band"
    if y_center >= 0.86 and w_ratio >= 0.65 and h_ratio <= 0.15:
        return VisualElementRole.NAVIGATION, 0.86, "Bottom-edge wide navigation bar"
    if w_ratio >= 0.55 and h_ratio >= 0.14:
        return VisualElementRole.CARD, 0.78, "Large multi-content container card"
    if w_ratio >= 0.55 and 0.05 <= h_ratio < 0.14:
        return VisualElementRole.LIST_ITEM, 0.72, "Full-width row/input band"
    if 0.14 <= w_ratio <= 0.55 and 0.03 <= h_ratio <= 0.11 and aspect >= 1.5:
        return VisualElementRole.BUTTON, 0.76, "Compact action-sized rectangular control"
    if 0.6 <= aspect <= 1.5 and w_ratio <= 0.14 and h_ratio <= 0.10:
        return VisualElementRole.ICON, 0.70, "Small square icon/avatar bounds"
    return VisualElementRole.TEXT_BLOCK, 0.60, "Generic foreground visual block"


def _sample_region_colors(
    arr: np.ndarray,
    box: BoundingBox,
    canvas_bg: Tuple[int, int, int],
) -> Tuple[str, str]:
    patch = arr[box.y1 : box.y2, box.x1 : box.x2]
    if patch.size == 0:
        hx = rgb_to_hex(canvas_bg)
        return hx, hx
    flat = patch.reshape(-1, 3)
    step = max(1, len(flat) // 400)
    sample = flat[::step]
    bg_vec = np.array(canvas_bg, dtype=np.int16)
    dists = np.abs(sample.astype(np.int16) - bg_vec).sum(axis=1)
    fg_pixels = sample[dists > 32]
    bg_pixels = sample[dists <= 32]
    fg_rgb = tuple(int(v) for v in np.median(fg_pixels, axis=0)) if len(fg_pixels) > 0 else tuple(int(v) for v in np.median(sample, axis=0))
    bg_rgb = tuple(int(v) for v in np.median(bg_pixels, axis=0)) if len(bg_pixels) > 0 else canvas_bg
    return rgb_to_hex(fg_rgb), rgb_to_hex(bg_rgb)


def _parse_uiautomator_xml(xml_path: str) -> List[Dict[str, object]]:
    """Safely parse Android UIAutomator hierarchy XML (no DOCTYPE/entity expansion)."""
    p = Path(xml_path).resolve(strict=True)
    raw = p.read_text(encoding="utf-8")
    upper = raw.upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        raise ValueError("UI hierarchy XML contains disallowed DOCTYPE/ENTITY")
    root = ET.fromstring(raw)
    nodes: List[Dict[str, object]] = []
    for node in root.iter("node"):
        bounds_str = node.attrib.get("bounds", "")
        match = _BOUNDS_RE.match(bounds_str)
        if not match:
            continue
        x1, y1, x2, y2 = (int(g) for g in match.groups())
        if x2 <= x1 or y2 <= y1:
            continue
        nodes.append(
            {
                "bounds": BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2),
                "text": node.attrib.get("text", "").strip(),
                "content_desc": node.attrib.get("content-desc", "").strip(),
                "resource_id": node.attrib.get("resource-id", "").strip(),
                "class_name": node.attrib.get("class", "").strip(),
                "clickable": node.attrib.get("clickable", "false") == "true",
            }
        )
    return nodes


def _try_ocr_on_crop(arr: np.ndarray, box: BoundingBox) -> Optional[str]:
    """Optional local tesseract OCR adapter; returns None cleanly if unavailable."""
    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        return None
    crop = arr[box.y1 : box.y2, box.x1 : box.x2]
    if crop.size == 0 or box.width < 20 or box.height < 12:
        return None
    img = Image.fromarray(crop)
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".png", delete=True) as tmp:
        img.save(tmp.name, format="PNG")
        try:
            proc = subprocess.run(
                [tesseract_bin, tmp.name, "stdout", "--psm", "6"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0:
                cleaned = " ".join(proc.stdout.split())
                return cleaned[:160] if cleaned else None
        except (OSError, subprocess.TimeoutExpired):
            return None
    return None


class VisualStructureExtractor:
    """Extracts hierarchical UI regions and classified elements deterministically."""

    def extract(
        self,
        *,
        visual_input: VisualInput,
        metadata: VisualAssetMetadata,
        rgb_array: np.ndarray,
        enable_ocr: bool = False,
    ) -> Tuple[List[VisualRegion], List[VisualElement], int, bool, List[str]]:
        bg_rgb = _dominant_bg_rgb(rgb_array)
        canvas_bg_hex = rgb_to_hex(bg_rgb)
        boxes = _extract_foreground_boxes(rgb_array, bg_rgb)

        xml_nodes: List[Dict[str, object]] = []
        limitations: List[str] = []
        if visual_input.ui_hierarchy_xml_path:
            xml_nodes = _parse_uiautomator_xml(visual_input.ui_hierarchy_xml_path)
        else:
            limitations.append("No UIAutomator XML attached; structure relies on visual contour segmentation.")

        regions: List[VisualRegion] = []
        elements: List[VisualElement] = []
        ocr_used = False

        # Partition boxes into container regions vs atomic elements
        region_roles = {
            VisualElementRole.TOP_BAR,
            VisualElementRole.NAVIGATION,
            VisualElementRole.CARD,
            VisualElementRole.SURFACE,
        }
        for idx, box in enumerate(boxes):
            role, conf, reason = _classify_box(box, metadata.width, metadata.height)
            fg_hex, bg_hex = _sample_region_colors(rgb_array, box, bg_rgb)
            ratio = round(contrast_ratio(fg_hex, bg_hex), 2)

            matched_xml = self._match_xml_node(box, xml_nodes)
            xml_text = str(matched_xml["text"] or matched_xml["content_desc"]) if matched_xml else None
            ocr_text = None
            if enable_ocr and not xml_text and role in {VisualElementRole.TOP_BAR, VisualElementRole.BUTTON, VisualElementRole.TEXT_BLOCK}:
                ocr_text = _try_ocr_on_crop(rgb_array, box)
                if ocr_text is not None:
                    ocr_used = True

            evidence = [
                RecognitionEvidence(
                    signal_name="connected_component_geometry",
                    measurement_method=MeasurementMethod.DIRECTLY_MEASURED,
                    confidence=conf,
                    details=reason,
                )
            ]
            if matched_xml:
                evidence.append(
                    RecognitionEvidence(
                        signal_name="uiautomator_xml_match",
                        measurement_method=MeasurementMethod.DIRECTLY_MEASURED,
                        confidence=0.95,
                        details=f"Matched XML class={matched_xml['class_name']}",
                    )
                )

            if role in region_roles:
                reg_id = f"reg-{idx + 1:03d}"
                density = round(box.area / max(1, metadata.width * metadata.height), 4)
                regions.append(
                    VisualRegion(
                        region_id=reg_id,
                        role=role,
                        bounds=box,
                        dominant_bg_hex=bg_hex if bg_hex != canvas_bg_hex else fg_hex,
                        density_ratio=min(1.0, density),
                        confidence=conf,
                    )
                )
            elem_id = f"el-{idx + 1:03d}"
            elements.append(
                VisualElement(
                    element_id=elem_id,
                    role=role,
                    bounds=box,
                    dominant_fg_hex=fg_hex,
                    dominant_bg_hex=bg_hex,
                    contrast_ratio=ratio,
                    ocr_text=xml_text or ocr_text,
                    xml_resource_id=str(matched_xml["resource_id"]) if matched_xml and matched_xml["resource_id"] else None,
                    xml_class_name=str(matched_xml["class_name"]) if matched_xml and matched_xml["class_name"] else None,
                    confidence=min(1.0, conf + (0.08 if matched_xml else 0.0)),
                    evidence=evidence,
                )
            )

        # Assign parent regions by geometric containment
        for el in elements:
            for reg in regions:
                if (
                    el.bounds.x1 >= reg.bounds.x1
                    and el.bounds.y1 >= reg.bounds.y1
                    and el.bounds.x2 <= reg.bounds.x2
                    and el.bounds.y2 <= reg.bounds.y2
                    and el.bounds != reg.bounds
                ):
                    el.parent_region_id = reg.region_id
                    reg.child_element_ids.append(el.element_id)
                    break

        if metadata.flag_secure_active and len(elements) == 0:
            limitations.append(
                "FLAG_SECURE active on target screen; screenshot pixels may be black/protected without bypass."
            )

        return regions, elements, len(xml_nodes), ocr_used, limitations

    def _match_xml_node(self, box: BoundingBox, xml_nodes: List[Dict[str, object]]) -> Optional[Dict[str, object]]:
        if not xml_nodes:
            return None
        best_iou = 0.0
        best_node: Optional[Dict[str, object]] = None
        for node in xml_nodes:
            nb = node["bounds"]
            assert isinstance(nb, BoundingBox)
            ix1 = max(box.x1, nb.x1)
            iy1 = max(box.y1, nb.y1)
            ix2 = min(box.x2, nb.x2)
            iy2 = min(box.y2, nb.y2)
            inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
            if inter <= 0:
                continue
            union = box.area + nb.area - inter
            iou = inter / max(1, union)
            if iou > best_iou:
                best_iou = iou
                best_node = node
        return best_node if best_iou >= 0.35 else None
