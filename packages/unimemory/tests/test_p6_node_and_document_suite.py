"""P6 Node (GraphPFN) & Document (LightRAG) Intelligence Tests with Separate Scorecards."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from unimemory.db import run_migrations
from unimemory.graph_intelligence import (
    DocumentQuerySample,
    DocumentRetrievalDataset,
    DocumentScorecard,
    GraphPFNAdapter,
    GraphProjectionBuilder,
    LightRAGExternalProbe,
    LightRAGPatternRetriever,
    NeighborhoodNodeBaseline,
    NodeScorecard,
    NodeTaskDataset,
    NodeTaskSample,
)
from unimemory.graph_intelligence.benchmarks.p4_comparison import CandidateBenchmarkSummary
from unimemory.graph_intelligence.node_intelligence import EngineUnavailableError as NodeEngineUnavailableError


def _build_p6_projection(tmp_path: Path):
    db_path = tmp_path / "p6.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    run_migrations(conn)
    rows = [
        ("doc-auth-1", "AuthGateway", "depends_on", "TokenStore", 0.95, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "security_architecture_doc", "verified"),
        ("doc-auth-2", "SessionService", "depends_on", "TokenStore", 0.92, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "security_architecture_doc", "verified"),
        ("doc-bill-1", "InvoiceEngine", "uses_ledger", "PaiseAccount", 0.94, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "billing_compliance_doc", "verified"),
        ("doc-bill-2", "ReceiptPrinter", "uses_ledger", "PaiseAccount", 0.90, "2026-12-01T00:00:00Z", None, 1, "2026-12-01T00:00:00Z", None, "billing_compliance_doc", "verified"),
    ]
    conn.executemany(
        """
        INSERT INTO semantic_triplets (
            fact_id, subject, predicate, object, confidence,
            valid_from, valid_to, is_current, tx_from, tx_to, provenance, authority
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    conn.close()
    return GraphProjectionBuilder.build_global(db_path)


def test_p6_node_classification_regression_and_graphpfn_unavailable(tmp_path: Path) -> None:
    proj = _build_p6_projection(tmp_path)
    by_name = {n.display_name: n.node_id for n in proj.nodes}

    dataset = NodeTaskDataset(
        dataset_id="p6-node-ds",
        scope=proj.manifest.scope,
        projection=proj,
        samples=(
            NodeTaskSample(node_id=by_name["TokenStore"], true_label="security", true_numeric_target=2.0, split="train"),
            NodeTaskSample(node_id=by_name["AuthGateway"], true_label="security", true_numeric_target=1.0, split="train"),
            NodeTaskSample(node_id=by_name["PaiseAccount"], true_label="billing", true_numeric_target=2.0, split="train"),
            NodeTaskSample(node_id=by_name["InvoiceEngine"], true_label="billing", true_numeric_target=1.0, split="train"),
            NodeTaskSample(node_id=by_name["SessionService"], true_label="security", true_numeric_target=1.0, split="test"),
            NodeTaskSample(node_id=by_name["ReceiptPrinter"], true_label="billing", true_numeric_target=1.0, split="test"),
        ),
    )

    preds, scorecard = NeighborhoodNodeBaseline().evaluate(dataset)
    assert isinstance(scorecard, NodeScorecard)
    assert scorecard.scorecard_kind == "NODE_INTELLIGENCE"
    assert scorecard.accuracy == 1.0
    assert scorecard.macro_f1 == 1.0
    assert scorecard.mae >= 0.0
    assert scorecard.rmse >= 0.0
    assert len(preds) == 2

    if not GraphPFNAdapter.is_available():
        probe = GraphPFNAdapter().probe()
        assert probe["available"] is False
        assert probe["status"] == "ENGINE_UNAVAILABLE"
        with pytest.raises(NodeEngineUnavailableError, match="ENGINE_UNAVAILABLE"):
            GraphPFNAdapter().evaluate(dataset)


def test_p6_lightrag_dual_level_retrieval_and_scorecard_separation(tmp_path: Path) -> None:
    proj = _build_p6_projection(tmp_path)
    dataset = DocumentRetrievalDataset(
        dataset_id="p6-doc-ds",
        scope=proj.manifest.scope,
        projection=proj,
        queries=(
            DocumentQuerySample(
                query_id="q-entity",
                query_text="AuthGateway TokenStore",
                mode="entity",
                relevant_source_ids=("doc-auth-1",),
            ),
            DocumentQuerySample(
                query_id="q-theme",
                query_text="billing compliance ledger",
                mode="theme",
                relevant_source_ids=("doc-bill-1", "doc-bill-2"),
            ),
            DocumentQuerySample(
                query_id="q-hybrid",
                query_text="SessionService security architecture",
                mode="hybrid",
                relevant_source_ids=("doc-auth-2",),
            ),
        ),
    )

    results, doc_scorecard = LightRAGPatternRetriever().evaluate(dataset, k=3)
    assert isinstance(doc_scorecard, DocumentScorecard)
    assert doc_scorecard.scorecard_kind == "DOCUMENT_LIGHTRAG"
    assert doc_scorecard.recall_at_k == 1.0
    assert doc_scorecard.evidence_traceability_rate == 1.0
    assert all(len(r.hits) > 0 and all(len(h.evidence) > 0 for h in r.hits) for r in results)

    ext_probe = LightRAGExternalProbe.probe_runtime()
    if not ext_probe.available:
        assert ext_probe.error_code == "ENGINE_UNAVAILABLE"

    # Verify strict separation of Node vs Document vs Link scorecards
    node_fields = set(NodeScorecard.model_fields)
    doc_fields = set(DocumentScorecard.model_fields)
    link_fields = set(CandidateBenchmarkSummary.model_fields)
    assert "macro_f1" in node_fields and "macro_f1" not in doc_fields and "macro_f1" not in link_fields
    assert "evidence_traceability_rate" in doc_fields and "evidence_traceability_rate" not in node_fields
    assert "mean_mrr" in link_fields and "mean_mrr" not in node_fields and "mean_mrr" not in doc_fields
