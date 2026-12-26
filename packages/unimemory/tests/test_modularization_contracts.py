"""Direct import and contract tests for newly extracted UniMemory submodules."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from unimemory import engine as engine_module
from unimemory import semantic as semantic_module
from unimemory import semantic_neighborhood
from unimemory.db import init_db
from unimemory.engine_maintenance import (
    compute_doctor_report,
    rebuild_fts_index_records,
)
from unimemory.engine_pi_mixin import ProjectIntelligenceEngineMixin
from unimemory.project_intelligence import cli as pi_cli
from unimemory.project_intelligence import comparison as pi_comparison
from unimemory.project_intelligence import context_retriever
from unimemory.project_intelligence import engine as pi_engine
from unimemory.project_intelligence import global_approvals as pi_global_approvals
from unimemory.project_intelligence import traceability as pi_traceability
from unimemory.project_intelligence.cli_common import console as cli_console
from unimemory.project_intelligence.cli_common import open_project
from unimemory.project_intelligence.cli_doctor import run_upis_doctor
from unimemory.project_intelligence.cli_proposals import proposal_app
from unimemory.project_intelligence.comparison_builders import (
    build_comparison_entry,
    build_comparison_explanation,
    build_comparison_payload,
    resolve_existing_knowledge,
)
from unimemory.project_intelligence.context_graph import (
    DEPENDENCY_PREDICATES,
    project_scoped_triplets,
    traverse_project_graph,
)
from unimemory.project_intelligence.context_history import (
    explain_decision_history_timeline,
    gather_historical_context,
)
from unimemory.project_intelligence.engine_queries import (
    compute_diagnostics,
    get_project_state_rows,
)
from unimemory.project_intelligence.global_provenance import (
    GlobalGovernanceError,
    aggregate_approval_operation_id,
    aggregate_approval_scope,
    aggregate_source_revision_from_connection,
)
from unimemory.project_intelligence.global_schema import init_global_schema
from unimemory.project_intelligence.resolution import EntityResolver
from unimemory.project_intelligence.sync_pipeline import (
    chunk_large_text,
    source_id,
)
from unimemory.project_intelligence.traceability_helpers import (
    CANONICAL_TRACEABILITY_STATES,
    classify_traceability_state,
    is_test_path,
    norm_tokens,
)
from unimemory.semantic_sync import (
    export_semantic_jsonl,
    import_semantic_jsonl,
)


def test_modularized_all_exports() -> None:
    for mod, expected in [
        (semantic_module, ("NeighborhoodQueryResult", "SemanticGraphManager")),
        (pi_engine, ("ProjectIntelligenceEngine", "SUPPORTED_EXTENSIONS", "IGNORED_DIRS")),
        (engine_module, ("UniMemoryEngine", "get_engine")),
        (pi_cli, ("upis_app", "context_app", "proposal_app", "doctor_cmd")),
        (context_retriever, ("ProjectContextAssembler", "SCORING_VERSION")),
        (pi_traceability, ("CANONICAL_TRACEABILITY_STATES", "ENGINE_VERSION", "RequirementTraceabilityEngine")),
        (pi_comparison, ("ChangeClassification", "PlanComparator")),
        (pi_global_approvals, ("GlobalApprovalsMixin", "GlobalGovernanceError", "PERMITTED_GLOBAL_CATEGORIES")),
    ]:
        exported = getattr(mod, "__all__", [])
        for symbol in expected:
            assert symbol in exported
            assert hasattr(mod, symbol)


def test_semantic_submodules_contracts(tmp_path: Path) -> None:
    db_path = tmp_path / "sem.db"
    conn = init_db(db_path)
    try:
        identity = semantic_neighborhood.compute_database_identity(conn)
        assert str(db_path.resolve()) in identity

        scores = semantic_neighborhood.compute_hipporag_pagerank_scores(
            ["Alpha"],
            [("Alpha", "Beta", 1.0), ("Beta", "Gamma", 0.5)],
            top_k=2,
        )
        assert scores and scores[0][0] == "Beta"

        cache: OrderedDict = OrderedDict()
        assert semantic_neighborhood.query_local_neighborhood(conn, cache, 4, []) == []

        out_jsonl = tmp_path / "facts.jsonl"
        assert export_semantic_jsonl(conn, out_jsonl) == 0
        assert import_semantic_jsonl(conn, tmp_path / "missing.jsonl") == {
            "imported": 0,
            "skipped_duplicates": 0,
        }
    finally:
        conn.close()


def test_project_intelligence_engine_submodules_contracts(tmp_path: Path) -> None:
    sid = source_id("proj_a", "README.md")
    assert sid.startswith("src-")
    assert chunk_large_text("hello", max_chars=10) == ["hello"]

    conn = init_db(tmp_path / "pi.db")
    try:
        diag = compute_diagnostics(conn, project_scope="proj_a")
        assert diag["sources_registered"] == 0
        assert get_project_state_rows(conn, "proj_a") == []
    finally:
        conn.close()


def test_engine_submodules_contracts(tmp_path: Path) -> None:
    assert hasattr(ProjectIntelligenceEngineMixin, "recall_project_context")
    db_path = tmp_path / "eng.db"
    conn = init_db(db_path)
    try:
        report = compute_doctor_report(
            conn,
            db_path,
            active_beacon=None,
            um_pie_diag={"sources_registered": 0},
        )
        assert report["is_healthy"] is True
        counts = rebuild_fts_index_records(conn)
        assert counts["semantic"] == 0
    finally:
        conn.close()


def test_cli_submodules_contracts() -> None:
    assert cli_console is not None
    assert callable(open_project)
    assert proposal_app.info.name == "proposal"
    assert callable(run_upis_doctor)


def test_context_submodules_contracts(tmp_path: Path) -> None:
    assert "DEPENDS_ON" in DEPENDENCY_PREDICATES
    conn = init_db(tmp_path / "ctx.db")
    try:
        scoped = project_scoped_triplets(conn, "proj_a", set())
        assert scoped == []
        triplets, paths = traverse_project_graph(
            [],
            set(),
            set(),
            {},
            lambda _kid, _delta, _reason: None,
            max_graph_hops=2,
            max_graph_edges=10,
        )
        assert triplets == [] and paths == []

        assert gather_historical_context(conn, "proj_a", set()) == []
        timeline = explain_decision_history_timeline(
            conn,
            EntityResolver(conn),
            "proj_a",
            "MissingEntity",
        )
        assert timeline["revision_count"] == 0
    finally:
        conn.close()


def test_traceability_comparison_and_provenance_submodules_contracts(tmp_path: Path) -> None:
    assert "COMPLETE" in CANONICAL_TRACEABILITY_STATES
    assert is_test_path("tests/test_example.py") is True
    assert is_test_path("src/app/service.py") is False
    assert "service" in norm_tokens("The Service for Auth")

    state, quality, _action = classify_traceability_state(
        has_mapping_ambiguity=False,
        failed_evidence=False,
        is_stale=False,
        stale_reasons=[],
        is_underspecified=False,
        arch_elements={"Arch"},
        modules={"Mod"},
        implementation_files={"src/mod.py"},
        tests={"tests/test_mod.py"},
        impl_status="IMPLEMENTED",
        ver_status="VERIFIED",
        is_partial_impl=False,
        has_impl=True,
        has_test=True,
        has_verified=True,
        plan_status="APPROVED",
    )
    assert state == "COMPLETE" and quality == "EXPLICIT"

    payload = build_comparison_payload(
        plan_status="APPROVED",
        impl_status="NOT_STARTED",
        ver_status="NOT_VERIFIED",
        metadata={},
    )
    entry = build_comparison_entry(
        order_idx=0,
        entity_type="Requirement",
        canonical_name="ReqAlpha",
        description="Alpha",
        classification="ADDITION",
        recommended_operation="ADD",
        provenance={"relative_path": "plan.md"},
        confidence=0.95,
        certainty="EXPLICIT",
        evidence=["New item"],
        payload=payload,
    )
    impact, explanation = build_comparison_explanation(
        relative_path="plan.md",
        source_category="APPROVED_PLAN",
        source_version_id="v1",
        content_hash="abcdef1234567890",
        compared_items=[entry],
        conflicts=[],
        supersessions=[],
        unresolved_items=[],
        auth_warnings=[],
    )
    assert impact == "I2"
    assert "1 addition(s)" in explanation["why_change_needed"]

    conn = init_db(tmp_path / "cmp.db")
    try:
        assert resolve_existing_knowledge(
            conn,
            project_scope="proj_a",
            canonical_name="Missing",
            as_of_valid_at=None,
            as_of_tx_at=None,
        ) == []
    finally:
        conn.close()

    gconn = init_db(tmp_path / "glob.db")
    try:
        init_global_schema(gconn)
        rev = aggregate_source_revision_from_connection(gconn)
        assert len(rev) == 64
        scope = aggregate_approval_scope("agg-1", rev)
        op_id = aggregate_approval_operation_id(scope, operation_type="GLOBAL_AGGREGATE_PROJECTION")
        assert op_id.startswith("global.aggregate.global_aggregate_projection:")
        assert issubclass(GlobalGovernanceError, PermissionError)
    finally:
        gconn.close()
