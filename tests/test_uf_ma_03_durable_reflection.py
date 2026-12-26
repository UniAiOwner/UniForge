"""UF-MA-03: Durable Reflection Persistence tests (restart, dedup, concurrency, corrupt recovery, WP-1 integration)."""

from __future__ import annotations

import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from unigov.reflexive_learner import (
    REFLEXIVE_SCHEMA_VERSION,
    ErrorCategory,
    ErrorEpisode,
    ReflexiveLearner,
)
from uniskill.learning_lifecycle import LearningProposalLedger


def test_ma03_persistent_dedup_and_restart_recovery(tmp_path: Path) -> None:
    storage = tmp_path / "rl_store"
    rl1 = ReflexiveLearner(storage_dir=storage)

    ep1 = rl1.record_failure(ErrorCategory.SYNTAX_ERROR, "src/a.py", "Missing colon in function def")
    # Identical observation -> deduplicated
    ep1_dup = rl1.record_failure(ErrorCategory.SYNTAX_ERROR, "src/a.py", "Missing colon in function def")
    assert ep1_dup.episode_id == ep1.episode_id
    assert len(rl1.episodes) == 1

    # Different file_path, same signature -> distinct episode persisted
    ep2 = rl1.record_failure(ErrorCategory.SYNTAX_ERROR, "src/b.py", "Missing colon in function def")
    assert ep2.episode_id != ep1.episode_id
    assert ep2.error_signature == ep1.error_signature
    assert len(rl1.episodes) == 2

    # Verify SQLite WAL mode
    conn = sqlite3.connect(rl1.db_path)
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    conn.close()
    assert str(mode).lower() == "wal"

    # Restart simulation: brand-new ReflexiveLearner instance
    rl2 = ReflexiveLearner(storage_dir=storage)
    assert [e.episode_id for e in rl2.episodes] == [ep1.episode_id, ep2.episode_id]

    # Cross-restart duplicate still deduplicates
    ep1_after_restart = rl2.record_failure(ErrorCategory.SYNTAX_ERROR, "src/a.py", "Missing colon in function def")
    assert ep1_after_restart.episode_id == ep1.episode_id
    assert len(rl2.episodes) == 2

    rules = rl2.cluster_and_synthesize_rules(recurrence_threshold=2)
    assert len(rules) == 1
    assert rules[0].frequency_count == 2
    assert rules[0].status == "PENDING_APPROVAL"


def test_ma03_concurrent_distinct_and_duplicate_submissions(tmp_path: Path) -> None:
    storage = tmp_path / "rl_conc"
    # Pre-initialize schema once
    _ = ReflexiveLearner(storage_dir=storage)

    n_workers = 8
    barrier = threading.Barrier(n_workers)

    def _worker(idx: int) -> ErrorEpisode:
        learner = ReflexiveLearner(storage_dir=storage)
        barrier.wait(timeout=5)
        # Half submit identical duplicate; half submit distinct files
        fpath = "src/shared.py" if idx % 2 == 0 else f"src/file_{idx}.py"
        return learner.record_failure(ErrorCategory.TYPE_ERROR, fpath, "Incompatible type Int vs Long")

    with ThreadPoolExecutor(max_workers=n_workers) as pool:
        results = list(pool.map(_worker, range(n_workers)))

    assert len(results) == n_workers
    rl_check = ReflexiveLearner(storage_dir=storage)
    # 1 shared + 4 distinct (idx=1,3,5,7) = 5 unique episodes
    assert len(rl_check.episodes) == 5


def test_ma03_corrupt_record_resilience_preserves_healthy_episodes(tmp_path: Path) -> None:
    storage = tmp_path / "rl_corrupt"
    rl1 = ReflexiveLearner(storage_dir=storage)
    healthy = rl1.record_failure(ErrorCategory.MISSING_IMPORT, "src/ok.py", "No module named foo")

    # Inject corrupt JSON row and unsupported schema_version row directly into SQLite
    conn = sqlite3.connect(rl1.db_path)
    conn.execute(
        "INSERT INTO reflexive_episodes (episode_id, content_hash, schema_version, payload_json, occurred_at) "
        "VALUES ('ep-bad-json', 'hash-bad-json', ?, '{not valid json', '2026-12-12T00:00:00Z')",
        (REFLEXIVE_SCHEMA_VERSION,),
    )
    conn.execute(
        "INSERT INTO reflexive_episodes (episode_id, content_hash, schema_version, payload_json, occurred_at) "
        "VALUES ('ep-bad-ver', 'hash-bad-ver', 99, '{\"episode_id\": \"ep-bad-ver\"}', '2026-12-12T00:00:00Z')"
    )
    conn.commit()
    conn.close()

    rl2 = ReflexiveLearner(storage_dir=storage)
    assert [e.episode_id for e in rl2.episodes] == [healthy.episode_id]
    assert len(rl2.recovery_errors) == 2
    reasons = {r["error_reason"].split(":")[0] for r in rl2.recovery_errors}
    assert reasons == {"CORRUPT_EPISODE_PAYLOAD", "UNSUPPORTED_SCHEMA_VERSION"}

    conn = sqlite3.connect(rl2.db_path)
    logged = conn.execute("SELECT COUNT(*) FROM reflexive_recovery_log").fetchone()[0]
    conn.close()
    assert logged == 2


def test_ma03_restart_to_wp1_proposal_integration_remains_proposal_only(tmp_path: Path) -> None:
    storage = tmp_path / "rl_wp1"
    canon = tmp_path / "canon"
    lessons = canon / "demo-skill" / "references" / "LESSONS_LEARNED.md"
    lessons.parent.mkdir(parents=True)
    lessons.write_text("# Baseline\n", encoding="utf-8")
    state_db = tmp_path / "state.db"

    rl1 = ReflexiveLearner(storage_dir=storage)
    rl1.record_failure(ErrorCategory.TEST_ASSERTION_FAILURE, "t1.py", "Expected 100 paise got float")
    rl2 = ReflexiveLearner(storage_dir=storage)
    rl2.record_failure(ErrorCategory.TEST_ASSERTION_FAILURE, "t2.py", "Expected 100 paise got float")

    submitted = rl2.propose_skill_lessons(
        skill_id="demo-skill",
        state_db_path=state_db,
        canonical_root=canon,
        recurrence_threshold=2,
    )
    assert len(submitted) == 1
    assert submitted[0]["promoted"] is False
    assert submitted[0]["status"] == "CLASSIFIED"
    assert lessons.read_text(encoding="utf-8") == "# Baseline\n"

    ledger = LearningProposalLedger(state_db)
    assert ledger.get_proposal(submitted[0]["proposal_id"]) is not None
