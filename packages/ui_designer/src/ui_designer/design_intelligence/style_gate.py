"""Mandatory Project Style Gate & 6-Question Style Interview (Phase U1).

Eliminates silent `visual_direction = "modern_material3_clean"` defaults by
enforcing an explicit `.unigov/ui_style_lock.json` contract before any
UniDesign token/screen generation runs.
"""

from __future__ import annotations

import json
import re
import warnings
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class StyleLockMissingError(RuntimeError):
    """Raised when UI generation runs without an explicit `.unigov/ui_style_lock.json`."""


class StyleSchemaMismatchError(ValueError):
    """Raised when `.unigov/ui_style_lock.json` schema_version is incompatible."""


class StylePackId(StrEnum):
    BENTO_GRID = "pack_bento_grid"
    TACTILE_25D = "pack_tactile_25d"
    LIQUID_GLASS = "pack_liquid_glass"
    MINIMAL_EDITORIAL = "pack_minimal_editorial"
    NEO_BRUTALIST = "pack_neo_brutalist"
    M3_EXPRESSIVE = "pack_m3_expressive"


class TerritoryId(StrEnum):
    T1_WARM_EDITORIAL = "T1_WARM_EDITORIAL"
    T2_NATURAL_ENTERPRISE = "T2_NATURAL_ENTERPRISE"
    T3_SOFT_MODERN = "T3_SOFT_MODERN"
    T4_PRECISION_CONTRAST = "T4_PRECISION_CONTRAST"


STYLE_PACK_CATALOG: Dict[str, Dict[str, Any]] = {
    StylePackId.BENTO_GRID.value: {
        "label": "Bento Grid",
        "tradeoff": "Clean Apple/OriginOS modular cards with G2 squircles; collapses to 1 column under 360dp.",
        "elevation_mode": "flat_tonal",
        "card_radius_dp": 20,
        "border_width_dp": 1,
        "blur_dp": 0,
        "shadow_offset_dp": 0,
        "spring_stiffness": 420.0,
        "spring_damping": 0.82,
        "default_composition": "bento_grid",
    },
    StylePackId.TACTILE_25D.value: {
        "label": "Neumorphism / Tactile 2.5D",
        "tradeoff": "Soft raised 2.5D tiles great for POS touch; enforces >=3:1 outline guard against bright-sunlight washout.",
        "elevation_mode": "dual_soft_bevel",
        "card_radius_dp": 14,
        "border_width_dp": 1,
        "blur_dp": 0,
        "shadow_offset_dp": 2,
        "spring_stiffness": 600.0,
        "spring_damping": 0.85,
        "default_composition": "pos_split",
    },
    StylePackId.LIQUID_GLASS.value: {
        "label": "Liquid Glass / Glassmorphism",
        "tradeoff": "Translucent frosted floating chrome; blur locked to L3 chrome only with opaque Reduce-Transparency fallback.",
        "elevation_mode": "controlled_glass_blur",
        "card_radius_dp": 24,
        "border_width_dp": 1,
        "blur_dp": 24,
        "shadow_offset_dp": 0,
        "spring_stiffness": 320.0,
        "spring_damping": 0.78,
        "default_composition": "bento_grid",
    },
    StylePackId.MINIMAL_EDITORIAL.value: {
        "label": "Minimal Editorial",
        "tradeoff": "Crisp Square/Stripe POS clarity with flat surfaces and hairline dividers; zero blur overhead.",
        "elevation_mode": "hairline_border",
        "card_radius_dp": 12,
        "border_width_dp": 1,
        "blur_dp": 0,
        "shadow_offset_dp": 0,
        "spring_stiffness": 500.0,
        "spring_damping": 0.90,
        "default_composition": "single_column",
    },
    StylePackId.NEO_BRUTALIST.value: {
        "label": "Neo-Brutalism",
        "tradeoff": "High-contrast bold borders and zero-blur offset shadows; ideal for bold consumer brands, less suited for clinical forms.",
        "elevation_mode": "hard_offset_border",
        "card_radius_dp": 4,
        "border_width_dp": 2,
        "blur_dp": 0,
        "shadow_offset_dp": 4,
        "spring_stiffness": 900.0,
        "spring_damping": 1.0,
        "default_composition": "bento_grid",
    },
    StylePackId.M3_EXPRESSIVE.value: {
        "label": "Material 3 Expressive",
        "tradeoff": "Google M3 tonal container depth with dynamic springs; balanced default across Android phones and tablets.",
        "elevation_mode": "tonal_container",
        "card_radius_dp": 16,
        "border_width_dp": 0,
        "blur_dp": 0,
        "shadow_offset_dp": 0,
        "spring_stiffness": 500.0,
        "spring_damping": 0.82,
        "default_composition": "master_detail",
    },
}


