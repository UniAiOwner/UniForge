"""
Phase 4 Reliability, Backup/Restore, Concurrency & Idempotent Migration Tests
===========================================================================
"""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from unimemory.db import backup_database, init_db, restore_database
from unimemory.engine import UniMemoryEngine
from unimemory.migrator import migrate_legacy_databases


def test_idempotent_legacy_migration_and_zero_confidence(tmp_path: Path):
    legacy_dir = tmp_path / "legacy"
    legacy_dir.mkdir()
    ucmf = legacy_dir / "ucmf_production.db"
    lconn = sqlite3.connect(str(ucmf))
    lconn.execute(
        "CREATE TABLE ucmf_facts (topic TEXT, domain TEXT, canonical_statement TEXT, confidence_score REAL, status TEXT)"
    )
    lconn.execute(
        "INSERT INTO ucmf_facts VALUES ('UniMemory', 'Core', 'Zero confidence must survive', 0.0, 'ACTIVE')"
    )
    lconn.commit()
    lconn.close()

    dest_conn = init_db(tmp_path / "unified.db")
    try:
        res1 = migrate_legacy_databases(legacy_dir=legacy_dir, dest_db=dest_conn)
        assert res1["migrated_facts"] == 1
        assert res1["errors"] == []

        row = dest_conn.execute("SELECT confidence FROM semantic_triplets LIMIT 1").fetchone()
        assert float(row["confidence"]) == 0.0

        # Re-run must be idempotent
        res2 = migrate_legacy_databases(legacy_dir=legacy_dir, dest_db=dest_conn)
        assert res2["migrated_facts"] == 0
        assert res2["skipped_duplicates"] == 1
    finally:
        dest_conn.close()


def test_sqlite_online_backup_and_verified_restore(tmp_path: Path):
    src_db = tmp_path / "live.db"
    with UniMemoryEngine(db_path=src_db) as eng:
        eng.store_fact("UniForge", "has", "UniMemory")

    bkp_db = tmp_path / "backup.db"
    bkp_res = backup_database(src_db, bkp_db)
    assert bkp_res["integrity_ok"] is True

    restored_db = tmp_path / "restored.db"
    rst_res = restore_database(bkp_db, restored_db)
    assert rst_res["integrity_ok"] is True

    with UniMemoryEngine(db_path=restored_db, read_only=True) as eng_ro:
        facts = eng_ro.semantic.query_facts("UniForge")
        assert any(f.object == "UniMemory" for f in facts)


def test_wal_concurrent_writers_no_lock_crash(tmp_path: Path):
    db_file = tmp_path / "wal_concurrent.db"
    init_db(db_file).close()

    def _worker(idx: int) -> int:
        with UniMemoryEngine(db_path=db_file) as eng:
            eng.working.set(f"key_{idx}", f"val_{idx}", project_scope=f"scope_{idx % 3}")
            eng.store_fact(f"Entity_{idx}", "rel", f"Target_{idx}")
        return idx

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_worker, range(16)))
    assert len(results) == 16

    with UniMemoryEngine(db_path=db_file, read_only=True) as eng_ro:
        doc = eng_ro.doctor()
        assert doc["is_healthy"] is True
        assert doc["active_semantic_facts_count"] == 16
