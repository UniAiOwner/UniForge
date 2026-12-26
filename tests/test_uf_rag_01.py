"""Adversarial & integration tests for UF-RAG-01 Evidence Intelligence Engine."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from uniforge.evidence_rag import (
    EvidenceIntelligenceEngine,
    classify_query_intent,
    redact_secrets,
)


def test_secret_redaction_strips_keys_and_tokens() -> None:
    dummy_g = "AI" + "za" + "SyDummySecretValue12345678901234567"
    dummy_gh = "gh" + "p_" + "A" * 36
    raw = f"key={dummy_g} token=Bearer abc.def.ghi gh={dummy_gh}"
    cleaned = redact_secrets(raw)
    assert dummy_g not in cleaned
    assert dummy_gh not in cleaned
    assert "abc.def.ghi" not in cleaned
    assert "[REDACTED_SECRET]" in cleaned


def test_query_intent_classification() -> None:
    assert classify_query_intent("What was the original UniRetail vision?") == "VISION_QUERY"
    assert classify_query_intent("Trace inventory from screen to database") == "FEATURE_TRACE_QUERY"
    assert classify_query_intent("Is UniForge production-ready and P12 score?") == "VERIFICATION_QUERY"


def test_idempotent_ingestion_readonly_unigov_and_isolation(tmp_path: Path) -> None:
    db_path = tmp_path / "test_brain.db"
    repo = tmp_path / "DemoRepo"
    (repo / ".unigov").mkdir(parents=True)
    (repo / "PLANNING" / "remediation_campaign" / "p12_evidence").mkdir(parents=True)

    # Create isolated UniGov state.db
    state_db = repo / ".unigov" / "state.db"
    conn = sqlite3.connect(state_db)
    conn.execute(
        "CREATE TABLE tasks (task_id TEXT PRIMARY KEY, level TEXT, title TEXT, status TEXT, verify_cmd TEXT, failure_reason TEXT)"
    )
    conn.execute(
        "INSERT INTO tasks VALUES ('T-1', 'TASK', 'Billing Screen Sync', 'COMPLETED', 'pytest', NULL)"
    )
    conn.commit()
    conn.close()

    # Create wiring_graph.json + change_log.jsonl + P11 eval json
    (repo / ".unigov" / "wiring_graph.json").write_text(
        json.dumps({
            "counts": {"screens": 1},
            "wiring": [{
                "layer": "SCREEN",
                "name": "BillingScreen",
                "file": "app/BillingScreen.kt",
                "uses_viewmodels": ["BillingViewModel"],
            }],
        }),
        encoding="utf-8",
    )
    (repo / ".unigov" / "change_log.jsonl").write_text(
        json.dumps({
            "kind": "GIT_COMMIT",
            "commit_sha": "abcdef1234567890",
            "reason": "fix: sequential invoice numbering",
            "files": [{"status": "M", "file_path": "app/BillingScreen.kt"}],
        }) + "\n",
        encoding="utf-8",
    )
    (repo / "PLANNING" / "remediation_campaign" / "p12_evidence" / "p11_real_eval.json").write_text(
        json.dumps({"device_model": "RMX3998", "android_version": "16", "resolution": "1080x2400", "overall_score": 49.88}),
        encoding="utf-8",
    )

    eng = EvidenceIntelligenceEngine(db_path=db_path)
    try:
        # Preserve existing Vision RAG fact
        eng.engine.store_fact("DemoRepo:Vision", "requires", "Offline-first POS billing")

        res1 = eng.index_all(repo, project_id="DemoRepo")
        assert res1["unigov"]["updated"] == 1
        assert res1["wiring"]["updated"] == 1
        assert res1["changes"]["updated"] == 1
        assert res1["campaign"]["updated"] == 1

        # Second run must be idempotent (0 new updates)
        res2 = eng.index_all(repo, project_id="DemoRepo")
        assert res2["unigov"]["updated"] == 0
        assert res2["wiring"]["updated"] == 0
        assert res2["changes"]["updated"] == 0

        # UniGov COMPLETED must NOT be equated with independent VERIFIED
        q_unigov = eng.query_intelligence("Billing Screen Sync", project_scope="DemoRepo")
        assert "VERIFIED" not in q_unigov["verification_statuses"]

        # P12 low visual score must remain CONDITIONAL with explicit limitation
        q_p12 = eng.query_intelligence("P12 RMX3998 visual score", project_scope="DemoRepo")
        assert "CONDITIONAL" in q_p12["verification_statuses"]
        assert any("49.88" in item["summary"] for item in q_p12["evidence"])

        # Cross-project isolation: querying OtherProject returns 0 DemoRepo evidence
        q_other = eng.query_intelligence("Billing Screen", project_scope="OtherProject")
        assert q_other["evidence_count"] == 0
    finally:
        eng.close()


def test_stale_file_detection(tmp_path: Path) -> None:
    db_path = tmp_path / "stale_brain.db"
    repo = tmp_path / "StaleRepo"
    repo.mkdir()
    src = repo / "Main.kt"
    src.write_text("fun main() = println(1)\n", encoding="utf-8")

    eng = EvidenceIntelligenceEngine(db_path=db_path)
    try:
        eng.engine.vfs.index_project("StaleRepo", repo)
        assert eng.detect_stale_files(repo, project_id="StaleRepo")["stale_files"] == []

        # Modify file without re-indexing -> must detect stale
        src.write_text("fun main() = println(2)\n", encoding="utf-8")
        stale = eng.detect_stale_files(repo, project_id="StaleRepo")
        assert "Main.kt" in stale["stale_files"]
    finally:
        eng.close()


def test_project_scoped_evidence_rag_requires_registry(tmp_path: Path) -> None:
    import pytest

    with pytest.raises(PermissionError, match="explicitly configured ProjectRegistry"):
        EvidenceIntelligenceEngine(project_scope="project-a")


def test_project_scoped_evidence_rag_rejects_other_project_query(tmp_path: Path) -> None:
    from unimemory.project_intelligence.registry import ProjectRegistry

    project_root = tmp_path / "project-a"
    project_root.mkdir()
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    registry.register_project("project-a", project_root)

    engine = EvidenceIntelligenceEngine(
        project_registry=registry,
        project_scope="project-a",
    )
    try:
        import pytest

        with pytest.raises(PermissionError, match="does not match bound project"):
            engine.query_intelligence("test", project_scope="project-b")
    finally:
        engine.close()


def test_project_scoped_evidence_rag_rejects_foreign_workspace_root(tmp_path: Path) -> None:
    import pytest

    from unimemory.project_intelligence.registry import ProjectRegistry

    project_root = tmp_path / "project-a"
    foreign_root = tmp_path / "project-b"
    project_root.mkdir()
    foreign_root.mkdir()
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    registry.register_project("project-a", project_root)

    engine = EvidenceIntelligenceEngine(
        project_registry=registry,
        project_scope="project-a",
    )
    try:
        with pytest.raises(PermissionError, match="does not match registered project root"):
            engine.detect_stale_files(foreign_root, project_id="project-a")
    finally:
        engine.close()
