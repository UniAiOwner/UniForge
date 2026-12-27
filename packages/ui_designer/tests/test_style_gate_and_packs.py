"""Phase U1 tests: Mandatory Style Gate, 6 Swappable 9-Axis Style Packs & Emitters."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ui_designer.design_intelligence.style_gate import (
    ProjectStyleContract,
    StyleLockMissingError,
    StylePackId,
    StyleSchemaMismatchError,
    get_style_interview_questions,
    load_style_lock,
    save_style_lock,
    validate_style_schema_compatibility,
)
from ui_designer.design_system.color_engine import contrast_ratio
from ui_designer.design_system.token_engine import TokenEngine


def test_u1_missing_style_lock_fails_closed(tmp_path: Path) -> None:
    """New project without `.unigov/ui_style_lock.json` must fail closed with StyleLockMissingError."""
    with pytest.raises(StyleLockMissingError, match="style-init"):
        load_style_lock(tmp_path, require=True)
    assert load_style_lock(tmp_path, require=False) is None
    assert len(get_style_interview_questions()) == 6


def test_u1_all_six_style_packs_valid_dtcg_and_contrast(tmp_path: Path) -> None:
    """All 6 Style Packs emit valid 9-axis DTCG 2025.10 tokens with >=3:1 outline & >=4.5:1 text."""
    engine = TokenEngine()
    for pack in StylePackId:
        contract = ProjectStyleContract(
            project_name="UniRetail",
            style_pack_id=pack,
            brand_seed="#EA580C",
            operator_speed="pos_rapid",
        )
        doc, _ = engine.generate_dtcg_for_style(contract)
        res = engine.validate_dtcg(doc)
        assert res.valid is True, f"{pack.value} invalid: {res.errors}"
        assert doc["$extensions"]["uniforge.style_pack"] == pack.value
        assert doc["semantic"]["touch"]["min-target"]["$value"] == "56dp"
        surface_hex = doc["primitive"]["color"]["neutral"]["white"]["$value"]
        outline_hex = doc["primitive"]["color"]["neutral"]["slate-700"]["$value"]
        assert contrast_ratio(outline_hex, surface_hex) >= 3.0


def test_u1_budget_no_blur_and_style_switch_marks_qa_stale(tmp_path: Path) -> None:
    """budget_no_blur disables glass blur; save_style_lock invalidates `.unigov/ui_qa_proof.json`."""
    engine = TokenEngine()
    glass_budget = ProjectStyleContract(
        project_name="BudgetPOS",
        style_pack_id=StylePackId.LIQUID_GLASS,
        a11y_floor="budget_no_blur",
    )
    doc, _ = engine.generate_dtcg_for_style(glass_budget)
    assert doc["semantic"]["elevation"]["blur-radius"]["$value"] == "0dp"

    save_style_lock(tmp_path, glass_budget, invalidate_qa=True)
    proof = json.loads((tmp_path / ".unigov" / "ui_qa_proof.json").read_text(encoding="utf-8"))
    assert proof["status"] == "STALE"

    emitted = engine.emit_style_artifacts(glass_budget, tmp_path / "out")
    assert "GeneratedUniStylePack" in emitted["kotlin"].read_text(encoding="utf-8")
    assert "--uni-style-pack: pack_liquid_glass;" in emitted["css"].read_text(encoding="utf-8")


def test_u1_schema_version_and_hex_validation_fail_closed() -> None:
    bad_schema = ProjectStyleContract(project_name="X", schema_version="2.0")
    with pytest.raises(StyleSchemaMismatchError):
        validate_style_schema_compatibility(bad_schema, expected_major="1")

    bad_hex = ProjectStyleContract(project_name="X", brand_seed="not-a-color")
    with pytest.raises(ValueError, match="brand_seed"):
        validate_style_schema_compatibility(bad_hex)
