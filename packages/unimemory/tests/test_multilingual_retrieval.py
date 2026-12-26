from __future__ import annotations

from pathlib import Path

from unimemory.db import init_db, upsert_fts_entry
from unimemory.retriever import UnifiedRetriever


def test_analyze_query_preserves_hindi_devanagari_words_and_marks() -> None:
    assert UnifiedRetriever.analyze_query("नमस्ते दुनिया में UniForge") == [
        "नमस्ते",
        "दुनिया",
        "में",
        "UniForge",
    ]


def test_analyze_query_supports_mixed_scripts_and_arabic() -> None:
    assert UnifiedRetriever.analyze_query("हिंदी English retrieval مرحبا بالعالم") == [
        "हिंदी",
        "English",
        "retrieval",
        "مرحبا",
        "بالعالم",
    ]


def test_analyze_query_normalizes_and_deduplicates_unicode_tokens() -> None:
    assert UnifiedRetriever.analyze_query("UniForge UNIFORGE प्रोजेक्ट_नाम") == [
        "UniForge",
        "प्रोजेक्ट_नाम",
    ]


def test_analyze_query_respects_non_positive_token_limit() -> None:
    assert UnifiedRetriever.analyze_query("Hindi हिंदी", max_tokens=0) == []


def test_devanagari_tokens_match_unicode61_fts_index(tmp_path: Path) -> None:
    conn = init_db(tmp_path / "multilingual.db")
    try:
        upsert_fts_entry(
            conn,
            doc_id="hindi-doc",
            tier_name="project_knowledge",
            entity_key="हिंदी_ज्ञान",
            content_text="नमस्ते दुनिया में UniForge का प्रोजेक्ट",
            project="GLOBAL",
        )
        tokens = UnifiedRetriever.analyze_query("नमस्ते दुनिया")
        fts_expression = " OR ".join(f'"{token}"*' for token in tokens)
        rows = conn.execute(
            "SELECT doc_id FROM memory_fts WHERE memory_fts MATCH ?",
            (fts_expression,),
        ).fetchall()
        assert [row["doc_id"] for row in rows] == ["hindi-doc"]
    finally:
        conn.close()
