"""Track A: CPU-Verified Reference Image & Video Understanding Pipeline.

Zero GPU / zero torch / zero cv2. Runs deterministically on `PIL + numpy + scipy`
with an injectable `VisionClient` (Gemini Vision in CLI, deterministic offline
fixture in `--no-llm` / pytest).
"""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Protocol, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw
from pydantic import BaseModel, Field
from scipy.fft import dct
from scipy.ndimage import label
from scipy.optimize import curve_fit

from ui_designer.design_system.color_engine import apca_contrast, relative_luminance


class SemanticRegionBox(BaseModel):
    """Normalized Set-of-Mark (SoM) region in pixel coordinates."""

    index: int = Field(ge=0)
    x1: int = Field(ge=0)
    y1: int = Field(ge=0)
    x2: int = Field(gt=0)
    y2: int = Field(gt=0)
    role: str = "container"
    label: str = ""


class KnowledgeItemV2(BaseModel):
    """Structured v2.0 reference knowledge schema emitted by `uniforge ui ingest-ref`."""

    schema_version: str = "2.0"
    source_file: str
    category_id: str
    phash: str
    duplicate_of: Optional[str] = None
    screen_type: Literal["app_screenshot", "infographic_promo"]
    som_applied: bool
    regions: List[SemanticRegionBox] = Field(default_factory=list)
    spatial_relations: List[str] = Field(default_factory=list)
    oklch_roles: Dict[str, str] = Field(default_factory=dict)
    luminance_60_30_10: Tuple[float, float, float] = (0.6, 0.3, 0.1)
    apca_pairs: List[Dict[str, Any]] = Field(default_factory=list)
    semantic_rules: List[str] = Field(default_factory=list)
    motion_spring: Optional[Dict[str, float]] = None


class VisionClient(Protocol):
    """Injectable Vision backend so pytest never depends on live Gemini API calls."""

    def analyze(
        self,
        image: Image.Image,
        *,
        screen_type: Literal["app_screenshot", "infographic_promo"],
        regions: Sequence[SemanticRegionBox],
    ) -> Tuple[List[str], List[str]]:
        """Return `(spatial_relations, semantic_rules)`."""
        ...


class OfflineHeuristicVisionClient:
    """Deterministic offline VisionClient used for `--no-llm` and unit tests."""

    def analyze(
        self,
        image: Image.Image,
        *,
        screen_type: Literal["app_screenshot", "infographic_promo"],
        regions: Sequence[SemanticRegionBox],
    ) -> Tuple[List[str], List[str]]:
        relations: List[str] = []
        if screen_type == "app_screenshot" and len(regions) >= 2:
            for prev, curr in zip(regions[:-1], regions[1:]):
                rel = "above" if prev.y2 <= curr.y1 else "adjacent_to"
                relations.append(f"[{prev.index}] {rel} [{curr.index}]")
        rules = [
            f"screen_type={screen_type}",
            f"detected_regions={len(regions)}",
            "enforce_apca_body_75_ui_60",
        ]
        return relations[:12], rules


class GeminiVisionClient:
    """Live Google Gemini Vision backend (`google-genai`), lazy-imported on demand."""

    def __init__(self, model: str = "gemini-2.5-flash") -> None:
        self.model = model

    def analyze(
        self,
        image: Image.Image,
        *,
        screen_type: Literal["app_screenshot", "infographic_promo"],
        regions: Sequence[SemanticRegionBox],
    ) -> Tuple[List[str], List[str]]:
        from google import genai  # type: ignore[import-not-found]

        client = genai.Client()
        prompt = (
            f"Analyze this {screen_type} UI reference with {len(regions)} marked regions. "
            "Return JSON with keys 'spatial_relations' (list of short strings) and "
            "'semantic_rules' (list of concise UI design rules)."
        )
        resp = client.models.generate_content(model=self.model, contents=[prompt, image])
        text = (resp.text or "").strip()
        try:
            start = text.find("{")
            end = text.rfind("}")
            if start >= 0 and end > start:
                parsed = json.loads(text[start : end + 1])
                rels = [str(x) for x in parsed.get("spatial_relations", [])][:12]
                rules = [str(x) for x in parsed.get("semantic_rules", [])][:12]
                return rels, rules
        except ValueError:
            pass
        return [], [text[:240]] if text else []


