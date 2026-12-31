"""Tests for Stage B UniMemory prompt sync, CLI registration, and handoff auto-recall."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import types
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from uniforge.cli import app
from uniforge.task_engine_runtime import prepare_antigravity_handoff
from uniforge.unimemory_prompt_sync import (
    default_global_memory_db,
    default_project_memory_db,
    recall_for_project,
    recall_two_tier,
    sync_fast_project_artifacts,
    sync_prompt_memory,
)


class _SqlitePromptMemoryStore:
    """SQLite FTS5-backed PromptMemoryStore test double matching UniMemory schema."""

    def __init__(self, db_path: Path | None = None) -> None:
        from unimemory.db import init_db

        self.db_path = Path(db_path) if db_path is not None else Path(":memory:")
        self.conn = init_db(self.db_path)
        self.transcript_calls = 0

    def ingest_transcript_lines(
        self, lines: list[str], *, project: str, source_path: str = ""
    ) -> dict[str, Any]:
        from unimemory.db import upsert_fts_entry

        self.transcript_calls += 1
        for idx, line in enumerate(lines):
            upsert_fts_entry(
                self.conn,
                doc_id=f"tx:{project}:{Path(source_path).name}:{idx}",
                tier_name="unimind_founder_prompt",
                entity_key=Path(source_path).name or "transcript",
                content_text=line,
                project=project,
            )
        self.conn.commit()
        return {"ingested": len(lines)}

    def upsert_entry(
        self,
        *,
        doc_id: str,
        tier_name: str,
        entity_key: str,
        content_text: str,
        project: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        from unimemory.db import upsert_fts_entry

        upsert_fts_entry(
            self.conn,
            doc_id=doc_id,
            tier_name=tier_name,
            entity_key=entity_key,
            content_text=content_text,
            project=project,
        )
        self.conn.commit()

    def recall_prompt_memory(
        self,
        query: str,
        *,
        role: str = "all",
        project: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        role_map = {
            "founder": "unimind_founder_prompt",
            "subagent": "unimind_subagent_prompt",
            "plan": "unimind_plan_node",
            "pivot": "unimind_rejected_pivot",
            "dna": "unimind_founder_dna",
        }
        tier_filter = role_map.get(role)
        tokens = [t.lower() for t in query.split() if len(t) >= 2]
        sql = "SELECT doc_id, tier_name, entity_key, content_text, project FROM memory_fts"
        params: list[Any] = []
        clauses: list[str] = []
        if tier_filter:
            clauses.append("tier_name = ?")
            params.append(tier_filter)
        if project:
            clauses.append("project = ?")
            params.append(project)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        rows = self.conn.execute(sql, params).fetchall()
        hits: list[dict[str, Any]] = []
        for doc_id, tier_name, entity_key, content_text, proj in rows:
            hay = f"{entity_key} {content_text}".lower()
            score = sum(1 for tok in tokens if tok in hay)
            if score > 0 or not tokens:
                hits.append(
                    {
                        "doc_id": doc_id,
                        "tier_name": tier_name,
                        "entity_key": entity_key,
                        "content_text": content_text,
                        "project": proj,
                        "score": float(score),
                    }
                )
        hits.sort(key=lambda item: item["score"], reverse=True)
        return hits[:limit]

    def close(self) -> None:
        self.conn.close()


@pytest.fixture()
def prompt_store_module(monkeypatch: pytest.MonkeyPatch):
    """Ensure unimemory.prompt_memory.PromptMemoryStore is available for Stage B tests."""
    try:
        import unimemory.prompt_memory as real_mod

        yield real_mod.PromptMemoryStore
        return
    except ImportError:
        pass

    fake_mod = types.ModuleType("unimemory.prompt_memory")
    fake_mod.PromptMemoryStore = _SqlitePromptMemoryStore
    monkeypatch.setitem(sys.modules, "unimemory.prompt_memory", fake_mod)
    yield _SqlitePromptMemoryStore


def _build_sample_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "SampleShopApp"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(repo), check=True)
    (repo / "README.md").write_text("# SampleShopApp\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=str(repo), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "feat: initial billing setup"], cwd=str(repo), check=True)

    # .unigov/state.db with one COMPLETED task
    unigov_dir = repo / ".unigov"
    unigov_dir.mkdir()
    sconn = sqlite3.connect(unigov_dir / "state.db")
    sconn.execute(
        """
        CREATE TABLE tasks (
            task_id TEXT PRIMARY KEY,
            level TEXT,
            title TEXT,
            description TEXT,
            layer TEXT,
            verify_cmd TEXT,
            target_files_json TEXT,
            status TEXT
        )
        """
    )
    sconn.execute(
        "INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "TASK-001",
            "TASK",
            "Implement billing invoice totals",
            "Use Long paise only",
            "domain",
            "pytest",
            "[]",
            "COMPLETED",
        ),
    )
    sconn.execute(
        "INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "TASK-002",
            "TASK",
            "Implement billing invoice UI",
            "Render Apple + M3 settings and invoice card",
            "ui",
            "pytest",
            "[]",
            "READY",
        ),
    )
    sconn.commit()
    sconn.close()

    # dev_logs.txt
    (repo / "dev_logs.txt").write_text(
        "## Date: 2026-12-31 — Billing Core\n- Implemented integer paise billing.\n",
        encoding="utf-8",
    )

    # PLANNING/ doc + unimemory_seed
    planning = repo / "PLANNING"
    planning.mkdir()
    (planning / "MASTER_PLAN.md").write_text(
        "# Master Plan\nApproved Apple M3 billing invoice architecture.\n",
        encoding="utf-8",
    )
    seed_dir = planning / "unimemory_seed"
    seed_dir.mkdir()
    (seed_dir / "founder_dna_and_pivots.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "founder_dna": [
                    {
                        "id": "FDNA-01",
                        "dna_type": "DESIGN_TASTE",
                        "canonical_english_key": "apple material 3 billing invoice ui",
                        "hinglish_signals": ["har cheej ka ek purpose ho"],
                        "severity": "CRITICAL",
                        "behavioral_rule": "Use Apple iOS clarity + Material 3 Expressive with zero clutter.",
                    }
                ],
                "rejected_pivots": [
                    {
                        "id": "PIVOT-01",
                        "project_scope": "SampleShopApp",
                        "canonical_english_key": "floating point currency billing invoice",
                        "hinglish_signals": ["float me paise mat rakho"],
                        "rejection_rationale": "Rejected floating-point currency; strictly use Long integer paise.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    (seed_dir / "subagent_archetypes.json").write_text(
        json.dumps(
            {
                "subagent_archetypes": [
                    {
                        "id": "ARCH-01",
                        "archetype_name": "Billing Invoice Verifier",
                        "recommended_type_name": "qa-testing",
                        "canonical_english_key": "billing invoice verifier",
                        "when_to_use": "Verify billing invoice rules",
                        "mandatory_guardrails": ["Strictly read-only"],
                        "template_skeleton": "Verify {{target}}",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    transcript = tmp_path / "transcript.jsonl"
    secret_tok = "AI" + "za" + ("A" * 35)
    gh_tok = "gh" + "p_" + ("B" * 36)
    transcript.write_text(
        json.dumps(
            {
                "role": "user",
                "text": (
                    f"Check /PROJECTS_MIGRATED/{repo.name}/ billing invoice with key "
                    f"{secret_tok} and Bearer my_secret_token_123 and {gh_tok}"
                ),
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return repo, transcript


def test_sync_prompt_memory_watermark_idempotency_and_redaction(
    tmp_path: Path, prompt_store_module: Any
) -> None:
    repo, transcript = _build_sample_repo(tmp_path)
    db_path = tmp_path / "brain_memory.db"

    first = sync_prompt_memory(repo, transcript_paths=[transcript], db_path=db_path)
    assert first["transcripts_processed"] == 1
    assert first["unigov_tasks_ingested"] == 1
    assert first["git_commits_ingested"] >= 1
    assert first["dev_logs_ingested"] >= 1
    assert first["planning_docs_ingested"] == 1
    assert first["seed_records_ingested"] == 3
    assert first["total_upserted"] >= 7

    # Repeat run with unchanged files must skip everything (0 re-parsed/upserted)
    second = sync_prompt_memory(repo, transcript_paths=[transcript], db_path=db_path)
    assert second["transcripts_processed"] == 0
    assert second["transcripts_skipped"] == 1
    assert second["total_upserted"] == 0
    assert second["sources_skipped"] >= 6

    # Verify secret redaction in stored FTS content
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT content_text FROM memory_fts").fetchall()
    conn.close()
    joined = "\n".join(r[0] for r in rows)
    assert "[REDACTED_SECRET]" in joined
    assert "my_secret_token_123" not in joined
    assert ("AI" + "za" + ("A" * 35)) not in joined
    assert ("gh" + "p_" + ("B" * 36)) not in joined


def test_seed_loading_and_recall_for_project(tmp_path: Path, prompt_store_module: Any) -> None:
    repo, transcript = _build_sample_repo(tmp_path)
    db_path = tmp_path / "brain_memory.db"
    sync_prompt_memory(repo, transcript_paths=[transcript], db_path=db_path)

    dna_hits = recall_for_project("apple billing invoice", role="dna", project=repo.name, db_path=db_path)
    assert len(dna_hits) >= 1
    assert any("Apple iOS clarity" in h["content_text"] for h in dna_hits)

    pivot_hits = recall_for_project("floating point billing", role="pivot", project=repo.name, db_path=db_path)
    assert len(pivot_hits) >= 1
    assert any("Long integer paise" in h["content_text"] for h in pivot_hits)

    arch_hits = recall_for_project("billing invoice verifier", role="subagent", project=repo.name, db_path=db_path)
    assert len(arch_hits) >= 1
    assert any("Billing Invoice Verifier" in h["content_text"] for h in arch_hits)


def test_cli_rag_memory_subcommands_registered_and_run(
    tmp_path: Path, prompt_store_module: Any
) -> None:
    runner = CliRunner()
    res_ingest_help = runner.invoke(app, ["rag", "ingest-memory", "--help"])
    assert res_ingest_help.exit_code == 0, res_ingest_help.output

    res_recall_help = runner.invoke(app, ["rag", "recall-memory", "--help"])
    assert res_recall_help.exit_code == 0, res_recall_help.output

    repo, transcript = _build_sample_repo(tmp_path)
    db_path = tmp_path / "cli_brain.db"

    res_ingest = runner.invoke(
        app,
        ["rag", "ingest-memory", str(repo), "--transcript", str(transcript), "--db-path", str(db_path), "--json"],
    )
    assert res_ingest.exit_code == 0, res_ingest.output
    ingest_data = json.loads(res_ingest.stdout)
    assert ingest_data["seed_records_ingested"] == 3

    res_recall = runner.invoke(
        app,
        [
            "rag",
            "recall-memory",
            "billing invoice",
            "--role",
            "pivot",
            "--project",
            repo.name,
            "--db-path",
            str(db_path),
            "--json",
        ],
    )
    assert res_recall.exit_code == 0, res_recall.output
    recall_data = json.loads(res_recall.stdout)
    assert len(recall_data) >= 1


def test_prepare_antigravity_handoff_auto_recalls_prompt_memory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, prompt_store_module: Any
) -> None:
    repo, transcript = _build_sample_repo(tmp_path)
    global_db_path = tmp_path / "handoff_global_brain.db"
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(global_db_path))

    # 1. Fail-safe when DBs have no entries yet
    def _conn_factory() -> sqlite3.Connection:
        c = sqlite3.connect(repo / ".unigov" / "state.db")
        c.row_factory = sqlite3.Row
        return c

    empty_handoff = prepare_antigravity_handoff(
        _conn_factory, repo, task_id="TASK-002", skip_deliberation=True
    )
    assert "prompt_memory" in empty_handoff
    assert empty_handoff["prompt_memory"]["project_rejected_pivots"] == []

    # 2. Populate Two-Tier prompt memory (Tier 1 Global + Tier 2 Project) and verify auto-recall
    sync_prompt_memory(repo, transcript_paths=[transcript])
    handoff = prepare_antigravity_handoff(
        _conn_factory, repo, task_id="TASK-002", skip_deliberation=True
    )
    pm = handoff["prompt_memory"]
    assert len(pm["project_rejected_pivots"]) >= 1
    assert len(pm["global_dna"]) >= 1
    assert len(pm["project_approved_plans"]) >= 1
    assert len(pm["subagent_archetypes"]) >= 1
    assert "project_timeline" in pm


def test_unigov_gitignore_idempotent_append_on_existing_file(tmp_path: Path) -> None:
    from unigov.db import init_workspace_folders

    repo = tmp_path / "ExistingGovRepo"
    unigov_dir = repo / ".unigov"
    unigov_dir.mkdir(parents=True)
    gitignore = unigov_dir / ".gitignore"
    # Pre-existing .gitignore without trailing newline and without project_memory.db*
    gitignore.write_text("state.db\ncustom_ignore/", encoding="utf-8")

    init_workspace_folders(repo)
    first_content = gitignore.read_text(encoding="utf-8")
    assert "custom_ignore/" in first_content
    assert "project_memory.db" in first_content
    assert "project_memory.db-wal" in first_content
    assert "project_memory.db-shm" in first_content

    # Idempotent second call must not duplicate lines
    init_workspace_folders(repo)
    second_content = gitignore.read_text(encoding="utf-8")
    assert second_content == first_content
    assert second_content.splitlines().count("project_memory.db") == 1

    # default_project_memory_db also enforces .unigov/.gitignore idempotently
    repo2 = tmp_path / "RepoViaSync"
    (repo2 / ".unigov").mkdir(parents=True)
    (repo2 / ".unigov" / ".gitignore").write_text("state.db\n", encoding="utf-8")
    pm_db = default_project_memory_db(repo2)
    assert pm_db == repo2.resolve() / ".unigov" / "project_memory.db"
    content2 = (repo2 / ".unigov" / ".gitignore").read_text(encoding="utf-8")
    assert "project_memory.db" in content2
    assert "project_memory.db-wal" in content2
    assert "project_memory.db-shm" in content2


def test_in_memory_transcript_sync_no_tempfiles_and_fast_stat_skip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, prompt_store_module: Any
) -> None:
    import tempfile

    def _forbid_tempfile(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("NamedTemporaryFile must not be used during transcript sync")

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", _forbid_tempfile)

    repo, transcript = _build_sample_repo(tmp_path)
    db_path = tmp_path / "no_tmp_brain.db"

    first = sync_prompt_memory(repo, transcript_paths=[transcript], db_path=db_path)
    assert first["transcripts_processed"] == 1

    # Second run with identical stat().st_size + mtime_ns skips without re-reading
    second = sync_prompt_memory(repo, transcript_paths=[transcript], db_path=db_path)
    assert second["transcripts_skipped"] == 1
    assert second["total_upserted"] == 0


def test_two_tier_isolation_or_free_merge_and_compact_timeline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, prompt_store_module: Any
) -> None:
    from unimemory.db import init_db, upsert_fts_entry
    from unimemory.prompt_memory import (
        TIER_FOUNDER_DNA,
        TIER_PLAN_NODE,
        TIER_REJECTED_PIVOT,
        TIER_SUBAGENT_PROMPT,
    )

    repo, transcript = _build_sample_repo(tmp_path)
    global_db = tmp_path / "global_brain.db"
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(global_db))
    assert default_global_memory_db() == global_db

    # Populate Tier 1 Global with universal DNA and Archetype
    g_conn = init_db(global_db)
    upsert_fts_entry(
        g_conn,
        doc_id="global_dna_1",
        tier_name=TIER_FOUNDER_DNA,
        entity_key="APPROVED::global_billing_style",
        content_text="Global Founder DNA: billing invoice must remain clean and zero-clutter.",
        project="GLOBAL",
    )
    upsert_fts_entry(
        g_conn,
        doc_id="global_arch_1",
        tier_name=TIER_SUBAGENT_PROMPT,
        entity_key="APPROVED::global_billing_verifier",
        content_text="Global Swarm Archetype: billing invoice QA specialist.",
        project="GLOBAL",
    )
    g_conn.commit()
    g_conn.close()

    # Fast Tier 2 sync (no transcripts)
    fast_res = sync_fast_project_artifacts(repo)
    assert fast_res["transcripts_processed"] == 0
    assert fast_res["unigov_tasks_ingested"] == 1
    assert fast_res["dev_logs_ingested"] >= 1
    assert fast_res["planning_docs_ingested"] == 1
    assert fast_res["seed_records_ingested"] == 3

    project_db = default_project_memory_db(repo)
    p_conn = init_db(project_db)
    # Inject foreign-project and GLOBAL entries into Tier 2 DB to verify strict isolation
    upsert_fts_entry(
        p_conn,
        doc_id="foreign_pivot_1",
        tier_name=TIER_REJECTED_PIVOT,
        entity_key="EPISODE::foreign_billing",
        content_text="ForeignOtherProject billing invoice leak test",
        project="OtherProject",
    )
    upsert_fts_entry(
        p_conn,
        doc_id="leaked_global_in_tier2",
        tier_name=TIER_PLAN_NODE,
        entity_key="APPROVED::global_billing_plan",
        content_text="GLOBAL billing invoice should not leak from Tier 2 include_global=False",
        project="GLOBAL",
    )
    # Populate 20 prompt_timeline entries to verify first 3 + latest 10 compact timeline (<= 120 chars)
    p_conn.execute("DELETE FROM prompt_timeline WHERE project = ?", (repo.name,))
    for seq in range(1, 21):
        long_summary = f"Step {seq:02d}: " + ("billing-invoice-progress-" * 10)
        p_conn.execute(
            """
            INSERT OR REPLACE INTO prompt_timeline (
                doc_id, tier_name, entity_key, project, seq_order, step_index, created_at, content_sha256, summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"tl_{seq:02d}",
                TIER_PLAN_NODE,
                f"IMPLEMENTED::step_{seq:02d}",
                repo.name,
                seq,
                0,
                "2026-12-31T00:00:00Z",
                f"sha_{seq}",
                long_summary,
            ),
        )
    p_conn.commit()
    p_conn.close()

    recalled = recall_two_tier("billing invoice", repo, limit_per_tier=5)
    # or-free merge: both Tier 1 global_dna AND Tier 2 project records are present
    assert any(it["doc_id"] == "global_dna_1" for it in recalled["global_dna"])
    assert any(it["project"] == repo.name for it in recalled["project_rejected_pivots"])
    # Strict Tier 2 isolation: no OtherProject and no GLOBAL leaked from Tier 2
    assert all(it["project"] == repo.name for it in recalled["project_rejected_pivots"])
    assert all(it["project"] == repo.name for it in recalled["project_approved_plans"])
    assert any(it["doc_id"] == "global_arch_1" for it in recalled["subagent_archetypes"])

    # Compact timeline: first 3 (1,2,3) + latest 10 (11..20) = 13 entries, each <= 120 chars
    tl = recalled["project_timeline"]
    assert len(tl) == 13
    assert [entry["seq_order"] for entry in tl[:3]] == [1, 2, 3]
    assert [entry["seq_order"] for entry in tl[3:]] == list(range(11, 21))
    assert all(len(entry["summary"]) <= 120 for entry in tl)

    # Compact payload strictly < 2,500 tokens (~10,000 chars)
    serialized = json.dumps(recalled, ensure_ascii=False)
    assert len(serialized) < 9000


