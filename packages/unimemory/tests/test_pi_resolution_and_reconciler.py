"""Wave 2 Invariant Tests: `unimemory.project_intelligence.{resolution, reconciler, comparison, context_retriever}`."""

from __future__ import annotations

from pathlib import Path

from unimemory.db import init_db
from unimemory.project_intelligence import ProjectIntelligenceEngine
from unimemory.project_intelligence.comparison import PlanComparator
from unimemory.project_intelligence.context_retriever import ProjectContextAssembler
from unimemory.project_intelligence.reconciler import KnowledgeReconciler
from unimemory.project_intelligence.resolution import EntityResolver, _normalize_token


def test_pi_resolution_reconciler_comparison_and_context_retriever(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "PLANNING").mkdir(parents=True)
    plan_doc = repo / "PLANNING" / "spec.md"
    plan_doc.write_text(
        "# Billing Spec\n\n- LedgerService uses integer paise.\n- SQLite WAL mode required.\n",
        encoding="utf-8",
    )

    db_path = tmp_path / "pi.db"
    conn = init_db(db_path)
    eng = ProjectIntelligenceEngine(db_conn=conn, project_scope="DemoScope", expected_database_path=db_path)
    try:
        assert _normalize_token("Ledger_Service v2!") == "ledgerservicev2"
        sync_res = eng.sync_project_knowledge(repo, project_scope="DemoScope")
        assert sync_res["discovered"] >= 1

        resolver = EntityResolver(conn)
        assert resolver.list_candidates("DemoScope") == []

        reconciler = KnowledgeReconciler(conn)
        assert callable(reconciler.reconcile_source_knowledge)

        comparator = PlanComparator(conn)
        cmp_res = comparator.compare_document(
            project_scope="DemoScope",
            relative_path="PLANNING/spec.md",
            raw_text=plan_doc.read_text(encoding="utf-8"),
            source_document_id="doc-spec-1",
            source_version_id="ver-1",
        )
        assert isinstance(cmp_res, dict)

        retriever = ProjectContextAssembler(conn)
        ctx = retriever.recall_project_context(project_scope="DemoScope", query="integer paise LedgerService")
        assert ctx.project_id == "DemoScope"
        hist = retriever.explain_decision_history("DemoScope", "LedgerService")
        assert isinstance(hist, dict)
    finally:
        conn.close()