class ProjectStyleContract(BaseModel):
    """Locked per-project UI style contract stored at `.unigov/ui_style_lock.json`."""

    schema_version: str = "2.0"
    project_name: str
    environment: Literal["bright_showroom", "indoor_office", "low_light"] = "bright_showroom"
    operator_speed: Literal["pos_rapid", "erp_audit", "brand_portal"] = "pos_rapid"
    density: Literal["spacious", "balanced", "compact", "high_density"] = "balanced"
    numeric_precision: Literal["financial_tabular", "standard"] = "financial_tabular"
    style_pack_id: StylePackId = StylePackId.BENTO_GRID
    territory_id: TerritoryId = TerritoryId.T1_WARM_EDITORIAL
    brand_seed: Optional[str] = Field(default=None, description="Optional #RRGGBB brand accent override")
    composition_mode: Literal["bento_grid", "pos_split", "master_detail", "single_column", "dense_table"] = "bento_grid"
    a11y_floor: Literal["aa_48dp", "aaa_52dp", "budget_no_blur"] = "aa_48dp"
    archetype: str = "WARM_EDITORIAL"
    locked_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def get_style_interview_questions() -> List[Dict[str, Any]]:
    """Return the mandatory 6-question Style Interview with explicit UX/showroom tradeoffs."""
    return [
        {
            "id": "environment",
            "question": "Where will this app mainly be used?",
            "options": [
                {"value": "bright_showroom", "label": "Bright Showroom / Sunlight", "tradeoff": "High-luminance canvas + >=3:1 borders prevent glare washout."},
                {"value": "indoor_office", "label": "Indoor Office / Clinic", "tradeoff": "Balanced tonal depth works cleanly in both light and dark modes."},
                {"value": "low_light", "label": "Low-Light / Night Ops", "tradeoff": "Dark charcoal canvas prevents OLED halation."},
            ],
        },
        {
            "id": "operator_speed",
            "question": "What matters more: rapid counter billing speed or visual storytelling?",
            "options": [
                {"value": "pos_rapid", "label": "Rapid POS Billing", "tradeoff": "56dp thumb targets + <=100ms feedback; skips heavy animations."},
                {"value": "erp_audit", "label": "Data & Ledger Audit", "tradeoff": "Tabular alignment and dense scannable rows."},
                {"value": "brand_portal", "label": "Brand & Discovery Portal", "tradeoff": "Expressive hero cards and fluid spring transitions."},
            ],
        },
        {
            "id": "density",
            "question": "Preferred screen density?",
            "options": [
                {"value": "spacious", "label": "Spacious", "tradeoff": "Extra breathing room, fewer items per viewport."},
                {"value": "balanced", "label": "Balanced", "tradeoff": "12dp gaps, optimal for phones and tablets."},
                {"value": "compact", "label": "Compact", "tradeoff": "More visible rows while preserving 48dp hit targets."},
            ],
        },
        {
            "id": "numeric_precision",
            "question": "Is this app heavy on prices, paise, IMEI, or serial numbers?",
            "options": [
                {"value": "financial_tabular", "label": "Yes (Currency / IMEI / Ledger)", "tradeoff": "Enforces tabular numerals (tnum) and zero float math."},
                {"value": "standard", "label": "Standard Text & Media", "tradeoff": "Standard editorial/UI typography."},
            ],
        },
        {
            "id": "style_pack_id",
            "question": "Choose your Visual Style Pack:",
            "options": [
                {"value": k, "label": v["label"], "tradeoff": v["tradeoff"]}
                for k, v in STYLE_PACK_CATALOG.items()
            ],
        },
        {
            "id": "a11y_floor",
            "question": "Accessibility & hardware constraint floor?",
            "options": [
                {"value": "aa_48dp", "label": "Standard WCAG AA (4.5:1, 48dp)", "tradeoff": "Full visual effects within 120fps budget."},
                {"value": "aaa_52dp", "label": "High-Trust AAA (7:1, 52dp+)", "tradeoff": "Maximum contrast and extra-large hit targets."},
                {"value": "budget_no_blur", "label": "Budget Android / No Blur", "tradeoff": "Disables RenderEffect blur and forces solid opaque surfaces."},
            ],
        },
    ]