def test_sync_prompt_memory_ingests_cli_summaries_and_history_with_project_isolation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, prompt_store_module: Any
) -> None:
    repo = tmp_path / "UniRetail 2.0"
    repo.mkdir()
    (repo / ".unigov").mkdir()
    global_db = tmp_path / "global_cli_test.db"
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(global_db))

    # Build isolated conversation_summaries.db
    cs_db = tmp_path / "conversation_summaries.db"
    sconn = sqlite3.connect(cs_db)
    sconn.execute(
        """
        CREATE TABLE conversation_summaries (
            conversation_id TEXT PRIMARY KEY,
            title TEXT,
            preview TEXT,
            workspace_uris TEXT,
            last_modified_time TEXT,
            raw_summary TEXT,
            step_count INTEGER,
            non_top_level INTEGER
        )
        """
    )
    sconn.execute(
        "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "conv_mixed_1",
            "UniRetail 2.0 Settings Audit",
            "Fixed billing header",
            '["file:///home/uniai"]',
            "2026-12-30T10:00:00Z",
            "Worked on /media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail 2.0/ settings",
            420,
            0,
        ),
    )
    sconn.execute(
        "INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "conv_other_1",
            "UniRetail v1 Legacy",
            "Old v1 ledger",
            '["file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail"]',
            "2026-12-20T10:00:00Z",
            "Legacy UniRetail work",
            100,
            0,
        ),
    )
    sconn.commit()
    sconn.close()

    # Build isolated history.jsonl
    hist_file = tmp_path / "history.jsonl"
    hist_entries = [
        {
            "display": "settings me hardware printer redesign karo",
            "timestamp": 1798624800000,
            "workspace": "/home/uniai",
            "conversationId": "conv_mixed_1",
        },
        {
            "display": "unrelated v1 prompt",
            "timestamp": 1798000000000,
            "workspace": "/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail",
            "conversationId": "conv_other_1",
        },
    ]
    hist_file.write_text("\n".join(json.dumps(e) for e in hist_entries) + "\n", encoding="utf-8")

    res1 = sync_prompt_memory(
        repo,
        cli_summaries_db=cs_db,
        cli_history_jsonl=hist_file,
    )
    assert res1["cli_summaries_ingested"] == 1
    assert res1["cli_history_ingested"] == 1

    # Second run skips both via watermark
    res2 = sync_prompt_memory(
        repo,
        cli_summaries_db=cs_db,
        cli_history_jsonl=hist_file,
    )
    assert res2["cli_summaries_ingested"] == 0
    assert res2["cli_history_ingested"] == 0
    assert res2["sources_skipped"] >= 2

    recalled = recall_two_tier("hardware printer settings", repo, limit_per_tier=5)
    assert any("UniRetail 2.0 Settings Audit" in it.get("content_text", "") for it in recalled["project_approved_plans"])