def compute_dct_phash(image: Image.Image) -> str:
    """Compute a 64-bit DCT perceptual hash using `numpy` + `scipy.fft.dct`."""
    gray = np.asarray(image.convert("L").resize((32, 32), Image.Resampling.BILINEAR), dtype=np.float64)
    freq = dct(dct(gray, axis=0, norm="ortho"), axis=1, norm="ortho")
    low = freq[:8, :8]
    med = float(np.median(low.flatten()[1:]))
    bits = (low.flatten() > med).astype(int)
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return f"{value:016x}"


def phash_hamming_distance(h1: str, h2: str) -> int:
    """Hamming distance between two 16-char hex perceptual hashes."""
    return (int(h1, 16) ^ int(h2, 16)).bit_count()


def _rgb_to_oklch_str(rgb: Tuple[int, int, int]) -> str:
    """Convert sRGB (0..255) to approximate `oklch(L C H)` string."""
    def _lin(c: float) -> float:
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2])
    l_ = math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m_ = math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s_ = math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    bk = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    C = math.hypot(a, bk)
    H = (math.degrees(math.atan2(bk, a)) + 360.0) % 360.0
    return f"oklch({L:.3f} {C:.3f} {H:.1f})"


def _rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def extract_oklch_and_luminance(
    image: Image.Image,
) -> Tuple[Dict[str, str], Tuple[float, float, float], List[Dict[str, Any]]]:
    """Extract deterministic OKLCH roles, 60-30-10 luminance split, and APCA pairs."""
    thumb = np.asarray(image.convert("RGB").resize((128, 128), Image.Resampling.BILINEAR), dtype=np.uint8)
    flat = thumb.reshape(-1, 3)
    luma = (0.2126 * flat[:, 0] + 0.7152 * flat[:, 1] + 0.0722 * flat[:, 2]) / 255.0

    # Quantize to 6-bit-per-channel buckets for deterministic dominant/secondary/accent roles
    quant = (flat // 16) * 16 + 8
    colors, counts = np.unique(quant, axis=0, return_counts=True)
    order = np.argsort(-counts)
    top_rgb = [tuple(int(x) for x in colors[idx]) for idx in order[:3]]
    while len(top_rgb) < 3:
        top_rgb.append(top_rgb[0])

    # 60-30-10 area coverage across the top 3 luminance clusters
    sorted_counts = counts[order[:3]].astype(np.float64)
    total = float(np.sum(sorted_counts)) or 1.0
    split = tuple(round(float(c / total), 3) for c in sorted_counts)
    while len(split) < 3:
        split = (*split, 0.0)

    canvas_rgb, surface_rgb, accent_rgb = top_rgb[0], top_rgb[1], top_rgb[2]
    ink_rgb = (23, 32, 51) if float(np.mean(luma)) >= 0.45 else (245, 243, 238)

    oklch_roles = {
        "canvas": _rgb_to_oklch_str(canvas_rgb),
        "surface": _rgb_to_oklch_str(surface_rgb),
        "accent": _rgb_to_oklch_str(accent_rgb),
        "ink": _rgb_to_oklch_str(ink_rgb),
    }
    apca_pairs = [
        {
            "pair": "ink_on_canvas",
            "fg": _rgb_to_hex(ink_rgb),
            "bg": _rgb_to_hex(canvas_rgb),
            "lc": apca_contrast(ink_rgb, canvas_rgb),
            "min_wcag": round(relative_luminance(_rgb_to_hex(ink_rgb)), 3),
        },
        {
            "pair": "accent_on_canvas",
            "fg": _rgb_to_hex(accent_rgb),
            "bg": _rgb_to_hex(canvas_rgb),
            "lc": apca_contrast(accent_rgb, canvas_rgb),
        },
    ]
    return oklch_roles, (split[0], split[1], split[2]), apca_pairs


def propose_som_regions(image: Image.Image, *, max_boxes: int = 24, pad: int = 12) -> List[SemanticRegionBox]:
    """Propose Set-of-Mark bounding boxes using pure `PIL + numpy + scipy.ndimage.label`."""
    w, h = image.size
    scale_w = min(256, w)
    scale_h = max(1, int(round(h * (scale_w / max(1, w)))))
    gray = np.asarray(image.convert("L").resize((scale_w, scale_h), Image.Resampling.BILINEAR), dtype=np.float32)

    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    edges = (gx + gy) > 28.0
    labeled, n_comp = label(edges)

    sx = w / float(scale_w)
    sy = h / float(scale_h)
    boxes: List[Tuple[int, int, int, int, int]] = []
    for cid in range(1, n_comp + 1):
        ys, xs = np.where(labeled == cid)
        if ys.size < 20:
            continue
        x1 = max(0, int(xs.min() * sx) - pad)
        y1 = max(0, int(ys.min() * sy) - pad)
        x2 = min(w, int(xs.max() * sx) + pad)
        y2 = min(h, int(ys.max() * sy) + pad)
        area = (x2 - x1) * (y2 - y1)
        if area < (w * h * 0.005) or area > (w * h * 0.85):
            continue
        boxes.append((area, x1, y1, x2, y2))

    boxes.sort(key=lambda t: (t[2], t[1]))
    selected = boxes[:max_boxes]
    return [
        SemanticRegionBox(index=i, x1=x1, y1=y1, x2=x2, y2=y2)
        for i, (_, x1, y1, x2, y2) in enumerate(selected)
    ]


def render_som_overlay(image: Image.Image, regions: Sequence[SemanticRegionBox]) -> Image.Image:
    """Draw numbered `[0], [1], ...` Set-of-Mark overlays onto a copy of `image`."""
    annotated = image.convert("RGB").copy()
    draw = ImageDraw.Draw(annotated)
    for reg in regions:
        draw.rectangle([reg.x1, reg.y1, reg.x2, reg.y2], outline=(194, 69, 33), width=2)
        draw.rectangle([reg.x1, reg.y1, reg.x1 + 26, reg.y1 + 16], fill=(194, 69, 33))
        draw.text((reg.x1 + 4, reg.y1 + 2), f"[{reg.index}]", fill=(255, 255, 255))
    return annotated


def render_adaptive_crops(image: Image.Image) -> List[Image.Image]:
    """Ferret-UI 2 style 2x2 adaptive zoom crops for dense infographic posters."""
    w, h = image.size
    hw, hh = w // 2, h // 2
    return [
        image.crop((0, 0, hw, hh)),
        image.crop((hw, 0, w, hh)),
        image.crop((0, hh, hw, h)),
        image.crop((hw, hh, w, h)),
    ]


def classify_screen_type(
    image: Image.Image,
    *,
    hint: Literal["auto", "app_screenshot", "infographic_promo"] = "auto",
) -> Literal["app_screenshot", "infographic_promo"]:
    """Gate between flat app screenshots (SoM-safe) and promo slides (bypass SoM)."""
    if hint in ("app_screenshot", "infographic_promo"):
        return hint
    w, h = image.size
    if w >= 1000 and abs(w - h) < 250:
        return "infographic_promo"
    arr = np.asarray(image.convert("RGB").resize((128, 128), Image.Resampling.BILINEAR), dtype=np.float32)
    border_std = float(np.std(arr[0:6, :, :]))
    return "infographic_promo" if border_std > 48.0 else "app_screenshot"


def _damped_spring(t: np.ndarray, omega_n: float, zeta: float) -> np.ndarray:
    zeta_c = min(0.99, max(0.05, zeta))
    omega_d = omega_n * np.sqrt(1.0 - zeta_c**2)
    return 1.0 - np.exp(-zeta_c * omega_n * t) * (
        np.cos(omega_d * t) + (zeta_c / np.sqrt(1.0 - zeta_c**2)) * np.sin(omega_d * t)
    )


def extract_video_spring_motion(video_path: Path) -> Optional[Dict[str, float]]:
    """Optional `--video` keyframe spring curve estimator via `/usr/bin/ffmpeg` + `scipy.optimize.curve_fit`."""
    if not Path(video_path).is_file():
        return None
    with tempfile.TemporaryDirectory() as tmp:
        out_pattern = str(Path(tmp) / "frame_%04d.png")
        proc = subprocess.run(
            ["ffmpeg", "-y", "-i", str(video_path), "-vf", "fps=15,scale=128:-1", "-frames:v", "24", out_pattern],
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            return None
        frames = sorted(Path(tmp).glob("frame_*.png"))
        if len(frames) < 4:
            return None
        arrs = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) for p in frames]
        diffs = np.array([float(np.mean(np.abs(arrs[i] - arrs[0]))) for i in range(len(arrs))], dtype=np.float64)
        peak = float(np.max(diffs))
        if peak <= 1e-3:
            return None
        y = diffs / peak
        t = np.arange(len(y), dtype=np.float64) / 15.0
        try:
            popt, _ = curve_fit(_damped_spring, t, y, p0=[18.0, 0.8], bounds=([2.0, 0.05], [80.0, 0.99]))
            omega_n, zeta = float(popt[0]), float(popt[1])
            return {
                "stiffness": round(omega_n**2, 2),
                "damping_ratio": round(zeta, 3),
                "duration_ms": round((len(y) / 15.0) * 1000.0, 1),
            }
        except Exception:
            return None


