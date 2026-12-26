"""
UPIS Phase 4 Acceptance Tests — 7-Layer Hybrid Retrieval, ProjectContext,
Historical Reasoning, Conflict Awareness, and Zero Cross-Project Leakage.
"""

from __future__ import annotations

import os
import time
from datetime import UTC, datetime
from pathlib import Path

from unimemory.project_intelligence import ProjectRegistry


def _stage_approve_integrate(eng, project_scope: str, project_root: Path, rel_path: str) -> dict:
    prop = eng.stage_knowledge_proposal(
        project_scope=project_scope,
        project_root=project_root,
        relative_path=rel_path,
    )
    if prop["lifecycle_status"] == "PENDING_APPROVAL":
        eng.decide_knowledge_proposal(
            proposal_id=prop["proposal_id"],
            project_scope=project_scope,
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
            rationale=f"Approved {rel_path}",
        )
    return eng.integrate_knowledge_proposal(
        proposal_id=prop["proposal_id"],
        project_scope=project_scope,
        project_root=project_root,
    )


def test_p4_disposable_global_db_env_active() -> None:
    """§B Global DB Protection: default env during tests points to disposable temp DB."""
    live_global = str(Path.home() / ".unicortex" / "brain_memory.db")
    assert os.environ.get("UNICORTEX_BRAIN_MEMORY_DB") != live_global


