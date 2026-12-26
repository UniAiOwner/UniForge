"""
Phase 1 Integrity & Security Adversarial Tests (UM2-09)
=======================================================
"""

import os
import sqlite3
from pathlib import Path

import pytest
from unimemory.beacon import BeaconManager
from unimemory.codebase_vfs import CodebaseVFSManager
from unimemory.db import (
    ConnectionMode,
    db_transaction,
    get_db_connection,
    get_schema_version,
    init_db,
    run_integrity_diagnostics,
    run_migrations,
)
from unimemory.exceptions import DatabasePermissionError


def test_db_no_silent_readonly_fallback(tmp_path: Path):
    db_file = tmp_path / "locked_ro.db"
    conn = init_db(db_file)
    conn.close()

    os.chmod(db_file, 0o444)
    try:
        # Opening READ_WRITE on a chmod 0444 file must fail on write/pragma or query_only check, never silently downgrade
        # Note: if running as root, chmod 0444 may still be writable; guard accordingly
        if os.geteuid() != 0:
            with pytest.raises(DatabasePermissionError):
                c = get_db_connection(db_file, mode=ConnectionMode.READ_WRITE)
                c.execute("CREATE TABLE should_fail (x INT)")
                c.close()
    finally:
        os.chmod(db_file, 0o644)


def test_db_explicit_readonly_and_missing_target(tmp_path: Path):
    missing = tmp_path / "does_not_exist.db"
    with pytest.raises(DatabasePermissionError):
        get_db_connection(missing, mode=ConnectionMode.READ_ONLY)

    real_db = tmp_path / "real.db"
    init_db(real_db).close()

    ro_conn = get_db_connection(real_db, mode=ConnectionMode.READ_ONLY)
    try:
        assert ro_conn.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] >= 2
        with pytest.raises(sqlite3.OperationalError):
            ro_conn.execute("INSERT INTO working_context (key, value_json) VALUES ('k', '{}')")
    finally:
        ro_conn.close()


def test_db_migrations_idempotency_and_transaction_rollback(tmp_path: Path):
    db_file = tmp_path / "mig.db"
    conn = init_db(db_file)
    try:
        v1 = get_schema_version(conn)
        assert v1 >= 2
        assert run_migrations(conn) == []
        diag = run_integrity_diagnostics(conn)
        assert diag["integrity_ok"] is True
        assert diag["fts_present"] is True

        with pytest.raises(RuntimeError), db_transaction(conn):
            conn.execute(
                "INSERT INTO working_context (key, value_json) VALUES ('tx_test', '{\"a\":1}')"
            )
            raise RuntimeError("boom")

        row = conn.execute("SELECT * FROM working_context WHERE key='tx_test'").fetchone()
        assert row is None
    finally:
        conn.close()


def test_vfs_truncated_scan_never_prunes_existing_symbols(tmp_path: Path):
    db_file = tmp_path / "vfs.db"
    init_db(db_file).close()
    conn = get_db_connection(db_file, mode=ConnectionMode.READ_WRITE)

    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "a.py").write_text("def func_a():\n    return 1\n", encoding="utf-8")
    (repo / "b.py").write_text("def func_b():\n    return 2\n", encoding="utf-8")
    (repo / "c.py").write_text("def func_c():\n    return 3\n", encoding="utf-8")

    vfs = CodebaseVFSManager(db_conn=conn)
    full_res = vfs.index_project("demo", repo, max_files=100)
    assert full_res["truncated"] is False
    assert full_res["files_scanned"] == 3

    # Truncated scan with max_files=1 must NOT prune b.py or c.py
    trunc_res = vfs.index_project("demo", repo, max_files=1)
    assert trunc_res["truncated"] is True
    assert trunc_res["pruned_files"] == 0
    conn.close()

    conn = get_db_connection(db_file, mode=ConnectionMode.READ_ONLY)
    try:
        names = {
            r["symbol_name"]
            for r in conn.execute("SELECT symbol_name FROM codebase_symbols_vfs WHERE project='demo'").fetchall()
        }
        assert {"func_a", "func_b", "func_c"}.issubset(names)
    finally:
        conn.close()