def test_enforce_payload_budget_protects_timeline_head_and_latest_tail() -> None:
    from uniforge.unimemory_prompt_sync import _enforce_payload_budget

    timeline = [{"seq_order": i, "summary": f"Milestone {i:02d}"} for i in range(1, 14)]
    payload = {
        "global_dna": [{"doc_id": "g1", "content_text": "X" * 120}, {"doc_id": "g2", "content_text": "Y" * 120}],
        "project_rejected_pivots": [{"doc_id": "p1", "content_text": "P" * 120}],
        "project_approved_plans": [{"doc_id": "pl1", "content_text": "A" * 200}, {"doc_id": "pl2", "content_text": "B" * 200}],
        "project_timeline": timeline,
        "subagent_archetypes": [{"doc_id": "s1", "content_text": "S" * 150}],
    }
    # Budget tight enough to force trimming into project_timeline, while keeping head (1,2,3) & latest tail (13)
    trimmed = _enforce_payload_budget(payload, max_chars=1200)
    tl_seqs = [entry["seq_order"] for entry in trimmed["project_timeline"]]
    assert tl_seqs[:3] == [1, 2, 3]
    assert tl_seqs[-1] == 13
    assert len(json.dumps(trimmed, ensure_ascii=False)) <= 1200


def test_tier1_global_isolation_and_compact_item_normalization(
    tmp_path: Path, prompt_store_module: Any
) -> None:
    from unimemory.db import init_db, upsert_fts_entry
    from unimemory.prompt_memory import TIER_FOUNDER_DNA

    repo = tmp_path / "IsoApp"
    repo.mkdir()
    (repo / ".unigov").mkdir()
    global_db = tmp_path / "tier1_global.db"
    project_db = default_project_memory_db(repo)

    g_conn = init_db(global_db)
    upsert_fts_entry(
        g_conn,
        doc_id="g_valid",
        tier_name=TIER_FOUNDER_DNA,
        entity_key="APPROVED::global_rule",
        content_text="Global billing rule: " + ("clarity-" * 40),
        project="GLOBAL",
    )
    upsert_fts_entry(
        g_conn,
        doc_id="g_leaked_other",
        tier_name=TIER_FOUNDER_DNA,
        entity_key="APPROVED::other_rule",
        content_text="OtherProject billing rule that must not leak from Tier 1",
        project="OtherProject",
    )
    g_conn.commit()
    g_conn.close()

    recalled = recall_two_tier(
        "billing rule",
        repo,
        limit_per_tier=5,
        global_db_path=global_db,
        project_db_path=project_db,
    )
    assert any(it["doc_id"] == "g_valid" for it in recalled["global_dna"])
    assert all(it.get("project") == "GLOBAL" for it in recalled["global_dna"])
    for it in recalled["global_dna"]:
        assert len(it["content_text"]) <= 200
        for stripped_key in ("bm25_score", "weight", "score", "tier_name"):
            assert stripped_key not in it