def ingest_reference(
    source_path: Path,
    *,
    category_id: str = "03_shapes_radii_and_surfaces",
    screen_type_hint: Literal["auto", "app_screenshot", "infographic_promo"] = "auto",
    out_dir: Optional[Path] = None,
    no_llm: bool = False,
    video: bool = False,
    existing_phashes: Optional[Dict[str, str]] = None,
    vision_client: Optional[VisionClient] = None,
) -> KnowledgeItemV2:
    """Ingest a UI reference image (or video with `--video`) into `KnowledgeItemV2`."""
    src = Path(source_path).resolve()
    motion_spring: Optional[Dict[str, float]] = None
    if video:
        motion_spring = extract_video_spring_motion(src)
        with tempfile.TemporaryDirectory() as tmp:
            thumb_path = Path(tmp) / "keyframe.png"
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(src), "-frames:v", "1", str(thumb_path)],
                capture_output=True,
                check=False,
            )
            image = Image.open(thumb_path).convert("RGB") if thumb_path.is_file() else Image.new("RGB", (360, 640), (245, 243, 238))
    else:
        image = Image.open(src).convert("RGB")

    phash = compute_dct_phash(image)
    dup_of: Optional[str] = None
    if existing_phashes:
        for known_hash, known_name in existing_phashes.items():
            if phash_hamming_distance(phash, known_hash) <= 4:
                dup_of = known_name
                break

    screen_type = classify_screen_type(image, hint=screen_type_hint)
    oklch_roles, lum_split, apca_pairs = extract_oklch_and_luminance(image)

    if screen_type == "app_screenshot":
        regions = propose_som_regions(image)
        som_applied = True
        vision_input = render_som_overlay(image, regions)
    else:
        regions = []
        som_applied = False
        crops = render_adaptive_crops(image)
        vision_input = crops[0] if crops else image

    client: VisionClient = vision_client or (OfflineHeuristicVisionClient() if no_llm else GeminiVisionClient())
    relations, rules = client.analyze(vision_input, screen_type=screen_type, regions=regions)

    item = KnowledgeItemV2(
        source_file=str(src.name),
        category_id=category_id,
        phash=phash,
        duplicate_of=dup_of,
        screen_type=screen_type,
        som_applied=som_applied,
        regions=regions,
        spatial_relations=relations,
        oklch_roles=oklch_roles,
        luminance_60_30_10=lum_split,
        apca_pairs=apca_pairs,
        semantic_rules=rules,
        motion_spring=motion_spring,
    )

    if out_dir is not None:
        target_dir = Path(out_dir).resolve()
        target_dir.mkdir(parents=True, exist_ok=True)
        out_json = target_dir / "knowledge_v2.json"
        out_json.write_text(item.model_dump_json(indent=2) + "\n", encoding="utf-8")

    return item
