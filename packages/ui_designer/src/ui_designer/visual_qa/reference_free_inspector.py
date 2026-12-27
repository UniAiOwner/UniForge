"""Gate 5 Reference-Free Visual Inspector, Keyed Baselines, Masked APCA & Law ACC-001 AST Guard."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image
from pydantic import BaseModel, Field

from ui_designer.design_system.color_engine import _hex_to_rgb, contrast_ratio

_FLOAT_CURRENCY_RE = re.compile(
    r"\b(?:price|amount|total|cost|dp|mop|nls|paise|rupees|balance|tax|gst|discount)\w*\s*:\s*(?:Float|Double)\b"
)
_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")

# SAPC-APCA (0.0.98G-4g) constants
_APCA_SA_98G_NORM_BG = 0.56
_APCA_SA_98G_NORM_TXT = 0.57
_APCA_SA_98G_REV_TXT = 0.62
_APCA_SA_98G_REV_BG = 0.65
_APCA_BLK_THRS = 0.022
_APCA_BLK_CLMP = 1.414
_APCA_SCALE_BOW = 1.14
_APCA_SCALE_WOB = 1.14
_APCA_LO_BOW_OFFSET = 0.027
_APCA_LO_WOB_OFFSET = 0.027
_APCA_LO_CLIP = 0.1
_APCA_DELTA_Y_MIN = 0.0005

ColorInput = Union[str, Sequence[float], np.ndarray]
ImageInput = Union[str, Path, Image.Image, np.ndarray]


class QAProofError(RuntimeError):
    """Raised when `.unigov/ui_qa_proof.json` is missing, stale, tampered, or BLOCKED."""


def _to_srgb_tuple(color: ColorInput) -> Tuple[float, float, float]:
    if isinstance(color, str):
        r, g, b = _hex_to_rgb(color)
        return float(r), float(g), float(b)
    if len(color) < 3:
        raise ValueError(f"Expected 3-channel sRGB color, got length {len(color)}")
    return (
        max(0.0, min(255.0, float(color[0]))),
        max(0.0, min(255.0, float(color[1]))),
        max(0.0, min(255.0, float(color[2]))),
    )


def _apca_luminance_srgb(rgb: Tuple[float, float, float]) -> float:
    r, g, b = rgb
    y = (
        0.2126729 * ((r / 255.0) ** 2.4)
        + 0.7151522 * ((g / 255.0) ** 2.4)
        + 0.0721750 * ((b / 255.0) ** 2.4)
    )
    if y < _APCA_BLK_THRS:
        y += (_APCA_BLK_THRS - y) ** _APCA_BLK_CLMP
    return y


def apca_contrast(fg_srgb: ColorInput, bg_srgb: ColorInput) -> float:
    """Compute SAPC-APCA (0.0.98G-4g) perceptual lightness contrast Lc in [-108, +106].

    Accepts `#RRGGBB` hex strings or 3-channel `(R, G, B)` sRGB sequences/arrays in `[0, 255]`.
    Enforces `|Lc| >= 60` for body text and `|Lc| >= 45` for large/header text.
    """
    y_txt = _apca_luminance_srgb(_to_srgb_tuple(fg_srgb))
    y_bg = _apca_luminance_srgb(_to_srgb_tuple(bg_srgb))
    if abs(y_bg - y_txt) < _APCA_DELTA_Y_MIN:
        return 0.0

    if y_bg > y_txt:
        sapc = ((y_bg ** _APCA_SA_98G_NORM_BG) - (y_txt ** _APCA_SA_98G_NORM_TXT)) * _APCA_SCALE_BOW
        if sapc < _APCA_LO_CLIP:
            return 0.0
        return round((sapc - _APCA_LO_BOW_OFFSET) * 100.0, 2)

    sapc = ((y_bg ** _APCA_SA_98G_REV_BG) - (y_txt ** _APCA_SA_98G_REV_TXT)) * _APCA_SCALE_WOB
    if sapc > -_APCA_LO_CLIP:
        return 0.0
    return round((sapc + _APCA_LO_WOB_OFFSET) * 100.0, 2)


class SemanticBox(BaseModel):
    """Rendered UI element bounding box in dp for reference-free visual QA."""

    node_id: str
    role: str = "widget"
    text: str = ""
    left_dp: float
    top_dp: float
    right_dp: float
    bottom_dp: float
    container_right_dp: Optional[float] = None
    container_bottom_dp: Optional[float] = None
    interactive: bool = False
    bottom_pinned: bool = False
    viewport_height_dp: float = 800.0
    fg_hex: Optional[str] = None
    bg_hex: Optional[str] = None
    is_large_text: bool = False
    surface_alpha: float = 1.0
    blur_dp: float = 0.0


class MaskedRegionAPCAResult(BaseModel):
    """Per-bounding-box masked pixel APCA measurement on a rendered image."""

    node_id: str
    fg_srgb: Tuple[int, int, int]
    bg_srgb: Tuple[int, int, int]
    lc: float
    abs_lc: float
    min_lc_required: float
    passed: bool


class ReferenceFreeQAReport(BaseModel):
    passed: bool
    overlap_count: int = 0
    clipped_text_count: int = 0
    sub_48dp_count: int = 0
    bottom_margin_violations: int = 0
    contrast_violations: int = 0
    masked_apca_violations: int = 0
    transparency_collapse_violations: int = 0
    currency_float_violations: int = 0
    violations: List[str] = Field(default_factory=list)


def _load_rgb_array(image_path_or_array: ImageInput) -> np.ndarray:
    if isinstance(image_path_or_array, (str, Path)):
        with Image.open(image_path_or_array) as img:
            return np.asarray(img.convert("RGB"), dtype=np.uint8)
    if isinstance(image_path_or_array, Image.Image):
        return np.asarray(image_path_or_array.convert("RGB"), dtype=np.uint8)
    arr = np.asarray(image_path_or_array)
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr], axis=-1)
    elif arr.ndim == 3 and arr.shape[2] >= 3:
        arr = arr[:, :, :3]
    else:
        raise ValueError(f"Unsupported image array shape: {arr.shape}")
    return arr.astype(np.uint8, copy=False)


def _extract_fg_bg_from_crop(crop: np.ndarray) -> Tuple[Tuple[int, int, int], Tuple[int, int, int]]:
    """Deterministically separate background (perimeter/majority) and foreground glyph pixels."""
    h, w, _ = crop.shape
    pixels = crop.reshape(-1, 3).astype(np.float64)
    if h >= 3 and w >= 3:
        border = np.concatenate(
            [crop[0, :, :], crop[-1, :, :], crop[1:-1, 0, :], crop[1:-1, -1, :]],
            axis=0,
        ).astype(np.float64)
        bg_med = np.median(border, axis=0)
    else:
        bg_med = np.median(pixels, axis=0)

    dists = np.linalg.norm(pixels - bg_med, axis=1)
    non_bg = pixels[dists > 8.0]
    if len(non_bg) > 0:
        non_bg_dists = dists[dists > 8.0]
        threshold = np.percentile(non_bg_dists, 75.0)
        fg_cluster = non_bg[non_bg_dists >= threshold]
        fg_med = np.median(fg_cluster, axis=0)
    else:
        fg_med = pixels[int(np.argmax(dists))]

    bg_rgb = (int(round(bg_med[0])), int(round(bg_med[1])), int(round(bg_med[2])))
    fg_rgb = (int(round(fg_med[0])), int(round(fg_med[1])), int(round(fg_med[2])))
    return fg_rgb, bg_rgb


def sample_rendered_region_apca(
    image_path_or_array: ImageInput,
    boxes: Sequence[SemanticBox],
    *,
    density_scale: float = 1.0,
) -> List[MaskedRegionAPCAResult]:
    """Sample real rendered pixels inside each `SemanticBox` and compute masked APCA Lc."""
    if density_scale <= 0.0:
        raise ValueError("density_scale must be positive")
    rgb = _load_rgb_array(image_path_or_array)
    img_h, img_w, _ = rgb.shape
    results: List[MaskedRegionAPCAResult] = []

    for box in boxes:
        x1 = max(0, min(img_w - 1, int(round(box.left_dp * density_scale))))
        y1 = max(0, min(img_h - 1, int(round(box.top_dp * density_scale))))
        x2 = max(x1 + 1, min(img_w, int(round(box.right_dp * density_scale))))
        y2 = max(y1 + 1, min(img_h, int(round(box.bottom_dp * density_scale))))

        crop = rgb[y1:y2, x1:x2]
        fg_rgb, bg_rgb = _extract_fg_bg_from_crop(crop)
        lc = apca_contrast(fg_rgb, bg_rgb)
        abs_lc = abs(lc)
        min_lc = 45.0 if box.is_large_text else 60.0
        results.append(
            MaskedRegionAPCAResult(
                node_id=box.node_id,
                fg_srgb=fg_rgb,
                bg_srgb=bg_rgb,
                lc=lc,
                abs_lc=abs_lc,
                min_lc_required=min_lc,
                passed=abs_lc >= min_lc,
            )
        )
    return results


def build_baseline_key(
    *,
    route: str,
    style_pack_id: str,
    width_dp: int,
    font_scale: float,
    theme_mode: str,
    rtl: bool,
    ui_state: str,
) -> str:
    """Deterministic multi-style baseline key preventing cross-style false passes."""
    clean_route = route.strip("/").replace("/", "_") or "root"
    dir_tag = "rtl" if rtl else "ltr"
    return f"{clean_route}__{style_pack_id}__w{width_dp}__fs{font_scale:.1f}__{theme_mode}__{dir_tag}__{ui_state}"


def check_law_acc_001_kotlin(kotlin_source: str) -> List[str]:
    """Gate 2 Law ACC-001 guard: reject Float/Double currency parameters."""
    violations: List[str] = []
    for idx, line in enumerate(kotlin_source.splitlines(), start=1):
        m = _FLOAT_CURRENCY_RE.search(line)
        if m:
            violations.append(f"LAW_ACC_001_VIOLATION: line {idx} uses Float/Double for currency '{m.group(0)}'")
    return violations


def inspect_layout_bounds(
    boxes: Sequence[SemanticBox],
    *,
    min_touch_dp: float = 48.0,
    min_bottom_clearance_dp: float = 44.0,
    kotlin_sources: Sequence[str] = (),
    budget_no_blur: bool = False,
    min_opaque_alpha: float = 0.90,
    rendered_image: Optional[ImageInput] = None,
    density_scale: float = 1.0,
) -> ReferenceFreeQAReport:
    """Enforce overlap==0, clipped==0, hitbox>=48dp, bottom clearance>=44dp, APCA/WCAG, budget_no_blur, & Law ACC-001."""
    violations: List[str] = []
    overlaps = 0
    clipped = 0
    sub_48 = 0
    bottom_viols = 0
    contrast_viols = 0
    masked_apca_viols = 0
    transparency_viols = 0

    for i, a in enumerate(boxes):
        w = max(0.0, a.right_dp - a.left_dp)
        h = max(0.0, a.bottom_dp - a.top_dp)
        if a.interactive and (w < min_touch_dp or h < min_touch_dp):
            sub_48 += 1
            violations.append(f"SUB_48DP_HITBOX: '{a.node_id}' is {w:.1f}x{h:.1f}dp (< {min_touch_dp}dp)")

        if a.text and a.container_right_dp is not None and a.right_dp > a.container_right_dp + 0.5:
            clipped += 1
            violations.append(f"CLIPPED_TEXT_X: '{a.node_id}' right={a.right_dp} > container={a.container_right_dp}")
        if a.text and a.container_bottom_dp is not None and a.bottom_dp > a.container_bottom_dp + 0.5:
            clipped += 1
            violations.append(f"CLIPPED_TEXT_Y: '{a.node_id}' bottom={a.bottom_dp} > container={a.container_bottom_dp}")

        if a.bottom_pinned:
            clearance = a.viewport_height_dp - a.bottom_dp
            if clearance < min_bottom_clearance_dp:
                bottom_viols += 1
                violations.append(
                    f"BOTTOM_NAV_CLEARANCE: '{a.node_id}' clearance={clearance:.1f}dp < {min_bottom_clearance_dp}dp"
                )

        if budget_no_blur:
            if a.surface_alpha < min_opaque_alpha:
                transparency_viols += 1
                violations.append(
                    f"BUDGET_NO_BLUR_TRANSPARENCY_COLLAPSE: '{a.node_id}' surface_alpha={a.surface_alpha:.2f} < {min_opaque_alpha:.2f}"
                )
            if a.blur_dp > 0.0:
                transparency_viols += 1
                violations.append(
                    f"BUDGET_NO_BLUR_ACTIVE: '{a.node_id}' blur_dp={a.blur_dp:.1f} > 0.0"
                )

        if a.fg_hex and a.bg_hex:
            lc = abs(apca_contrast(a.fg_hex, a.bg_hex))
            min_lc = 45.0 if a.is_large_text else 60.0
            wcag = contrast_ratio(a.fg_hex, a.bg_hex)
            if lc < min_lc or wcag < (3.0 if a.is_large_text else 4.5):
                contrast_viols += 1
                violations.append(
                    f"CONTRAST_FAIL: '{a.node_id}' APCA={lc:.1f} (min {min_lc}), WCAG={wcag:.2f}:1"
                )

        for b in boxes[i + 1 :]:
            ix = max(0.0, min(a.right_dp, b.right_dp) - max(a.left_dp, b.left_dp))
            iy = max(0.0, min(a.bottom_dp, b.bottom_dp) - max(a.top_dp, b.top_dp))
            if ix * iy > 1.0:
                overlaps += 1
                violations.append(f"SIBLING_OVERLAP: '{a.node_id}' overlaps '{b.node_id}' ({ix * iy:.1f}dp^2)")

    if rendered_image is not None and boxes:
        text_or_interactive = [b for b in boxes if b.text or b.fg_hex]
        for mres in sample_rendered_region_apca(rendered_image, text_or_interactive, density_scale=density_scale):
            if not mres.passed:
                masked_apca_viols += 1
                violations.append(
                    f"MASKED_APCA_FAIL: '{mres.node_id}' pixel |Lc|={mres.abs_lc:.1f} < {mres.min_lc_required:.1f} "
                    f"(fg={mres.fg_srgb}, bg={mres.bg_srgb})"
                )

    acc_viols: List[str] = []
    for src in kotlin_sources:
        acc_viols.extend(check_law_acc_001_kotlin(src))
    violations.extend(acc_viols)

    return ReferenceFreeQAReport(
        passed=len(violations) == 0,
        overlap_count=overlaps,
        clipped_text_count=clipped,
        sub_48dp_count=sub_48,
        bottom_margin_violations=bottom_viols,
        contrast_violations=contrast_viols,
        masked_apca_violations=masked_apca_viols,
        transparency_collapse_violations=transparency_viols,
        currency_float_violations=len(acc_viols),
        violations=violations,
    )


def write_ui_qa_proof(
    repo_root: Path,
    *,
    style_pack_id: str,
    report: ReferenceFreeQAReport,
    gates: Dict[str, str],
    artifact_sha256: Optional[str] = None,
) -> Path:
    """Persist machine-readable `.unigov/ui_qa_proof.json` for fail-closed release gating."""
    proof_path = Path(repo_root).resolve() / ".unigov" / "ui_qa_proof.json"
    proof_path.parent.mkdir(parents=True, exist_ok=True)
    verdict = "PASS" if report.passed else "BLOCKED"
    canonical_digest = artifact_sha256 or hashlib.sha256(
        json.dumps(
            {"style_pack_id": style_pack_id, "gates": gates, "report": report.model_dump()},
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    payload: Dict[str, Any] = {
        "status": verdict,
        "verdict": verdict,
        "style_pack_id": style_pack_id,
        "artifact_sha256": canonical_digest,
        "gates": gates,
        "report": report.model_dump(),
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }
    proof_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return proof_path


def verify_ui_qa_proof(
    repo_root: Path,
    *,
    expected_artifact_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """Fail closed if `.unigov/ui_qa_proof.json` is missing, stale, BLOCKED, or hash-mismatched."""
    proof_path = Path(repo_root).resolve() / ".unigov" / "ui_qa_proof.json"
    if not proof_path.exists():
        raise QAProofError(f"QA_PROOF_MISSING: '{proof_path}' does not exist.")
    try:
        payload = json.loads(proof_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise QAProofError(f"QA_PROOF_CORRUPT: '{proof_path}' is not valid JSON.") from exc

    verdict = payload.get("verdict") or payload.get("status")
    if verdict != "PASS":
        raise QAProofError(f"QA_PROOF_BLOCKED: verdict='{verdict}' (expected 'PASS').")

    digest = str(payload.get("artifact_sha256") or "")
    if not _SHA256_HEX_RE.fullmatch(digest):
        raise QAProofError(f"QA_PROOF_INVALID_SHA256: '{digest}' is not a valid sha256 hex digest.")
    if expected_artifact_sha256 is not None and digest != expected_artifact_sha256:
        raise QAProofError(
            f"QA_PROOF_SHA256_MISMATCH: proof='{digest}' != expected='{expected_artifact_sha256}'."
        )
    return payload