def test_purge_stale_global_noise_removes_noise_and_keeps_fts_healthy(tmp_path: Path) -> None:
    from unimemory.db import init_db, upsert_fts_entry_fast
    from unimemory.prompt_memory import TIER_FOUNDER_DNA
    from uniforge.unimemory_prompt_sync import _ensure_watermark_table, purge_stale_global_noise

    global_db = tmp_path / "noisy_global.db"
    conn = init_db(global_db)
    _ensure_watermark_table(conn)
    upsert_fts_entry_fast(
        conn,
        doc_id="dna:GLOBAL:valid_style",
        tier_name=TIER_FOUNDER_DNA,
        entity_key="APPROVED::valid_style",
        content_text="Valid GLOBAL style",
        project="GLOBAL",
        seq_order=1,
    )
    upsert_fts_entry_fast(
        conn,
        doc_id="dna:OtherProj:leaked_style",
        tier_name=TIER_FOUNDER_DNA,
        entity_key="APPROVED::leaked_style",
        content_text="Non-GLOBAL DNA noise",
        project="OtherProj",
        seq_order=2,
    )
    upsert_fts_entry_fast(
        conn,
        doc_id="task:GLOBAL:schedule",
        tier_name="unimind_plan_node",
        entity_key="PLAN::schedule",
        content_text="Noisy schedule tool entry",
        project="GLOBAL",
        seq_order=3,
    )
    upsert_fts_entry_fast(
        conn,
        doc_id="task:GLOBAL:generate_image",
        tier_name="unimind_plan_node",
        entity_key="PLAN::generate_image",
        content_text="Noisy generate_image tool entry",
        project="GLOBAL",
        seq_order=4,
    )
    conn.execute(
        "INSERT OR REPLACE INTO semantic_triplets (fact_id, subject, predicate, object, confidence, is_current) "
        "VALUES (?, ?, ?, ?, 1.0, 1)",
        ("dna:orphan_entry", "dna", "rule", "orphaned"),
    )
    conn.execute(
        "INSERT OR REPLACE INTO semantic_triplets (fact_id, subject, predicate, object, confidence, is_current) "
        "VALUES (?, ?, ?, ?, 1.0, 1)",
        ("dna:GLOBAL:valid_style", "dna", "rule", "valid"),
    )
    conn.execute(
        "INSERT OR REPLACE INTO rag_ingestion_watermarks (source_key, content_sha256, file_size, mtime_ns, items_count, updated_at) "
        "VALUES (?, ?, 1, 1, 1, '2026-12-31T00:00:00Z')",
        ("tool:GLOBAL:schedule", "abc"),
    )
    conn.commit()
    conn.close()

    res = purge_stale_global_noise(global_db)
    assert res["integrity_ok"] is True
    assert res["memory_fts_deleted"] == 3
    assert res["prompt_timeline_deleted"] == 3
    assert res["semantic_triplets_deleted"] == 1
    assert res["watermarks_deleted"] == 1

    check_conn = sqlite3.connect(global_db)
    remaining_fts = [r[0] for r in check_conn.execute("SELECT doc_id FROM memory_fts").fetchall()]
    remaining_triplets = [r[0] for r in check_conn.execute("SELECT fact_id FROM semantic_triplets").fetchall()]
    check_conn.close()
    assert remaining_fts == ["dna:GLOBAL:valid_style"]
    assert remaining_triplets == ["dna:GLOBAL:valid_style"]


