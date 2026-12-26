"""Wave 2 Invariant Tests: `unimemory.episodic` & `unimemory.working`."""

from __future__ import annotations

from pathlib import Path

from unimemory.db import init_db
from unimemory.episodic import EpisodicMemoryManager
from unimemory.working import WorkingMemoryManager


def test_working_memory_set_get_list_and_prune(tmp_path: Path) -> None:
    conn = init_db(tmp_path / "working.db")
    try:
        wm = WorkingMemoryManager(db_conn=conn)
        wm.set("active_task", {"id": "T-1"}, project_scope="UniForge", ttl_hours=2)
        item = wm.get("active_task", project_scope="UniForge")
        assert item is not None
        assert '"T-1"' in item.value_json

        active = wm.list_active(project_scope="UniForge")
        assert len(active) == 1
        assert wm.prune_expired() == 0
    finally:
        conn.close()


def test_episodic_memory_failure_signature_and_countermeasures(tmp_path: Path) -> None:
    conn = init_db(tmp_path / "episodic.db")
    try:
        em = EpisodicMemoryManager(db_conn=conn)
        sig1 = em.compute_failure_signature("UniForge", "Run tests", ["KeyError: rel_path"])
        sig2 = em.compute_failure_signature("UniForge", "Run tests", ["KeyError: rel_path"])
        assert sig1 == sig2

        entry = em.record_episode(
            project="UniForge",
            goal="Verify evolve awareness",
            steps_taken=["run awareness"],
            errors_encountered=["KeyError: rel_path"],
            root_cause_lesson="Use path key from dissect_file_anatomy",
            status="FAILED",
        )
        assert entry.episode_id.startswith("ep_")
        score = em.record_countermeasure_outcome(entry.episode_id, effective=True)
        assert score > 0.0
        recent = em.list_recent(project="UniForge", limit=5)
        assert len(recent) == 1
    finally:
        conn.close()
