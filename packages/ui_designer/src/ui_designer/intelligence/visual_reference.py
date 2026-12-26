"""E04: Deterministic Visual Reference Intelligence Engine (`WS-06`)."""

from __future__ import annotations

import hashlib
import re
import struct
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Protocol, Tuple

from ui_designer.core.intelligence_models import (
    MeasurementMethod,
    SourceProvenance,
    VisualReferenceProfile,
    VisualRegion,
    VisualTokenCandidate,
)

_MAX_IMAGE_BYTES = 10_485_760  # 10 MiB
_MAX_IMAGE_PIXELS = 4096 * 4096
_SVG_SCRIPT_RE = re.compile(r"<\s*script\b|on\w+\s*=|javascript\s*:", re.IGNORECASE)
_SVG_EXTERNAL_REF_RE = re.compile(r'(?:href|xlink:href)\s*=\s*["\']\s*(?:https?:|file:|//)', re.IGNORECASE)
_SVG_HEX_RE = re.compile(r"#[0-9a-fA-F]{6}\b")


class VisualModelProvider(Protocol):
    """Optional VLM interface (not required for deterministic P3 operation)."""

    def describe_reference(self, image_path: Path) -> Dict[str, object]:
        ...


class VisualReferenceEngine:
    """Safely analyzes PNG/JPEG/SVG references with deterministic fallback (no fabricated VLM/OCR)."""

    def __init__(self, vlm_provider: Optional[VisualModelProvider] = None) -> None:
        self.vlm_provider = vlm_provider

    def analyze_file(self, image_path: Path) -> VisualReferenceProfile:
        """Inspect PNG, JPEG, or SVG safely and return a provenance-tagged VisualReferenceProfile."""
        target = Path(image_path).resolve(strict=True)
        if not target.is_file():
            raise FileNotFoundError(f"Visual reference file not found: {target}")
        raw = target.read_bytes()
        if len(raw) > _MAX_IMAGE_BYTES:
            raise ValueError(f"Visual reference exceeds max size {_MAX_IMAGE_BYTES} bytes")

        src_hash = hashlib.sha256(raw).hexdigest()[:16]
        suffix = target.suffix.lower()
        now = datetime.now(timezone.utc).isoformat()
        prov = SourceProvenance(
            source_id=target.name,
            source_type=f"visual_{suffix.lstrip('.')}",
            source_hash=src_hash,
            retrieved_at=now,
            extraction_method="deterministic_visual_analyzer",
            license="LOCAL_REFERENCE",
        )

        if suffix == ".svg":
            return self._analyze_svg(raw, src_hash, prov)
        if suffix in {".png", ".jpg", ".jpeg"}:
            return self._analyze_raster(target, raw, suffix, src_hash, prov)
        raise ValueError(f"Unsupported visual reference format '{suffix}'; expected .png, .jpg, .jpeg, or .svg")

    def _analyze_svg(self, raw: bytes, src_hash: str, prov: SourceProvenance) -> VisualReferenceProfile:
        text = raw.decode("utf-8")
        upper_text = text.upper()
        if "<!DOCTYPE" in upper_text or "<!ENTITY" in upper_text:
            raise ValueError("SVG contains disallowed DOCTYPE or ENTITY declaration")
        if _SVG_SCRIPT_RE.search(text):
            raise ValueError("SVG contains unsafe script or event-handler markup")
        if _SVG_EXTERNAL_REF_RE.search(text):
            raise ValueError("SVG contains disallowed external resource reference")

        root = ET.fromstring(text)
        w = root.attrib.get("width", "")
        h = root.attrib.get("height", "")
        dims: Optional[Tuple[int, int]] = None
        aspect: Optional[float] = None
        if w.rstrip("px").isdigit() and h.rstrip("px").isdigit():
            wi, hi = int(w.rstrip("px")), int(h.rstrip("px"))
            if wi > 0 and hi > 0:
                dims = (wi, hi)
                aspect = round(wi / hi, 3)

        colors = sorted(set(_SVG_HEX_RE.findall(text)))[:5]
        palette = [
            VisualTokenCandidate(role_hint=f"palette_{i}", value=c.upper(), method=MeasurementMethod.DIRECTLY_MEASURED)
            for i, c in enumerate(colors)
        ]
        return VisualReferenceProfile(
            reference_id=f"ref-{src_hash[:10]}",
            source_hash=src_hash,
            source_type="svg",
            image_dimensions=dims,
            aspect_ratio=aspect,
            dominant_palette=palette,
            layout_regions=[
                VisualRegion(
                    region_id="svg_canvas",
                    bounds_norm=(0.0, 0.0, 1.0, 1.0),
                    candidate_role="root_container",
                    method=MeasurementMethod.STRUCTURALLY_INFERRED,
                )
            ],
            density_profile="vector",
            hierarchy_candidates=[],
            component_candidates=[],
            confidence=0.65,
            analysis_method="svg_xml_deterministic",
            limitations=[
                "No OCR or VLM semantic understanding executed; colors and viewport extracted deterministically."
            ],
            provenance=prov,
        )

    def _analyze_raster(
        self, target: Path, raw: bytes, suffix: str, src_hash: str, prov: SourceProvenance
    ) -> VisualReferenceProfile:
        dims: Optional[Tuple[int, int]] = None
        palette: List[VisualTokenCandidate] = []
        method_label = "binary_header_fallback"
        limitations = [
            "No OCR or VLM semantic understanding executed; layout zones are geometric approximations only."
        ]

        try:
            from PIL import Image

            Image.MAX_IMAGE_PIXELS = _MAX_IMAGE_PIXELS
            with Image.open(target) as img:
                img.verify()
            with Image.open(target) as img2:
                dims = (int(img2.width), int(img2.height))
                if dims[0] * dims[1] > _MAX_IMAGE_PIXELS:
                    raise ValueError("Image pixel count exceeds safety limit")
                rgb = img2.convert("RGB").resize((32, 32))
                counts = rgb.getcolors(maxcolors=1024) or []
                top = sorted(counts, key=lambda item: item[0], reverse=True)[:4]
                for idx, (_cnt, (r, g, b)) in enumerate(top):
                    palette.append(
                        VisualTokenCandidate(
                            role_hint=f"dominant_{idx}",
                            value=f"#{r:02X}{g:02X}{b:02X}",
                            method=MeasurementMethod.DIRECTLY_MEASURED,
                        )
                    )
                method_label = "pillow_histogram_and_geometry"
        except ImportError:
            limitations.append("Pillow not installed; fell back to PNG header dimension inspection.")
            if suffix == ".png" and len(raw) >= 24 and raw[:8] == b"\x89PNG\r\n\x1a\n":
                wi, hi = struct.unpack(">II", raw[16:24])
                dims = (wi, hi)

        if dims is None or dims[0] <= 0 or dims[1] <= 0:
            raise ValueError(f"Malformed or unreadable raster image: {target.name}")

        aspect = round(dims[0] / dims[1], 3)
        regions = [
            VisualRegion(
                region_id="top_bar_zone",
                bounds_norm=(0.0, 0.0, 1.0, 0.14),
                candidate_role="header_or_app_bar",
                method=MeasurementMethod.STRUCTURALLY_INFERRED,
            ),
            VisualRegion(
                region_id="primary_content_zone",
                bounds_norm=(0.0, 0.14, 1.0, 0.86),
                candidate_role="content_body",
                method=MeasurementMethod.STRUCTURALLY_INFERRED,
            ),
            VisualRegion(
                region_id="bottom_action_zone",
                bounds_norm=(0.0, 0.86, 1.0, 1.0),
                candidate_role="bottom_bar_or_cta",
                method=MeasurementMethod.STRUCTURALLY_INFERRED,
            ),
        ]
        return VisualReferenceProfile(
            reference_id=f"ref-{src_hash[:10]}",
            source_hash=src_hash,
            source_type=suffix.lstrip("."),
            image_dimensions=dims,
            aspect_ratio=aspect,
            dominant_palette=palette,
            layout_regions=regions,
            density_profile="compact" if aspect < 0.7 else "expanded",
            hierarchy_candidates=["header_region", "main_content_region", "bottom_action_region"],
            component_candidates=[],
            confidence=0.6 if palette else 0.4,
            analysis_method=method_label,
            limitations=limitations,
            provenance=prov,
        )