def test_pre_invocation_cir_injector_pure_stdlib_fast_recall(tmp_path: Path) -> None:
    from unimemory.db import init_db, upsert_fts_entry_fast
    from unimemory.prompt_memory import TIER_FOUNDER_DNA, TIER_PLAN_NODE, TIER_REJECTED_PIVOT

    injector_path = Path("/home/uniai/.agents/scripts/pre_invocation_cir_injector.py")
    assert injector_path.is_file()

    projects_root = tmp_path / "PROJECTS_MIGRATED"
    target_proj = projects_root / "UniLedgerPro"
    (target_proj / ".unigov").mkdir(parents=True)
    p_db = target_proj / ".unigov" / "project_memory.db"
    g_db = tmp_path / "global_brain.db"

    p_conn = init_db(p_db)
    upsert_fts_entry_fast(
        p_conn,
        doc_id="p_pivot_1",
        tier_name=TIER_REJECTED_PIVOT,
        entity_key="REJECTED::float_paise",
        content_text="Rejected float currency in UniLedgerPro billing; use Long paise.",
        project="UniLedgerPro",
        seq_order=10,
        summary="Rejected float currency",
    )
    for idx in range(1, 5):
        upsert_fts_entry_fast(
            p_conn,
            doc_id=f"p_plan_{idx}",
            tier_name=TIER_PLAN_NODE,
            entity_key=f"IMPLEMENTED::step_{idx}",
            content_text=f"Implemented step {idx} for UniLedgerPro billing",
            project="UniLedgerPro",
            seq_order=100 + idx,
            summary=f"Milestone {idx} completed",
        )
    p_conn.commit()
    p_conn.close()

    g_conn = init_db(g_db)
    upsert_fts_entry_fast(
        g_conn,
        doc_id="g_dna_1",
        tier_name=TIER_FOUNDER_DNA,
        entity_key="APPROVED::zero_suppress",
        content_text="Zero @Suppress annotations allowed across all billing modules.",
        project="GLOBAL",
        seq_order=1,
    )
    g_conn.commit()
    g_conn.close()

    # Run under /usr/bin/python3 to prove zero venv314/unimemory dependency
    script = (
        "import importlib.util, json\n"
        "from pathlib import Path\n"
        f"spec = importlib.util.spec_from_file_location('cir_inj', {str(injector_path)!r})\n"
        "mod = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(mod)\n"
        "trivial = mod.retrieve_two_tier_project_memory('ok approved', ['/tmp'])\n"
        "recalled = mod.retrieve_two_tier_project_memory(\n"
        "    'Check UniLedgerPro billing currency rules',\n"
        "    ['/tmp'],\n"
        f"    global_db_path=Path({str(g_db)!r}),\n"
        f"    projects_root=Path({str(projects_root)!r}),\n"
        ")\n"
        "print(json.dumps({'trivial': trivial, 'recalled': recalled}))\n"
    )
    proc = subprocess.run(
        ["/usr/bin/python3", "-c", script],
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    out = json.loads(proc.stdout)
    assert out["trivial"] == ""
    recalled = out["recalled"]
    assert "UniLedgerPro" in recalled
    assert "Milestone 4 completed" in recalled
    assert "Long paise" in recalled
    assert "Zero @Suppress" in recalled
    assert len(recalled) <= 1500

