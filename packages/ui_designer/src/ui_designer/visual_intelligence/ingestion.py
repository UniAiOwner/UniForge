"""P11.1: Safe, deterministic visual artifact ingestion & normalization."""

from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Tuple

import numpy as np
from PIL import Image, ImageOps

from ui_designer.visual_intelligence.models import VisualAssetMetadata, VisualInput

MAX_IMAGE_BYTES = 10_485_760  # 10 MiB
MAX_IMAGE_PIXELS = 4096 * 4096
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_JPEG_MAGIC = b"\xff\xd8\xff"
_SVG_SCRIPT_RE = re.compile(r"<\s*script\b|on\w+\s*=|javascript\s*:", re.IGNORECASE)
_SVG_EXTERNAL_REF_RE = re.compile(r'(?:href|xlink:href)\s*=\s*["\']\s*(?:https?:|file:|//)', re.IGNORECASE)


class VisualIngestionError(ValueError):
    """Raised when a visual artifact fails safety, size, or format validation."""


class VisualIngestionEngine:
    """Safely loads and normalizes local PNG, JPEG, or SVG visual artifacts."""

    def __init__(self, *, allowed_root: Path | None = None) -> None:
        self.allowed_root = Path(allowed_root).resolve() if allowed_root is not None else None

    def _validate_path(self, raw_path: str) -> Path:
        candidate = Path(raw_path)
        if candidate.is_symlink():
            raise VisualIngestionError(f"Symlink visual input is not allowed: {raw_path}")
        resolved = candidate.resolve(strict=True)
        if not resolved.is_file():
            raise VisualIngestionError(f"Visual input is not a regular file: {resolved}")
        if self.allowed_root is not None and not resolved.is_relative_to(self.allowed_root):
            raise VisualIngestionError(f"Visual input escapes allowed root {self.allowed_root}: {resolved}")
        return resolved

    def ingest(self, visual_input: VisualInput) -> Tuple[VisualAssetMetadata, np.ndarray]:
        """Validate, normalize to RGB uint8 numpy array `(H, W, 3)`, and emit metadata."""
        target = self._validate_path(visual_input.image_path)
        raw = target.read_bytes()
        if not raw:
            raise VisualIngestionError(f"Visual input is empty: {target}")
        if len(raw) > MAX_IMAGE_BYTES:
            raise VisualIngestionError(f"Visual input exceeds {MAX_IMAGE_BYTES} bytes: {len(raw)}")

        sha256 = hashlib.sha256(raw).hexdigest()
        suffix = target.suffix.lower()

        if suffix == ".svg":
            rgb_array, width, height, has_alpha = self._ingest_svg(raw)
            fmt = "SVG"
        elif suffix in {".png", ".jpg", ".jpeg"}:
            rgb_array, width, height, has_alpha, fmt = self._ingest_raster(target, raw, suffix)
        else:
            raise VisualIngestionError(f"Unsupported visual format '{suffix}'; expected .png, .jpg, .jpeg, or .svg")

        metadata = VisualAssetMetadata(
            asset_id=f"vis-{sha256[:12]}",
            source_path=str(target),
            source_kind=visual_input.source_kind,
            format_name=fmt,
            sha256=sha256,
            byte_size=len(raw),
            width=width,
            height=height,
            aspect_ratio=round(width / height, 4),
            density_dpi=visual_input.density_dpi,
            has_alpha=has_alpha,
            flag_secure_active=visual_input.flag_secure_active,
            ingested_at=datetime.now(timezone.utc).isoformat(),
        )
        return metadata, rgb_array

    def _ingest_raster(self, target: Path, raw: bytes, suffix: str) -> Tuple[np.ndarray, int, int, bool, str]:
        if suffix == ".png" and not raw.startswith(_PNG_MAGIC):
            raise VisualIngestionError("File extension is .png but magic bytes do not match PNG")
        if suffix in {".jpg", ".jpeg"} and not raw.startswith(_JPEG_MAGIC):
            raise VisualIngestionError("File extension is JPEG but magic bytes do not match JPEG")

        prev_max_pixels = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
        try:
            with Image.open(target) as img:
                img.verify()
            with Image.open(target) as img:
                transposed = ImageOps.exif_transpose(img)
                width, height = transposed.size
                if width <= 0 or height <= 0 or (width * height) > MAX_IMAGE_PIXELS:
                    raise VisualIngestionError(
                        f"Image dimensions {width}x{height} exceed pixel guard ({MAX_IMAGE_PIXELS})"
                    )
                has_alpha = transposed.mode in {"RGBA", "LA", "PA"} or ("transparency" in transposed.info)
                fmt = (img.format or suffix.lstrip(".")).upper()
                rgb = transposed.convert("RGB")
                arr = np.asarray(rgb, dtype=np.uint8)
                return arr, width, height, has_alpha, fmt
        except VisualIngestionError:
            raise
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise VisualIngestionError(f"Corrupt or unsafe raster image '{target.name}': {exc}") from exc
        finally:
            Image.MAX_IMAGE_PIXELS = prev_max_pixels

    def _ingest_svg(self, raw: bytes) -> Tuple[np.ndarray, int, int, bool]:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise VisualIngestionError(f"SVG is not valid UTF-8: {exc}") from exc

        upper = text.upper()
        if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
            raise VisualIngestionError("SVG contains disallowed DOCTYPE or ENTITY declaration")
        if _SVG_SCRIPT_RE.search(text):
            raise VisualIngestionError("SVG contains unsafe script or event-handler markup")
        if _SVG_EXTERNAL_REF_RE.search(text):
            raise VisualIngestionError("SVG contains disallowed external resource reference")

        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            raise VisualIngestionError(f"Malformed SVG XML: {exc}") from exc

        w_raw = root.attrib.get("width", "360").rstrip("px")
        h_raw = root.attrib.get("height", "640").rstrip("px")
        width = int(w_raw) if w_raw.isdigit() and int(w_raw) > 0 else 360
        height = int(h_raw) if h_raw.isdigit() and int(h_raw) > 0 else 640
        if width * height > MAX_IMAGE_PIXELS:
            raise VisualIngestionError(f"SVG dimensions {width}x{height} exceed pixel guard")

        # Deterministic synthetic canvas representation for SVG structural inspection
        canvas = np.full((height, width, 3), 255, dtype=np.uint8)
        return canvas, width, height, False