def test_p4_seven_layer_project_context_historical_and_conflict_awareness(tmp_path: Path) -> None:
    """7-layer retrieval + ProjectContext + decision history + conflict/truth separation."""
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_root = tmp_path / "uniretail"
    (proj_root / "docs").mkdir(parents=True)
    (proj_root / "src").mkdir(parents=True)
    registry.register_project("uniretail", proj_root, "UniRetail")

    # 1. Seed LegacyTaxModule (v1) & Invoice architecture
    (proj_root / "docs" / "legacy_tax.md").write_text(
        "---\ntitle: LegacyTaxModule\nproject: UniRetail\nmodule: LegacyTaxModule\n"
        "status: APPROVED\napproved_by: founder\ndocument_type: ARCHITECTURE\n---\n"
        "# Components\n- LegacyTaxModule: Float-based tax estimator.\n",
        encoding="utf-8",
    )
    (proj_root / "docs" / "invoice_arch.md").write_text(
        "---\ntitle: Invoice Architecture\nproject: UniRetail\nmodule: InvoiceEngine\n"
        "status: APPROVED\napproved_by: founder\ndocument_type: ARCHITECTURE\n"
        "depends_on: [TaxCalculator, LedgerWriter]\n---\n"
        "# Requirements\n"
        "1. REQ-INV-01: TaxCalculator — Integer-paise GST calculator; depends on LedgerWriter.\n"
        "2. REQ-INV-02: LedgerWriter — Double-entry balanced ledger journal writer.\n",
        encoding="utf-8",
    )
    (proj_root / "docs" / "tax_adr.md").write_text(
        "---\ntitle: TaxCalculatorADR\nproject: UniRetail\nstatus: APPROVED\napproved_by: founder\n"
        "document_type: ADR\nsupersedes: LegacyTaxModule\n---\n"
        "# ArchitectureDecisions\n"
        "- ADR: TaxCalculator — Enforce Law ACC-001 integer paise arithmetic across GST computation.\n",
        encoding="utf-8",
    )

    eng = registry.open_project_engine("uniretail")
    try:
        _stage_approve_integrate(eng, "uniretail", proj_root, "docs/legacy_tax.md")
        t_before_supersession = datetime.now(UTC).isoformat()
        time.sleep(0.02)

        _stage_approve_integrate(eng, "uniretail", proj_root, "docs/invoice_arch.md")
        eng.semantic.register_alias("GSTCalc", "TaxCalculator")

        # Promote TaxCalculator via TaxCalculatorADR superseding LegacyTaxModule
        # First update tax_adr to avoid duplicate entity collision vs invoice_arch by using new module name or distinct source
        (proj_root / "docs" / "tax_adr2.md").write_text(
            "---\ntitle: PaiseTaxADR\nproject: UniRetail\nstatus: APPROVED\napproved_by: founder\n"
            "document_type: ADR\nsupersedes: LegacyTaxModule\n---\n"
            "# ArchitectureDecisions\n"
            "- ADR: PaiseTaxEngine — Replace LegacyTaxModule with integer paise TaxCalculator engine.\n",
            encoding="utf-8",
        )
        _stage_approve_integrate(eng, "uniretail", proj_root, "docs/tax_adr2.md")
        eng.store_fact("InvoiceEngine", "DEPENDS_ON", "TaxCalculator")
        eng.store_fact("TaxCalculator", "DEPENDS_ON", "LedgerWriter")

        # Add conflicting draft + ambiguous spec via UM-PIE sync so open conflict & unresolved coexist
        (proj_root / "docs" / "draft_override.md").write_text(
            "---\ntitle: DraftOverride\nstatus: DRAFT\n---\n"
            "# Requirements\n1. REQ-INV-01: TaxCalculator — Draft override replacing TaxCalculator.\n",
            encoding="utf-8",
        )
        (proj_root / "docs" / "ambig.md").write_text(
            "---\ntitle: AmbiguousInvoice\nstatus: PROPOSED\n---\n"
            "# Requirements\n1. REQ-INV-09: TaxCalculatorAudit — Add audit fields TBD etc.\n",
            encoding="utf-8",
        )
        (proj_root / "src" / "invoice_engine.py").write_text("class InvoiceEngine:\n    pass\n", encoding="utf-8")
        eng.sync_project_knowledge(proj_root, project_scope="uniretail")
        # Trigger pending fuzzy entity candidate
        eng.resolve_project_entity("uniretail", "TaxCalculatr")

        # Query structured context via Phase 4 7-layer assembler
        ctx = eng.recall_project_context(
            project_scope="uniretail",
            query="UniRetail TaxCalculator invoice workflow TaxCalculatr TaxCalculatorAudit",
            top_k=10,
        )
        assert ctx.project_id == "uniretail"
        assert ctx.scoring_version == "upis-det-rank-v1.0"
        names = {e.canonical_name for e in ctx.selected_entities}
        assert "TaxCalculator" in names
        assert "LedgerWriter" in names or any(p.target == "LedgerWriter" for p in ctx.dependency_paths)

        # Dependency paths (upstream InvoiceEngine -> TaxCalculator, downstream TaxCalculator -> LedgerWriter)
        assert any(p.source == "InvoiceEngine" and p.target == "TaxCalculator" for p in ctx.dependency_paths)
        assert any(p.source == "TaxCalculator" and p.target == "LedgerWriter" for p in ctx.dependency_paths)

        # Open conflicts, unresolved ambiguous knowledge, and pending entity candidate surfaced
        assert any(c["conflict_type"] == "AUTHORITY_VIOLATION" for c in ctx.conflicts)
        assert any(u["kind"] == "AMBIGUOUS_KNOWLEDGE" for u in ctx.unresolved_items)
        assert any(u["kind"] == "PENDING_ENTITY_CANDIDATE" for u in ctx.unresolved_items)

        # Truth vs Relevance: unverified items still report truth warnings cleanly
        assert any("verification_status=NOT_VERIFIED" in w for w in ctx.retrieval_warnings)
        assert len(ctx.provenance) >= 1
        assert len(ctx.relevant_documents) >= 1

        # Deterministic repeatability across identical calls
        ctx2 = eng.recall_project_context(
            project_scope="uniretail",
            query="UniRetail TaxCalculator invoice workflow TaxCalculatr TaxCalculatorAudit",
            top_k=10,
        )
        assert [(e.knowledge_id, e.retrieval_score) for e in ctx.selected_entities] == [
            (e.knowledge_id, e.retrieval_score) for e in ctx2.selected_entities
        ]

        # Bitemporal historical recall (L5) reconstructs LegacyTaxModule BEFORE supersession
        hist_ctx = eng.recall_project_context(
            project_scope="uniretail",
            query="LegacyTaxModule",
            as_of_tx_at=t_before_supersession,
        )
        assert any(e.canonical_name == "LegacyTaxModule" and e.plan_status == "APPROVED" for e in hist_ctx.selected_entities)

        # Explain "Why did PaiseTaxEngine / LegacyTaxModule change?"
        explanation = eng.explain_project_decision("uniretail", "PaiseTaxEngine")
        assert explanation["resolved_canonical_name"] == "PaiseTaxEngine"
        assert any(p["canonical_name"] == "LegacyTaxModule" for p in explanation["superseded_predecessors"])
        assert any(t["kind"] == "PROPOSAL_DECISION" for t in explanation["timeline"])
    finally:
        eng.close()