def validate_style_schema_compatibility(
    contract: ProjectStyleContract,
    *,
    expected_major: str = "2",
) -> None:
    """Fail closed if `.unigov/ui_style_lock.json` schema_version major mismatches uniui-tokens."""
    major = contract.schema_version.split(".", 1)[0].strip()
    if major != expected_major:
        raise StyleSchemaMismatchError(
            f"Style lock schema_version '{contract.schema_version}' is incompatible with major '{expected_major}'."
        )
    if contract.brand_seed is not None and not _HEX_COLOR_RE.fullmatch(contract.brand_seed.strip()):
        raise ValueError(f"Invalid brand_seed hex color '{contract.brand_seed}' (expected #RRGGBB)")


def style_lock_path(repo_root: Path) -> Path:
    return Path(repo_root).resolve() / ".unigov" / "ui_style_lock.json"


def load_style_lock(
    repo_root: Path,
    *,
    require: bool = True,
) -> Optional[ProjectStyleContract]:
    """Load `.unigov/ui_style_lock.json`; fail closed with StyleLockMissingError when required."""
    lock_file = style_lock_path(repo_root)
    if not lock_file.exists():
        if require:
            raise StyleLockMissingError(
                f"Missing '{lock_file}'. Run `uniforge ui style-init` to choose a Style Pack before generating UI."
            )
        return None
    raw = json.loads(lock_file.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and str(raw.get("schema_version", "")).startswith("1."):
        warnings.warn(
            f"Auto-upgrading legacy style lock schema_version '{raw['schema_version']}' -> '2.0' in memory.",
            UserWarning,
            stacklevel=2,
        )
        raw = {
            **raw,
            "schema_version": "2.0",
            "territory_id": raw.get("territory_id") or TerritoryId.T1_WARM_EDITORIAL.value,
        }
    contract = ProjectStyleContract.model_validate(raw)
    validate_style_schema_compatibility(contract)
    return contract


def mark_qa_proof_stale(repo_root: Path, *, reason: str) -> Path:
    """Invalidate `.unigov/ui_qa_proof.json` whenever style lock changes until Gates 1-5 re-run."""
    proof_path = Path(repo_root).resolve() / ".unigov" / "ui_qa_proof.json"
    proof_path.parent.mkdir(parents=True, exist_ok=True)
    payload: Dict[str, Any] = {}
    if proof_path.exists():
        try:
            payload = json.loads(proof_path.read_text(encoding="utf-8"))
        except ValueError:
            payload = {}
    payload["status"] = "STALE"
    payload["stale_reason"] = reason
    payload["invalidated_at"] = datetime.now(timezone.utc).isoformat()
    proof_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return proof_path


def save_style_lock(
    repo_root: Path,
    contract: ProjectStyleContract,
    *,
    invalidate_qa: bool = True,
) -> Path:
    """Validate and persist `.unigov/ui_style_lock.json`."""
    validate_style_schema_compatibility(contract)
    lock_file = style_lock_path(repo_root)
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock_file.write_text(contract.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if invalidate_qa:
        mark_qa_proof_stale(repo_root, reason=f"Style pack set to {contract.style_pack_id.value}")
    return lock_file
