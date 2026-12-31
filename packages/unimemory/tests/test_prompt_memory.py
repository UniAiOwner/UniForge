"""Tests for unimemory.prompt_memory (UniMemory 10/10 Prompt & Episode Memory)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from unimemory.db import delete_fts_entry, get_schema_version, init_db, upsert_fts_entry_fast
from unimemory.prompt_memory import (
    TIER_FOUNDER_DNA,
    TIER_FOUNDER_PROMPT,
    TIER_PLAN_NODE,
    TIER_REJECTED_PIVOT,
    TIER_SUBAGENT_PROMPT,
    PromptMemoryStore,
    classify_plan_files,
    recall_timeline,
    stream_transcript_episodes,
    stream_transcript_lines,
)


def _write_jsonl(path: Path, lines: list[dict | str]) -> None:
    with path.open("w", encoding="utf-8") as fh:
        for item in lines:
            if isinstance(item, str):
                fh.write(item + "\n")
            else:
                fh.write(json.dumps(item) + "\n")


def test_stream_transcript_episodes_extraction_folding_and_splitting(tmp_path: Path) -> None:
    transcript = tmp_path / "transcript.jsonl"
    lines: list[dict | str] = [
        "{bad json line",
        {
            "role": "user",
            "timestamp": "2026-12-31T08:00:00Z",
            "content": (
                "<ADDITIONAL_METADATA>secret_ide_state</ADDITIONAL_METADATA>"
                "<USER_REQUEST>Build the deterministic billing ledger with integer paise support</USER_REQUEST>"
                "<USER_SETTINGS_CHANGE>dark_mode=true</USER_SETTINGS_CHANGE>"
            ),
        },
        {
            "role": "assistant",
            "timestamp": "2026-12-31T08:01:00Z",
            "tool_calls": [
                {
                    "name": "invoke_subagent",
                    "arguments": {
                        "Prompt": "Audit integer paise arithmetic in ledger module",
                        "Role": "auditor",
                        "TypeName": "FinancePrime",
                        "Path": "/PROJECTS_MIGRATED/UniLedger/src/ledger.py",
                    },
                }
            ],
        },
        # <10 words NOISE -> folded into ack_count
        {"role": "user", "timestamp": "2026-12-31T08:05:00Z", "content": "<USER_REQUEST>status check karo</USER_REQUEST>"},
        # <10 words APPROVAL -> folded as approved_at
        {"role": "user", "timestamp": "2026-12-31T08:06:00Z", "content": "<USER_REQUEST>haan proceed karo</USER_REQUEST>"},
        # Project change in tool_call -> splits into new episode
        {
            "role": "assistant",
            "timestamp": "2026-12-31T08:10:00Z",
            "tool_calls": [
                {
                    "name": "delegate_task",
                    "arguments": {
                        "Prompt": "Inspect GST invoice template for pharmacy",
                        "Role": "architect",
                        "TypeName": "InvoicePrime",
                        "Path": "/PROJECTS_MIGRATED/UniMed/src/invoice.py",
                    },
                }
            ],
        },
        # >30 min gap -> splits into new episode
        {
            "role": "user",
            "timestamp": "2026-12-31T09:00:00Z",
            "content": "<USER_REQUEST>ek kaam kro pivot to offline sync first</USER_REQUEST>",
        },
        "another malformed line [",
    ]
    _write_jsonl(transcript, lines)

    res = stream_transcript_episodes(transcript)
    assert res.skipped_lines == 2
    assert len(res.episodes) == 3

    ep1 = res.episodes[0]
    assert ep1.project_id == "UniLedger"
    assert ep1.founder_prompts == ["Build the deterministic billing ledger with integer paise support"]
    assert "secret_ide_state" not in ep1.content_text
    assert "dark_mode" not in ep1.content_text
    assert ep1.ack_count == 1
    assert ep1.approved_at == "2026-12-31T08:06:00Z"
    assert len(ep1.subagent_prompts) == 1
    assert ep1.subagent_prompts[0].role == "auditor"
    assert ep1.subagent_prompts[0].type_name == "FinancePrime"

    ep2 = res.episodes[1]
    assert ep2.project_id == "UniMed"
    assert len(ep2.subagent_prompts) == 1

    ep3 = res.episodes[2]
    assert ep3.is_pivot is True
    assert "pivot to offline sync first" in ep3.content_text

    # Incremental offset streaming should yield 0 new episodes
    res2 = stream_transcript_episodes(transcript, start_offset=res.end_offset)
    assert res2.episodes == []
    assert res2.skipped_lines == 0


def test_classify_plan_files_lifecycle_and_negation_guard(tmp_path: Path) -> None:
    planning = tmp_path / "PLANNING"
    planning.mkdir()

    # Duplicate slugs -> older v1_draft should be SUPERSEDED
    (planning / "auth_gateway_v1_draft.md").write_text("# Auth Gateway\nInitial draft approved", encoding="utf-8")
    (planning / "auth_gateway_v2_final.md").write_text(
        "# Auth Gateway\n- [x] Checklist prose alone\nStatus: approved by founder",
        encoding="utf-8",
    )

    # Checklist prose alone must NOT mark IMPLEMENTED
    (planning / "checklist_only_plan.md").write_text(
        "# Checklist Only\n- [x] Done in prose\nStatus: not yet approved",
        encoding="utf-8",
    )

    # Negation guard cases within 3 tokens before approved
    (planning / "negated_unapproved_plan.md").write_text("# Negated\nCurrently unapproved.", encoding="utf-8")
    (planning / "negated_pending_plan.md").write_text("# Pending\nStatus is pending approved review.", encoding="utf-8")
    (planning / "negated_reject_plan.md").write_text("# Rejected\nWe reject approved shortcut.", encoding="utf-8")

    # External evidence -> IMPLEMENTED
    (planning / "ledger_sync_plan.md").write_text("# Ledger Sync\nImplements TASK-402", encoding="utf-8")
    (planning / "voice_ui_plan.md").write_text("# Voice UI\nVoice pipeline", encoding="utf-8")

    classified = classify_plan_files(
        planning,
        dev_logs_text="Completed voice_ui module in sprint 4.",
        completed_task_ids={"TASK-402"},
        git_commits="feat: ship ledger_sync",
    )
    by_slug = {c.slug: c for c in classified}

    assert by_slug["auth_gateway_v1_draft"].lifecycle == "SUPERSEDED"
    assert by_slug["auth_gateway_v2_final"].lifecycle == "APPROVED"
    assert by_slug["checklist_only_plan"].lifecycle == "PROPOSED"
    assert by_slug["negated_unapproved_plan"].lifecycle == "PROPOSED"
    assert by_slug["negated_pending_plan"].lifecycle == "PROPOSED"
    assert by_slug["negated_reject_plan"].lifecycle == "PROPOSED"
    assert by_slug["ledger_sync_plan"].lifecycle == "IMPLEMENTED"
    assert by_slug["voice_ui_plan"].lifecycle == "IMPLEMENTED"


def test_store_namespace_isolation_dna_and_lifecycle_weights(tmp_path: Path) -> None:
    db_path = tmp_path / "brain_memory.db"
    store = PromptMemoryStore(db_path)

    # 1. Transcript ingestion -> strict isolation between founder & subagent tiers
    transcript = tmp_path / "transcript.jsonl"
    _write_jsonl(
        transcript,
        [
            {
                "role": "user",
                "timestamp": "2026-12-31T10:00:00Z",
                "content": "<USER_REQUEST>Design quantum cache invalidation protocol for UniLedger</USER_REQUEST>",
            },
            {
                "role": "assistant",
                "timestamp": "2026-12-31T10:01:00Z",
                "tool_calls": [
                    {
                        "name": "invoke_subagent",
                        "arguments": {
                            "Prompt": "Verify quantum cache invalidation protocol invariants",
                            "Role": "verifier",
                            "TypeName": "Z3Prime",
                            "Path": "/PROJECTS_MIGRATED/UniLedger/src/cache.py",
                        },
                    }
                ],
            },
        ],
    )
    store.ingest_transcript(transcript)

    founder_hits = store.recall_prompt_memory("quantum cache invalidation", role="founder", project="UniLedger")
    assert founder_hits
    assert all(h.tier_name == TIER_FOUNDER_PROMPT for h in founder_hits)

    subagent_hits = store.recall_prompt_memory("quantum cache invalidation", role="subagent", project="UniLedger")
    assert subagent_hits
    assert all(h.tier_name == TIER_SUBAGENT_PROMPT for h in subagent_hits)

    # 2. Semantic DNA + rejected pivots + subagent archetypes
    dna_counts = store.upsert_semantic_dna(
        founder_dna=[
            {
                "canonical_english_key": "zero_shortcut_discipline",
                "hinglish_signals": ["aankh band karke nahi", "shortcut mat lo"],
                "description": "Always trace 2-3 steps upstream and downstream",
            }
        ],
        rejected_pivots=[
            {
                "canonical_english_key": "float_currency_rejected",
                "hinglish_signals": ["float mat use karo"],
                "rationale": "Violates Law ACC-001 integer paise invariant",
            }
        ],
        subagent_archetypes=[
            {
                "canonical_english_key": "z3_invariant_auditor",
                "hinglish_signals": ["formal proof check"],
                "prompt": "Prove state machine invariants with Z3",
            }
        ],
        project="UniLedger",
    )
    assert dna_counts == {"founder_dna": 1, "rejected_pivots": 1, "subagent_archetypes": 1}

    dna_hits = store.recall_prompt_memory("aankh band karke", role="dna", project="UniLedger")
    assert dna_hits and dna_hits[0].tier_name == TIER_FOUNDER_DNA

    pivot_hits = store.recall_prompt_memory("float currency", role="pivot", project="UniLedger")
    assert pivot_hits and pivot_hits[0].tier_name == TIER_REJECTED_PIVOT

    # Verify semantic_triplets also received the DNA/pivot facts
    conn = sqlite3.connect(str(db_path))
    triplet_count = conn.execute("SELECT COUNT(*) FROM semantic_triplets").fetchone()[0]
    fts_tables = [
        r[0]
        for r in conn.execute("SELECT name FROM sqlite_master WHERE sql LIKE '%fts5%'").fetchall()
    ]
    conn.close()
    assert triplet_count >= 3
    assert fts_tables == ["memory_fts"]

    # 3. Lifecycle weight ordering: IMPLEMENTED (2.0x) > DEV_LOGS (1.8x) > APPROVED (1.4x) > PROPOSED (0.6x) > SUPERSEDED (0.2x)
    planning = tmp_path / "PLANNING"
    planning.mkdir()
    shared_phrase = "sovereign telemetry pipeline architecture"
    (planning / "alpha_v1_draft.md").write_text(f"# Alpha v1\n{shared_phrase}", encoding="utf-8")
    (planning / "alpha_v2_final.md").write_text(f"# Alpha v2\n{shared_phrase}\nStatus: approved", encoding="utf-8")
    (planning / "beta_plan.md").write_text(f"# Beta\n{shared_phrase}", encoding="utf-8")
    (planning / "gamma_plan.md").write_text(f"# Gamma\n{shared_phrase}\nTASK-999", encoding="utf-8")

    store.ingest_plans(planning, completed_task_ids={"TASK-999"}, project="UniLedger")
    store.ingest_dev_logs(f"## 2026-12-31\nShipped {shared_phrase} milestone", project="UniLedger")

    plan_hits = store.recall_prompt_memory(shared_phrase, role="plan", project="UniLedger", limit=10)
    assert all(h.tier_name == TIER_PLAN_NODE for h in plan_hits)
    weights_in_order = [h.weight for h in plan_hits]
    assert weights_in_order == sorted(weights_in_order, reverse=True)
    assert plan_hits[0].lifecycle == "IMPLEMENTED"
    assert plan_hits[0].weight == 2.0
    assert plan_hits[-1].lifecycle == "SUPERSEDED"
    assert plan_hits[-1].weight == 0.2


def test_migration_v13_and_fast_fts_rowid_upsert_and_skip(tmp_path: Path) -> None:
    db_path = tmp_path / "v13.db"
    conn = init_db(db_path)
    try:
        assert get_schema_version(conn) >= 13
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        assert "prompt_timeline" in tables
        assert "rag_ingestion_watermarks" in tables
        idx = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_timeline_order'"
        ).fetchone()
        assert idx is not None

        # 1. First insert -> returns True, records fts_rowid
        changed1 = upsert_fts_entry_fast(
            conn,
            "doc_1",
            TIER_FOUNDER_PROMPT,
            "lifecycle:EPISODE|key:doc_1",
            "initial ledger specification",
            "UniLedger",
            seq_order=1,
            step_index=0,
            created_at="2026-12-31T08:00:00Z",
            content_sha256="sha_v1",
            summary="initial ledger specification",
        )
        assert changed1 is True
        row1 = conn.execute(
            "SELECT fts_rowid, content_sha256 FROM prompt_timeline WHERE doc_id='doc_1'"
        ).fetchone()
        assert row1 is not None and row1["fts_rowid"] is not None
        first_rowid = int(row1["fts_rowid"])

        # 2. Same content_sha256 -> O(1) skip, returns False, rowid unchanged
        changed2 = upsert_fts_entry_fast(
            conn,
            "doc_1",
            TIER_FOUNDER_PROMPT,
            "lifecycle:EPISODE|key:doc_1",
            "initial ledger specification",
            "UniLedger",
            seq_order=1,
            step_index=0,
            created_at="2026-12-31T08:00:00Z",
            content_sha256="sha_v1",
            summary="initial ledger specification",
        )
        assert changed2 is False
        row2 = conn.execute(
            "SELECT fts_rowid FROM prompt_timeline WHERE doc_id='doc_1'"
        ).fetchone()
        assert int(row2["fts_rowid"]) == first_rowid

        # 3. Updated content_sha256 -> O(1) rowid delete + insert, no duplicate in memory_fts
        changed3 = upsert_fts_entry_fast(
            conn,
            "doc_1",
            TIER_FOUNDER_PROMPT,
            "lifecycle:EPISODE|key:doc_1",
            "updated ledger specification v2",
            "UniLedger",
            seq_order=1,
            step_index=0,
            created_at="2026-12-31T08:05:00Z",
            content_sha256="sha_v2",
            summary="updated ledger specification v2",
        )
        assert changed3 is True
        fts_rows = conn.execute(
            "SELECT rowid, content_text FROM memory_fts WHERE doc_id='doc_1'"
        ).fetchall()
        assert len(fts_rows) == 1
        assert fts_rows[0]["content_text"] == "updated ledger specification v2"
        row3 = conn.execute(
            "SELECT fts_rowid, content_sha256 FROM prompt_timeline WHERE doc_id='doc_1'"
        ).fetchone()
        assert row3["content_sha256"] == "sha_v2"
        assert int(row3["fts_rowid"]) == int(fts_rows[0]["rowid"])
    finally:
        conn.close()


def test_stream_transcript_lines_deterministic_and_allowed_projects(tmp_path: Path) -> None:
    raw_lines = [
        json.dumps(
            {
                "role": "user",
                "timestamp": "2026-12-31T08:00:00Z",
                "content": "<USER_REQUEST>Build UniLedger /PROJECTS_MIGRATED/UniLedger/src/app.py invoice module</USER_REQUEST>",
            }
        ),
        json.dumps(
            {
                "role": "user",
                "timestamp": "2026-12-31T08:05:00Z",
                "content": "<USER_REQUEST>Build UniMed /PROJECTS_MIGRATED/UniMed/src/rx.py pharmacy module</USER_REQUEST>",
            }
        ),
        json.dumps(
            {
                "role": "user",
                "timestamp": "2026-12-31T09:00:00Z",
                "content": "<USER_REQUEST>General global reflection without any project path</USER_REQUEST>",
            }
        ),
    ]

    res_a = stream_transcript_lines(raw_lines, source_name="session_42.jsonl")
    res_b = stream_transcript_lines(raw_lines, source_name="session_42.jsonl")
    assert [e.episode_id for e in res_a.episodes] == [e.episode_id for e in res_b.episodes]
    assert len(res_a.episodes) == 3

    # Matches file-based stream_transcript_episodes when file has same name
    transcript_file = tmp_path / "session_42.jsonl"
    transcript_file.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
    res_file = stream_transcript_episodes(transcript_file)
    assert [e.episode_id for e in res_file.episodes] == [e.episode_id for e in res_a.episodes]

    # Strict allowed_projects filtering excludes UniMed and GLOBAL
    res_filtered = stream_transcript_lines(
        raw_lines, source_name="session_42.jsonl", allowed_projects={"UniLedger"}
    )
    assert len(res_filtered.episodes) == 1
    assert res_filtered.episodes[0].project_id == "UniLedger"


def test_store_allowed_projects_batch_include_global_and_recall_timeline(tmp_path: Path) -> None:
    db_path = tmp_path / "tier2_isolated.db"
    store = PromptMemoryStore(db_path)

    # Batch ingestion with allowed_projects={"UniLedger"} in a single transaction
    transcript = tmp_path / "mixed.jsonl"
    _write_jsonl(
        transcript,
        [
            {
                "role": "user",
                "timestamp": "2026-12-31T10:00:00Z",
                "content": "<USER_REQUEST>Shared sync token design for /PROJECTS_MIGRATED/UniLedger/src/sync.py</USER_REQUEST>",
            },
            {
                "role": "user",
                "timestamp": "2026-12-31T10:05:00Z",
                "content": "<USER_REQUEST>Shared sync token design for /PROJECTS_MIGRATED/UniMed/src/sync.py</USER_REQUEST>",
            },
            {
                "role": "user",
                "timestamp": "2026-12-31T11:00:00Z",
                "content": "<USER_REQUEST>Shared sync token design for global workspace</USER_REQUEST>",
            },
        ],
    )

    with store.open_batch() as conn:
        assert conn.in_transaction
        store.ingest_transcript(transcript, allowed_projects={"UniLedger"}, conn=conn, seq_start=0)
        store.upsert_semantic_dna(
            founder_dna=[
                {
                    "canonical_english_key": "global_sync_rule",
                    "hinglish_signals": ["shared sync token"],
                    "description": "Global rule",
                    "project": "GLOBAL",
                },
                {
                    "canonical_english_key": "ledger_sync_rule",
                    "hinglish_signals": ["shared sync token"],
                    "description": "Ledger rule",
                    "project": "UniLedger",
                },
            ],
            allowed_projects={"UniLedger"},
            conn=conn,
            seq_start=10,
        )

    # Only UniLedger entries should exist in DB
    ro = sqlite3.connect(str(db_path))
    projects_in_db = {r[0] for r in ro.execute("SELECT DISTINCT project FROM memory_fts").fetchall()}
    ro.close()
    assert projects_in_db == {"UniLedger"}

    # Now explicitly add a GLOBAL entry (unfiltered) to test include_global=False vs True
    store.upsert_semantic_dna(
        founder_dna=[
            {
                "canonical_english_key": "global_sync_rule_2",
                "hinglish_signals": ["shared sync token"],
                "description": "Global rule 2",
                "project": "GLOBAL",
            }
        ],
        project="GLOBAL",
    )

    strict_hits = store.recall_prompt_memory("shared sync token", project="UniLedger")
    assert strict_hits
    assert all(h.project == "UniLedger" for h in strict_hits)

    with_global_hits = store.recall_prompt_memory(
        "shared sync token", project="UniLedger", include_global=True
    )
    assert any(h.project == "GLOBAL" for h in with_global_hits)
    assert any(h.project == "UniLedger" for h in with_global_hits)

    # Timeline head/tail caps & summary <= 120 chars (milestone tiers only)
    tl_db = tmp_path / "timeline.db"
    conn = init_db(tl_db)
    try:
        long_summary = "A" * 160
        for i in range(20):
            upsert_fts_entry_fast(
                conn,
                f"tl_{i:02d}",
                TIER_PLAN_NODE,
                f"lifecycle:APPROVED|key:tl_{i:02d}",
                f"timeline entry {i}",
                "UniLedger",
                seq_order=i,
                step_index=0,
                created_at=f"2026-12-31T12:{i:02d}:00Z",
                summary=long_summary,
            )
        # Non-milestone EPISODE should be excluded by recall_timeline
        upsert_fts_entry_fast(
            conn,
            "ep_noise",
            TIER_FOUNDER_PROMPT,
            "lifecycle:EPISODE|key:ep_noise",
            "chatty founder episode",
            "UniLedger",
            seq_order=99,
            step_index=0,
            created_at="2026-12-31T13:00:00Z",
            summary="chatty founder episode",
        )
        conn.commit()
    finally:
        conn.close()

    tl = recall_timeline("UniLedger", max_head=3, max_tail=12, db_path=tl_db)
    assert tl["total_count"] == 20
    assert tl["omitted_count"] == 5
    assert [x["seq_order"] for x in tl["head"]] == [0, 1, 2]
    assert [x["seq_order"] for x in tl["tail"]] == list(range(8, 20))
    assert all(len(x["summary"]) <= 120 for x in tl["head"] + tl["tail"])

    # Small count: no overlap, omitted_count == 0
    tl_small = recall_timeline("UniLedger", max_head=12, max_tail=12, db_path=tl_db)
    assert tl_small["total_count"] == 20
    assert tl_small["omitted_count"] == 0
    assert len(tl_small["head"]) == 12
    assert len(tl_small["tail"]) == 8


def test_migration_v14_and_atomic_delete_fts_entry(tmp_path: Path) -> None:
    db_path = tmp_path / "v14.db"
    conn = init_db(db_path)
    try:
        assert get_schema_version(conn) >= 14
        idx = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_timeline_project_tier_seq'"
        ).fetchone()
        assert idx is not None

        upsert_fts_entry_fast(
            conn,
            "del_1",
            TIER_PLAN_NODE,
            "lifecycle:APPROVED|key:del_1",
            "delete me from both tables",
            "UniForge 3.0",
            seq_order=1798704000,
            step_index=0,
            created_at="2026-12-31T08:00:00Z",
            summary="delete me",
        )
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM memory_fts WHERE doc_id='del_1'").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM prompt_timeline WHERE doc_id='del_1'").fetchone()[0] == 1

        delete_fts_entry(conn, "del_1", TIER_PLAN_NODE)
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM memory_fts WHERE doc_id='del_1'").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM prompt_timeline WHERE doc_id='del_1'").fetchone()[0] == 0
    finally:
        conn.close()


def test_project_path_spaces_percent20_source_filter_and_subagent_whitelist() -> None:
    raw_lines = [
        # MODEL prose (even with <USER_REQUEST>) must NEVER be indexed as founder_prompts
        json.dumps(
            {
                "source": "MODEL",
                "timestamp": "2026-12-31T08:00:00Z",
                "content": "<USER_REQUEST>Fake model echo that must be ignored</USER_REQUEST>",
            }
        ),
        # USER prompt starting with "Created At:" without <USER_REQUEST> tags must return ""
        json.dumps(
            {
                "source": "USER",
                "timestamp": "2026-12-31T08:01:00Z",
                "content": "Created At: 2026-12-31T08:01:00Z\nSystem preamble only",
            }
        ),
        # Short Hinglish USER prompt without path, followed by MODEL read_file with space in project name
        json.dumps(
            {
                "source": "USER",
                "timestamp": "2026-12-31T08:02:00Z",
                "content": "<USER_REQUEST>ye bug fix karo bhai</USER_REQUEST>",
            }
        ),
        json.dumps(
            {
                "source": "MODEL",
                "timestamp": "2026-12-31T08:02:10Z",
                "tool_calls": [
                    {
                        "name": "read_file",
                        "arguments": {"Path": "/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0/src/app.py"},
                    },
                    {
                        "name": "schedule",
                        "arguments": {"Prompt": "Should NOT be captured as subagent"},
                    },
                    {
                        "name": "generate_image",
                        "arguments": {"Prompt": "Should NOT be captured as subagent"},
                    },
                    {
                        "name": "mcp_ag:unicortex_a2a_delegate_task",
                        "arguments": {
                            "Prompt": "Audit UniForge 3.0 memory module",
                            "Role": "auditor",
                            "TypeName": "MemoryPrime",
                            "Path": "/PROJECTS_MIGRATED/UniForge%203.0/packages/unimemory/db.py",
                        },
                    },
                ],
            }
        ),
    ]

    res = stream_transcript_lines(raw_lines, source_name="spaces.jsonl")
    assert len(res.episodes) == 1
    ep = res.episodes[0]
    assert ep.project_id == "UniForge 3.0"
    assert ep.founder_prompts == ["ye bug fix karo bhai"]
    assert len(ep.subagent_prompts) == 1
    assert ep.subagent_prompts[0].project_id == "UniForge 3.0"
    assert ep.subagent_prompts[0].prompt == "Audit UniForge 3.0 memory module"


def test_ingest_transcript_lines_epoch_seq_order_global_isolation_and_conn_reuse(tmp_path: Path) -> None:
    db_path = tmp_path / "epoch_and_global.db"
    store = PromptMemoryStore(db_path)

    lines = [
        json.dumps(
            {
                "source": "USER",
                "timestamp": "2026-12-31T08:00:00Z",
                "content": "<USER_REQUEST>Build UniForge 3.0 /PROJECTS_MIGRATED/UniForge 3.0/src/main.py</USER_REQUEST>",
            }
        ),
        json.dumps(
            {
                "source": "USER",
                "timestamp": "2026-12-31T09:00:00Z",
                "content": "<USER_REQUEST>Global architecture principle for all projects</USER_REQUEST>",
            }
        ),
    ]
    res1 = store.ingest_transcript_lines(lines, source_name="s1.jsonl", project="UniForge 3.0")
    assert len(res1.episodes) == 2

    # Also test ingest_transcript(..., lines=...)
    res2 = store.ingest_transcript(
        tmp_path / "s2.jsonl",
        lines=[
            json.dumps(
                {
                    "source": "USER",
                    "timestamp": "2026-12-31T10:00:00Z",
                    "content": "<USER_REQUEST>Approved milestone for /PROJECTS_MIGRATED/UniForge 3.0/src/x.py</USER_REQUEST>",
                }
            ),
            json.dumps(
                {
                    "source": "USER",
                    "timestamp": "2026-12-31T10:01:00Z",
                    "content": "<USER_REQUEST>haan proceed karo</USER_REQUEST>",
                }
            ),
        ],
    )
    assert len(res2.episodes) == 1

    planning = tmp_path / "PLANNING"
    planning.mkdir()
    (planning / "roadmap_plan.md").write_text("# Roadmap\nStatus: approved", encoding="utf-8")
    store.ingest_plans(planning, project="UniForge 3.0")
    store.ingest_dev_logs("## Date: 2026-12-31 — Milestone\nShipped UniForge 3.0 memory fix", project="UniForge 3.0")
    store.upsert_semantic_dna(
        rejected_pivots=[{"canonical_english_key": "no_float_pivot", "description": "No float currency"}],
        project="UniForge 3.0",
    )

    ro_conn = sqlite3.connect(str(db_path))
    ro_conn.row_factory = sqlite3.Row
    try:
        seq_rows = [int(r["seq_order"]) for r in ro_conn.execute("SELECT seq_order FROM prompt_timeline").fetchall()]
        assert seq_rows and all(s >= 1_700_000_000 for s in seq_rows)

        # GLOBAL isolation: project="GLOBAL" must NOT leak UniForge 3.0 rows
        global_hits = store.recall_prompt_memory("architecture", project="GLOBAL", conn=ro_conn)
        assert global_hits
        assert all(h.project == "GLOBAL" for h in global_hits)

        # recall_timeline with conn reuse includes plan, rejected_pivot, and APPROVED founder milestone
        tl = store.recall_timeline("UniForge 3.0", max_head=2, max_tail=5, conn=ro_conn)
        assert tl["total_count"] == 4
        tiers_returned = {item["tier_name"] for item in tl["head"] + tl["tail"]}
        assert TIER_PLAN_NODE in tiers_returned
        assert TIER_REJECTED_PIVOT in tiers_returned
        assert TIER_FOUNDER_PROMPT in tiers_returned
    finally:
        ro_conn.close()
