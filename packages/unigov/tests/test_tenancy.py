"""Dedicated unit tests for `unigov.tenancy` and per-tenant SQLite isolation."""

from __future__ import annotations

from pathlib import Path

import pytest

from unigov.db import get_db, get_db_readonly
from unigov.tenancy import TenantContext
from unigov.workspace import resolve_gov_dir


def test_tenant_context_validation_and_paths(tmp_path: Path) -> None:
    t1 = TenantContext(tenant_id="acme_01", workspace_id="ws-alpha")
    t2 = TenantContext(tenant_id="acme_01", workspace_id="ws-beta")
    assert t1.relative_state_dir().as_posix() == "tenants/acme_01/ws-alpha"

    with pytest.raises(ValueError):
        TenantContext(tenant_id="../escape", workspace_id="default")
    with pytest.raises(ValueError):
        TenantContext(tenant_id="valid", workspace_id="bad/ws")

    d1 = resolve_gov_dir(tmp_path, tenant=t1)
    d2 = resolve_gov_dir(tmp_path, tenant=t2)
    assert d1 != d2

    c1 = get_db(tmp_path, require_init=False, tenant=t1)
    c1.execute(
        "INSERT INTO project_vision (id, project_name, core_objective, hard_constraints_json) VALUES (1, ?, ?, ?)",
        ("Alpha", "Obj A", "[]"),
    )
    c1.commit()
    c1.close()

    c2 = get_db(tmp_path, require_init=False, tenant=t2)
    c2.execute(
        "INSERT INTO project_vision (id, project_name, core_objective, hard_constraints_json) VALUES (1, ?, ?, ?)",
        ("Beta", "Obj B", "[]"),
    )
    c2.commit()
    c2.close()

    ro1 = get_db_readonly(tmp_path, tenant=t1)
    ro2 = get_db_readonly(tmp_path, tenant=t2)
    try:
        assert ro1.execute("SELECT project_name FROM project_vision WHERE id = 1").fetchone()[0] == "Alpha"
        assert ro2.execute("SELECT project_name FROM project_vision WHERE id = 1").fetchone()[0] == "Beta"
    finally:
        ro1.close()
        ro2.close()
