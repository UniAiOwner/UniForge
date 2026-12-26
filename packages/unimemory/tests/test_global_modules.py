"""Direct invariant tests for modular `global_schema`, `global_approvals`, and `global_sharing`."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from unimemory.project_intelligence.global_approvals import (
    GlobalApprovalsMixin,
    GlobalGovernanceError,
)
from unimemory.project_intelligence.global_intelligence import GlobalIntelligenceLayer
from unimemory.project_intelligence.global_schema import init_global_schema
from unimemory.project_intelligence.global_sharing import GlobalSharingMixin


def test_global_schema_approvals_and_sharing_modules(tmp_path: Path) -> None:
    db_file = tmp_path / "global.db"
    conn = sqlite3.connect(str(db_file))
    try:
        init_global_schema(conn)
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        assert "global_layer_meta" in tables
    finally:
        conn.close()

    assert issubclass(GlobalIntelligenceLayer, GlobalApprovalsMixin)
    assert issubclass(GlobalIntelligenceLayer, GlobalSharingMixin)
    assert issubclass(GlobalGovernanceError, PermissionError)
    scope = GlobalApprovalsMixin.aggregate_approval_scope("agg-1", "rev-1")
    assert scope["decision"] == "APPROVE"