def test_p4_zero_cross_project_leakage_even_with_shared_triplets_and_bounds(tmp_path: Path) -> None:
    """Safeguard #2 + Bounded traversal + Global semantic_triplets namespace leak protection."""
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_a = tmp_path / "alpha"
    proj_b = tmp_path / "beta"
    proj_a.mkdir()
    proj_b.mkdir()
    (proj_a / "A.md").write_text(
        "---\ntitle: AlphaCore\nstatus: APPROVED\napproved_by: founder\n---\n"
        "# Features\n- AlphaSecretVault: Alpha secret key.\n",
        encoding="utf-8",
    )
    (proj_b / "B.md").write_text(
        "---\ntitle: BetaCore\nstatus: APPROVED\napproved_by: founder\n---\n"
        "# Modules\n- Node0: Chain root depends on Node1.\n",
        encoding="utf-8",
    )

    registry.register_project("alpha", proj_a)
    registry.register_project("beta", proj_b)

    eng_a = registry.open_project_engine("alpha")
    eng_b = registry.open_project_engine("beta")
    try:
        eng_a.sync_project_knowledge(proj_a, project_scope="alpha")
        eng_b.sync_project_knowledge(proj_b, project_scope="beta")

        # Adversarial injection into Beta's SQLite DB simulating another project's um_pie provenance & GLOBAL FTS row
        eng_b.semantic.add_fact(
            "AlphaSecretVault",
            "DEPENDS_ON",
            "AlphaHSM",
            provenance="um_pie:alpha:src-fake",
        )
        eng_b.conn.execute(
            """
            INSERT INTO memory_fts (doc_id, tier_name, entity_key, content_text, project)
            VALUES ('pk-leak', 'project_knowledge', 'AlphaSecretVault', 'AlphaSecretVault leaked', 'GLOBAL')
            """
        )
        eng_b.conn.commit()

        # Query Beta for Alpha's secret -> ZERO leakage across entities, triplets, or FTS
        ctx_b = eng_b.recall_project_context(project_scope="beta", query="AlphaSecretVault")
        assert ctx_b.selected_entities == []
        assert all(tr["provenance"] != "um_pie:alpha:src-fake" for tr in ctx_b.module_relationships)

        # Bounded graph traversal test in Beta (10-node chain with max_graph_hops=2, max_graph_edges=4)
        for i in range(8):
            eng_b.semantic.add_fact(f"Node{i}", "DEPENDS_ON", f"Node{i+1}", provenance="um_pie:beta:chain")
        bounded_ctx = eng_b.recall_project_context(
            project_scope="beta",
            query="Node0",
            max_graph_hops=2,
            max_graph_edges=4,
        )
        assert len(bounded_ctx.module_relationships) <= 4
        assert all(p.hop_distance <= 2 for p in bounded_ctx.dependency_paths)
    finally:
        eng_a.close()
        eng_b.close()
