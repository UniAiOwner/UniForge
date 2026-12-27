"""Isolate UNICORTEX_HOME per test so host ~/.unicortex/uniexec audit state is never mutated."""

from __future__ import annotations

from pathlib import Path

import pytest

from ui_designer.design_intelligence.style_gate import (
    ProjectStyleContract,
    StylePackId,
    save_style_lock,
)


@pytest.fixture(autouse=True)
def _isolate_unicortex_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNICORTEX_HOME", str(tmp_path / ".unicortex"))


@pytest.fixture
def style_lock_fixture(tmp_path: Path) -> tuple[Path, ProjectStyleContract]:
    """Create a valid `.unigov/ui_style_lock.json` in `tmp_path` for strict style-gate tests."""
    contract = ProjectStyleContract(
        project_name="UniRetailTest",
        style_pack_id=StylePackId.TACTILE_25D,
        brand_seed="#EA580C",
        operator_speed="pos_rapid",
        numeric_precision="financial_tabular",
    )
    save_style_lock(tmp_path, contract, invalidate_qa=False)
    return tmp_path, contract