def test_beacon_canonical_confinement_symlink_and_strict_fail_closed(tmp_path: Path):
    db_file = tmp_path / "beacon.db"
    conn = init_db(db_file)
    bm = BeaconManager(db_conn=conn)

    # Strict mode with no active beacon must fail closed
    strict_res = bm.check_drift(target_path="src/app.py", strict_mode=True)
    assert strict_res.allowed is False
    assert strict_res.reason_code == "NO_ACTIVE_BEACON_STRICT_DENY"

    # Set active beacon scoped to packages/unimemory/**
    bm.set_active_beacon(
        mission_name="UniMemory Hardening",
        parent_goal="Phase 1 security",
        active_milestone="Beacon confinement",
        in_scope_paths=["packages/unimemory/**"],
        forbidden_domains=["billing"],
    )

    ws = tmp_path / "ws"
    (ws / "packages" / "unimemory").mkdir(parents=True)
    (ws / "packages" / "unimemory" / "db.py").write_text("# ok", encoding="utf-8")
    outside = tmp_path / "secret.txt"
    outside.write_text("top-secret", encoding="utf-8")

    # Symlink inside scope pointing outside workspace_root must be blocked
    symlink_path = ws / "packages" / "unimemory" / "leak.py"
    symlink_path.symlink_to(outside)

    res_ok = bm.check_drift(target_path="packages/unimemory/db.py", workspace_root=ws, strict_mode=True)
    assert res_ok.allowed is True

    res_symlink = bm.check_drift(target_path="packages/unimemory/leak.py", workspace_root=ws, strict_mode=True)
    assert res_symlink.allowed is False
    assert res_symlink.reason_code == "SYMLINK_OR_PATH_ESCAPE"

    # Traversal .. inside workspace but outside scope, and escaping workspace root must both be blocked
    res_trav_scope = bm.check_drift(target_path="packages/unimemory/../../secret.txt", workspace_root=ws, strict_mode=True)
    assert res_trav_scope.allowed is False
    assert res_trav_scope.reason_code == "PATH_OUT_OF_SCOPE"

    res_trav_escape = bm.check_drift(target_path="packages/unimemory/../../../secret.txt", workspace_root=ws, strict_mode=True)
    assert res_trav_escape.allowed is False
    assert res_trav_escape.reason_code == "SYMLINK_OR_PATH_ESCAPE"

    # Substring bypass attempt without workspace_root must be blocked
    res_sub = bm.check_drift(target_path="evil/packages/unimemory/fake.py", strict_mode=True)
    assert res_sub.allowed is False
    assert res_sub.reason_code == "PATH_OUT_OF_SCOPE"


def test_engine_check_drift_fails_closed_by_default(tmp_path: Path, monkeypatch):
    from unimemory.engine import UniMemoryEngine

    monkeypatch.setenv("UNIMEMORY_ENV", "production")
    monkeypatch.delenv("UNIMEMORY_ALLOW_PERMISSIVE_BEACON", raising=False)
    with UniMemoryEngine(db_path=tmp_path / "eng_strict.db") as eng:
        res_default = eng.check_drift(target_path="src/any.py")
        assert res_default.allowed is False
        assert res_default.reason_code == "NO_ACTIVE_BEACON_STRICT_DENY"

        # --no-strict / strict_mode=False must be blocked in production
        res_prod_override = eng.check_drift(target_path="src/any.py", strict_mode=False)
        assert res_prod_override.allowed is False
        assert res_prod_override.reason_code == "PERMISSIVE_OVERRIDE_FORBIDDEN_IN_PROD"

        # Explicit development environment allows permissive override
        monkeypatch.setenv("UNIMEMORY_ENV", "development")
        res_permissive = eng.check_drift(target_path="src/any.py", strict_mode=False)
        assert res_permissive.allowed is True
        assert res_permissive.reason_code == "NO_ACTIVE_BEACON_DEV_OVERRIDE"
