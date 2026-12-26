"""
UPIS Phase 5 Acceptance, Adversarial, Metamorphic, Isolation, and Performance Tests:
- Deterministic Change Impact Engine (10 canonical dimensions, I0-I5, bounded traversal, unknown != I0)
- Dry-Run Architecture Simulation (cycles, boundary checks, invariants, persistent_mutation=False)
- Requirement-to-Code-to-Test Traceability (all 9 canonical states, orphans, stale, superseded refs)
- Cross-Project Isolation, Determinism, Non-Mutation Proof, and Synthetic Graph Benchmarks
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from unimemory.codebase_vfs import CodebaseVFSManager
from unimemory.db import db_transaction
from unimemory.engine import UniMemoryEngine
from unimemory.project_intelligence import (
    CANONICAL_10_DIMENSIONS,
    CANONICAL_TRACEABILITY_STATES,
    ProjectRegistry,
)
from unimemory.project_intelligence.impact import ChangeImpactEngine
from unimemory.project_intelligence.impact_models import _ImpactGraphMixin, _max_sev
from unimemory.project_intelligence.impact_simulation import _ImpactSimulationMixin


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


def _db_table_digest(conn: sqlite3.Connection) -> str:
    """Compute canonical digest of all mutable knowledge/graph/proposal tables to prove non-mutation."""
    tables = (
        "project_knowledge",
        "project_sources",
        "project_source_versions",
        "semantic_triplets",
        "project_conflicts",
        "knowledge_proposals",
        "approval_records",
        "proposal_operations",
        "entity_resolution_candidates",
        "procedural_invariants",
    )
    h = hashlib.sha256()
    for tbl in tables:
        rows = conn.execute(f"SELECT * FROM {tbl} ORDER BY rowid ASC").fetchall()
        h.update(tbl.encode())
        for r in rows:
            h.update(json.dumps([r[k] for k in r.keys()], sort_keys=True, default=str).encode())
    return h.hexdigest()


def test_p5_impact_direct_indirect_10_dimensions_all_inputs(tmp_path: Path) -> None:
    """Verify 10 canonical dimensions, direct/indirect separation, provenance, and all 6 input types."""
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_root = tmp_path / "billing_app"
    (proj_root / "docs").mkdir(parents=True)
    (proj_root / "src").mkdir(parents=True)
    (proj_root / "tests").mkdir(parents=True)
    registry.register_project("billing_app", proj_root, "BillingApp")

    (proj_root / "docs" / "arch.md").write_text(
        "---\n"
        "title: BillingArchitecture\n"
        "project: BillingApp\n"
        "module: BillingCore\n"
        "status: APPROVED\n"
        "approved_by: founder\n"
        "document_type: ARCHITECTURE\n"
        "depends_on: [LedgerEngine, SecurityGuard]\n"
        "---\n"
        "# Modules\n"
        "- Module: BillingCore — Core billing orchestration.\n"
        "- Module: LedgerEngine — SQLite double-entry integer paise ledger persistence.\n"
        "- Module: SecurityGuard — Auth and symlink confinement trust boundary.\n"
        "# Interfaces\n"
        "- Interface: InvoiceAPI — REST/RPC invoice interface exposed by BillingCore.\n"
        "# Requirements\n"
        "1. REQ-101: BillingInvoice — Generate tax invoices backed by LedgerEngine.\n"
        "# Constraints\n"
        "- Constraint: INV-PAISE-01 — No floating point money; strict Law ACC-001 enforcement.\n",
        encoding="utf-8",
    )
    (proj_root / "src" / "billing_core.py").write_text(
        '"""REQ-101 BillingInvoice implementation."""\n'
        "class InvoiceExecutionWorker:\n"
        '    """BillingCore workflow implementation."""\n'
        "    pass\n",
        encoding="utf-8",
    )
    (proj_root / "tests" / "test_billing_core.py").write_text(
        '"""Tests for BillingCore REQ-101."""\n'
        "def test_billing_invoice_generation():\n"
        "    assert True\n",
        encoding="utf-8",
    )

    eng = registry.open_project_engine("billing_app")
    try:
        _stage_approve_integrate(eng, "billing_app", proj_root, "docs/arch.md")
        _stage_approve_integrate(eng, "billing_app", proj_root, "src/billing_core.py")
        _stage_approve_integrate(eng, "billing_app", proj_root, "tests/test_billing_core.py")
        CodebaseVFSManager(eng.conn).index_project("billing_app", proj_root)

        with db_transaction(eng.conn, immediate=True):
            # Mark INV-PAISE-01 as BLOCK_BUILD and add multi-hop links to InvoiceAPI & DownStreamReport
            eng.conn.execute(
                """
                UPDATE project_knowledge
                SET metadata_json = json_set(COALESCE(metadata_json, '{}'), '$.enforcement', 'BLOCK_BUILD')
                WHERE project_scope = 'billing_app' AND canonical_name = 'INV-PAISE-01'
                """
            )
            eng.semantic.add_fact(
                subject="BillingCore",
                predicate="DEPENDS_ON",
                target_object="LedgerEngine",
                provenance="um_pie:billing_app:docs/arch.md",
                authority="ARCHITECTURE",
            )
            eng.semantic.add_fact(
                subject="InvoiceAPI",
                predicate="INTERFACE_EXPOSED_BY_MODULE",
                target_object="BillingCore",
                provenance="um_pie:billing_app:docs/arch.md",
                authority="ARCHITECTURE",
            )
            eng.semantic.add_fact(
                subject="DownstreamExporter",
                predicate="DEPENDS_ON",
                target_object="LedgerEngine",
                provenance="um_pie:billing_app:docs/arch.md",
                authority="ARCHITECTURE",
            )
            eng.semantic.add_fact(
                subject="LedgerEngine",
                predicate="REQUIRES",
                target_object="INV-PAISE-01",
                provenance="um_pie:billing_app:docs/arch.md",
                authority="ARCHITECTURE",
            )
            eng.semantic.add_fact(
                subject="BillingCore",
                predicate="IMPLEMENTS",
                target_object="BillingInvoice",
                provenance="um_pie:billing_app:docs/arch.md",
                authority="ARCHITECTURE",
            )

        # Verify impact starting from BillingCore
        report = eng.analyze_change_impact(
            project_scope="billing_app",
            input_type="entity",
            input_reference="BillingCore",
            max_depth=4,
        )
        assert report.project_id == "billing_app"
        assert report.engine_version == "upis-impact-v1.0"
        assert [d.dimension for d in report.impact_dimensions] == list(CANONICAL_10_DIMENSIONS)
        assert len(report.impact_dimensions) == 10
        assert report.severity == "I5"  # BLOCK_BUILD invariant INV-PAISE-01 reached transitively
        assert "INV-PAISE-01" in report.impacted_invariants
        assert "BillingCore" in report.impacted_modules
        assert "LedgerEngine" in report.impacted_modules
        assert "InvoiceAPI" in report.impacted_interfaces
        assert "BillingInvoice" in report.impacted_requirements
        assert any("billing_core.py" in f for f in report.impacted_implementation_files)
        assert len(report.direct_impacts) >= 1
        assert len(report.indirect_impacts) >= 1
        assert all(r.classification == "DIRECT" and r.depth == 1 for r in report.direct_impacts)
        assert all(r.classification == "INDIRECT" and r.depth >= 2 for r in report.indirect_impacts)
        assert all(r.provenance and r.evidence_source for r in report.direct_impacts + report.indirect_impacts)

        # Verify other supported input types: requirement, interface_change, plan_text, document(.json), proposal_id
        r_req = eng.analyze_change_impact(project_scope="billing_app", input_type="requirement", input_reference="REQ-101")
        assert "BillingInvoice" in r_req.impacted_requirements

        r_iface = eng.analyze_change_impact(project_scope="billing_app", input_type="interface_change", input_reference="InvoiceAPI")
        assert "InvoiceAPI" in r_iface.impacted_interfaces

        r_plan = eng.analyze_change_impact(
            project_scope="billing_app",
            input_type="plan_text",
            input_reference="docs/patch.md",
            raw_content="# Modules\n- Module: BillingCore — Update tax hook.\n",
        )
        assert "BillingCore" in r_plan.impacted_modules

        r_json = eng.analyze_change_impact(
            project_scope="billing_app",
            input_type="document",
            input_reference="reports/impl.json",
            raw_content=json.dumps({"target": "BillingCore", "summary": "Updated core"}),
        )
        assert "BillingCore" in r_json.impacted_modules

        prop_id = eng.conn.execute(
            "SELECT proposal_id FROM knowledge_proposals WHERE project_scope = 'billing_app' LIMIT 1"
        ).fetchone()["proposal_id"]
        r_prop = eng.analyze_change_impact(
            project_scope="billing_app",
            input_type="proposal_id",
            input_reference=prop_id,
        )
        assert r_prop.project_id == "billing_app"
        assert len(r_prop.impact_dimensions) == 10
    finally:
        eng.close()


def test_p5_impact_bounds_cycles_unknown_never_i0_and_isolated_i0(tmp_path: Path) -> None:
    """Verify bounded traversal limits, cycle handling, unknown != I0 rule, and true I0 leaf."""
    db_path = tmp_path / "bounds.db"
    eng = UniMemoryEngine(db_path=db_path)
    proj_root = tmp_path / "proj"
    (proj_root / "docs").mkdir(parents=True)

    (proj_root / "docs" / "graph.md").write_text(
        "---\ntitle: ChainGraph\nproject: proj\nmodule: ModA\n"
        "status: APPROVED\napproved_by: founder\ndocument_type: ARCHITECTURE\n"
        "depends_on: [ModB]\n---\n"
        "# Modules\n"
        "- Module: ModA — Depends on ModB.\n"
        "- Module: ModB — Depends on ModC.\n"
        "- Module: ModC — Cycle back to ModA.\n"
        "# Components\n"
        "- Component: IsolatedLeaf — Self-contained utility with zero dependents.\n",
        encoding="utf-8",
    )
    try:
        _stage_approve_integrate(eng, "proj", proj_root, "docs/graph.md")
        with db_transaction(eng.conn, immediate=True):
            sem = eng.semantic
            sem.add_fact("ModB", "DEPENDS_ON", "ModC", provenance="um_pie:proj:docs/graph.md", authority="ARCHITECTURE")
            sem.add_fact("ModC", "DEPENDS_ON", "ModA", provenance="um_pie:proj:docs/graph.md", authority="ARCHITECTURE")

        # 1. Unknown entity MUST NOT be I0 -> I5 & UNRESOLVED
        r_unk = eng.analyze_change_impact(project_scope="proj", input_type="entity", input_reference="DoesNotExist")
        assert r_unk.severity == "I5"
        assert r_unk.evidence_quality == "UNRESOLVED"
        assert r_unk.analysis_completeness == "INCOMPLETE"

        # 2. Invalid input type & empty project -> I5
        r_bad = eng.analyze_change_impact(project_scope="proj", input_type="bogus", input_reference="ModA")
        assert r_bad.severity == "I5"
        assert r_bad.analysis_completeness == "INVALID_INPUT"

        r_no_proj = eng.analyze_change_impact(project_scope="missing_proj", input_type="entity", input_reference="ModA")
        assert r_no_proj.severity == "I5"
        assert r_no_proj.analysis_completeness == "INCOMPLETE"

        # 3. Cycle detection without infinite recursion -> I4+
        r_cyc = eng.analyze_change_impact(project_scope="proj", input_type="entity", input_reference="ModA", max_depth=4)
        assert r_cyc.metrics["cycles_encountered"] >= 1
        assert r_cyc.severity in ("I4", "I5")

        # 4. Tight bound max_depth=1 -> INCOMPLETE + warning + severity I5 (unknown truncated != I0)
        r_tight = eng.analyze_change_impact(project_scope="proj", input_type="entity", input_reference="ModA", max_depth=1)
        assert r_tight.analysis_completeness == "INCOMPLETE"
        assert r_tight.severity == "I5"
        assert any("MAX_DEPTH_REACHED" in lim for lim in r_tight.limitations)

        # 5. Isolated clean leaf with no constraints -> COMPLETE (non-empty impact dimension or I0/I1)
        with db_transaction(eng.conn, immediate=True):
            # Mark IsolatedLeaf verified and ensure zero edges touch it
            eng.conn.execute(
                "UPDATE project_knowledge SET verification_status = 'VERIFIED' WHERE canonical_name = 'IsolatedLeaf'"
            )
            # Clear Mod/Component edges if extractor added MODULE_CONTAINS_COMPONENT for IsolatedLeaf
            eng.conn.execute(
                "DELETE FROM semantic_triplets WHERE subject = 'IsolatedLeaf' OR object = 'IsolatedLeaf'"
            )
        r_leaf = eng.analyze_change_impact(project_scope="proj", input_type="entity", input_reference="IsolatedLeaf")
        assert r_leaf.analysis_completeness == "COMPLETE"
        assert r_leaf.direct_impacts == []
        assert r_leaf.indirect_impacts == []
        assert r_leaf.severity in ("I0", "I1", "I2")
    finally:
        eng.close()


def test_p5_dry_run_simulation_cycles_boundaries_invariants_and_non_mutation(tmp_path: Path) -> None:
    """Verify dry-run simulation modes, cycle introduction, boundaries, invariants, and 0-byte DB mutation."""
    db_path = tmp_path / "sim.db"
    eng = UniMemoryEngine(db_path=db_path)
    proj_root = tmp_path / "proj_sim"
    (proj_root / "docs").mkdir(parents=True)
    (proj_root / "docs" / "base.md").write_text(
        "---\ntitle: SimBase\nproject: proj_sim\nmodule: CoreMod\n"
        "status: APPROVED\napproved_by: founder\ndocument_type: ARCHITECTURE\n"
        "depends_on: [StorageMod]\n---\n"
        "# Modules\n"
        "- Module: CoreMod — Core engine.\n"
        "- Module: StorageMod — Local storage engine.\n"
        "# Constraints\n"
        "- Constraint: NO_NETWORK_DEP — Must not depend on CloudSync.\n",
        encoding="utf-8",
    )
    try:
        _stage_approve_integrate(eng, "proj_sim", proj_root, "docs/base.md")
        with db_transaction(eng.conn, immediate=True):
            eng.conn.execute(
                """
                UPDATE project_knowledge
                SET metadata_json = json_set(COALESCE(metadata_json, '{}'), '$.owner_module', 'PlatformTeam')
                WHERE project_scope = 'proj_sim' AND canonical_name = 'CoreMod'
                """
            )
            eng.conn.execute(
                """
                UPDATE project_knowledge
                SET metadata_json = json_set(COALESCE(metadata_json, '{}'), '$.enforcement', 'BLOCK_BUILD')
                WHERE project_scope = 'proj_sim' AND canonical_name = 'NO_NETWORK_DEP'
                """
            )

        digest_before = _db_table_digest(eng.conn)

        # 1. Compatible change
        sim_ok = eng.simulate_architecture_change(
            project_scope="proj_sim",
            proposed_changes={
                "proposed_modules": [{"name": "AnalyticsMod"}],
                "proposed_dependencies": [{"source": "AnalyticsMod", "target": "StorageMod", "predicate": "DEPENDS_ON"}],
            },
        )
        assert sim_ok.simulation_mode == "DRY_RUN"
        assert sim_ok.persistent_mutation is False
        assert sim_ok.result_classification == "COMPATIBLE"

        # 2. Newly introduced cycle (StorageMod -> CoreMod when CoreMod -> StorageMod exists)
        sim_cyc = eng.simulate_architecture_change(
            project_scope="proj_sim",
            proposed_changes={
                "proposed_dependencies": [{"source": "StorageMod", "target": "CoreMod", "predicate": "DEPENDS_ON"}],
            },
        )
        assert sim_cyc.simulation_mode == "DRY_RUN"
        assert sim_cyc.persistent_mutation is False
        assert sim_cyc.result_classification == "INCOMPATIBLE"
        assert any(c.status == "NEWLY_INTRODUCED" for c in sim_cyc.detected_cycles)

        # 3. Cross-project boundary violation & ownership conflict
        sim_bnd = eng.simulate_architecture_change(
            project_scope="proj_sim",
            proposed_changes={
                "proposed_modules": [{"name": "RogueMod", "project_scope": "other_project"}],
                "proposed_dependencies": [{"source": "CoreMod", "target": "ExtAPI", "target_project": "other_project"}],
                "proposed_ownership": [{"entity": "CoreMod", "new_owner": "RogueTeam"}],
            },
        )
        assert sim_bnd.result_classification == "INCOMPATIBLE"
        assert len(sim_bnd.boundary_violations) == 3

        # 4. Invariant violation (Must not depend on CloudSync + explicit invariant breach)
        sim_inv = eng.simulate_architecture_change(
            project_scope="proj_sim",
            proposed_changes={
                "proposed_modules": [{"name": "CloudSync"}],
                "proposed_dependencies": [{"source": "CoreMod", "target": "CloudSync"}],
                "proposed_invariants": [{"invariant_id": "LAW-000", "violated": True, "details": "Shortcut detected"}],
            },
        )
        assert sim_inv.result_classification == "INCOMPATIBLE"
        assert len(sim_inv.invariant_violations) >= 2

        # 5. Missing evidence / ungrounded node -> INDETERMINATE (never COMPATIBLE)
        sim_ind = eng.simulate_architecture_change(
            project_scope="proj_sim",
            proposed_changes={
                "proposed_dependencies": [{"source": "GhostNodeA", "target": "GhostNodeB"}],
            },
        )
        assert sim_ind.result_classification == "INDETERMINATE"

        # 6. Also run change impact + traceability before re-hashing DB
        _ = eng.analyze_change_impact(project_scope="proj_sim", input_type="entity", input_reference="CoreMod")
        _ = eng.analyze_requirement_traceability(project_scope="proj_sim", project_root=proj_root)

        digest_after = _db_table_digest(eng.conn)
        assert digest_before == digest_after
    finally:
        eng.close()


def test_p5_traceability_all_9_states_orphans_and_superseded_refs(tmp_path: Path) -> None:
    """Verify all 9 traceability states, orphan impl/tests, and active superseded reference detection."""
    db_path = tmp_path / "trace.db"
    eng = UniMemoryEngine(db_path=db_path)
    proj_root = tmp_path / "trace_proj"
    (proj_root / "docs").mkdir(parents=True)
    (proj_root / "src").mkdir(parents=True)
    (proj_root / "tests").mkdir(parents=True)

    (proj_root / "docs" / "reqs.md").write_text(
        "---\ntitle: TraceSpecs\nproject: trace_proj\nmodule: PayMod\n"
        "status: APPROVED\napproved_by: founder\ndocument_type: REQUIREMENT\n---\n"
        "# Modules\n"
        "- Module: PayMod — Payment processing module.\n"
        "# Requirements\n"
        "1. REQ-01: PayComplete — Full end-to-end payment implementation and verified tests.\n"
        "2. REQ-02: PayPartial — Partially implemented payout flow.\n"
        "3. REQ-03: PayMissingImpl — Future gift card requirement with no code.\n"
        "4. REQ-04: PayMissingTest — Implemented module without any linked tests.\n"
        "5. REQ-05: PayMissingVerif — Implemented and tested locally but unverified.\n"
        "6. REQ-06: PayFailed — Test verification failed assertion.\n"
        "7. REQ-07: PayStale — Code changed after last passing test run.\n"
        "8. REQ-08: PayAmbiguous — Ambiguous payment mapping.\n"
        "9. REQ-09: PayInsufficient — TBD vague draft requirement.\n",
        encoding="utf-8",
    )
    (proj_root / "src" / "pay_complete.py").write_text("class PayComplete:\n    pass\n", encoding="utf-8")
    (proj_root / "tests" / "test_pay_complete.py").write_text("def test_pay_complete():\n    assert True\n", encoding="utf-8")
    (proj_root / "src" / "pay_missing_test.py").write_text("class PayMissingTest:\n    pass\n", encoding="utf-8")
    (proj_root / "src" / "pay_missing_verif.py").write_text("class PayMissingVerif:\n    pass\n", encoding="utf-8")
    (proj_root / "tests" / "test_pay_missing_verif.py").write_text("def test_pmv():\n    assert True\n", encoding="utf-8")
    (proj_root / "src" / "pay_failed.py").write_text("class PayFailed:\n    pass\n", encoding="utf-8")
    (proj_root / "tests" / "test_pay_failed.py").write_text("def test_pf():\n    assert False\n", encoding="utf-8")
    (proj_root / "src" / "pay_stale.py").write_text("class PayStale:\n    pass\n", encoding="utf-8")
    (proj_root / "tests" / "test_pay_stale.py").write_text("def test_ps():\n    assert True\n", encoding="utf-8")
    # Orphans
    (proj_root / "src" / "orphan_helper.py").write_text("class OrphanHelper:\n    pass\n", encoding="utf-8")
    (proj_root / "tests" / "test_orphan_helper.py").write_text("def test_orphan():\n    assert True\n", encoding="utf-8")

    try:
        eng.project_intelligence.sync_project_knowledge(proj_root, "trace_proj")
        CodebaseVFSManager(eng.conn).index_project("trace_proj", proj_root)

        t_old = (datetime.now(UTC) - timedelta(hours=4)).isoformat()
        t_new = (datetime.now(UTC) - timedelta(minutes=5)).isoformat()

        with db_transaction(eng.conn, immediate=True):
            conn = eng.conn
            sem = eng.semantic

            # REQ-01 COMPLETE
            conn.execute(
                "UPDATE project_knowledge SET implementation_status='IMPLEMENTED', verification_status='VERIFIED', tx_from=? "
                "WHERE project_scope='trace_proj' AND canonical_name='PayComplete'",
                (t_new,),
            )
            conn.execute(
                "UPDATE project_sources SET last_processed_at=? WHERE project_scope='trace_proj' AND relative_path='src/pay_complete.py'",
                (t_old,),
            )
            sem.add_fact("PayComplete", "FEATURE_BELONGS_TO_MODULE", "PayMod", provenance="um_pie:trace_proj:docs/reqs.md", authority="REQUIREMENT")
            sem.add_fact("tests/test_pay_complete.py", "TEST_VERIFIES_REQUIREMENT", "PayComplete", provenance="um_pie:trace_proj:tests", authority="TEST_REPORT")

            # REQ-02 PARTIAL
            conn.execute(
                "UPDATE project_knowledge SET implementation_status='PARTIALLY_IMPLEMENTED', verification_status='TESTING' "
                "WHERE project_scope='trace_proj' AND canonical_name='PayPartial'"
            )

            # REQ-04 MISSING_TEST
            conn.execute(
                "UPDATE project_knowledge SET implementation_status='IMPLEMENTED', verification_status='NOT_VERIFIED' "
                "WHERE project_scope='trace_proj' AND canonical_name='PayMissingTest'"
            )

            # REQ-05 MISSING_VERIFICATION
            conn.execute(
                "UPDATE project_knowledge SET implementation_status='IMPLEMENTED', verification_status='NOT_VERIFIED' "
                "WHERE project_scope='trace_proj' AND canonical_name='PayMissingVerif'"
            )
            sem.add_fact("tests/test_pay_missing_verif.py", "TEST_VERIFIES_REQUIREMENT", "PayMissingVerif", provenance="um_pie:trace_proj:tests", authority="SOURCE_CODE")

            # REQ-06 VERIFICATION_FAILED
            conn.execute(
                "UPDATE project_knowledge SET implementation_status='IMPLEMENTED', verification_status='FAILED' "
                "WHERE project_scope='trace_proj' AND canonical_name='PayFailed'"
            )
            sem.add_fact("tests/test_pay_failed.py", "TEST_VERIFIES_REQUIREMENT", "PayFailed", provenance="um_pie:trace_proj:tests", authority="TEST_REPORT")

            # REQ-07 STALE_EVIDENCE (impl processed AFTER verification AND disk file modified!)
            conn.execute(
                "UPDATE project_knowledge SET implementation_status='IMPLEMENTED', verification_status='VERIFIED', tx_from=? "
                "WHERE project_scope='trace_proj' AND canonical_name='PayStale'",
                (t_old,),
            )
            conn.execute(
                "UPDATE project_sources SET last_processed_at=? WHERE project_scope='trace_proj' AND relative_path='src/pay_stale.py'",
                (t_new,),
            )
            sem.add_fact("tests/test_pay_stale.py", "TEST_VERIFIES_REQUIREMENT", "PayStale", provenance="um_pie:trace_proj:tests", authority="TEST_REPORT")

            # REQ-08 AMBIGUOUS_MAPPING via pending resolution candidate
            amb_kid = conn.execute(
                "SELECT knowledge_id FROM project_knowledge WHERE project_scope='trace_proj' AND canonical_name='PayAmbiguous' LIMIT 1"
            ).fetchone()["knowledge_id"]
            conn.execute(
                """
                INSERT INTO entity_resolution_candidates (
                    candidate_id, project_scope, source_name, target_knowledge_id,
                    target_canonical_name, match_reason, similarity_score, status, created_at
                ) VALUES ('cand-amb-1', 'trace_proj', 'PayAmbiguous', ?, 'PayAmbiguousV2', 'FUZZY', 0.85, 'PENDING', ?)
                """,
                (amb_kid, t_new),
            )

            # REQ-09 INSUFFICIENT_EVIDENCE (low-confidence DRAFT without module/code/test)
            conn.execute(
                "UPDATE project_knowledge SET plan_status='DRAFT', confidence=0.4 "
                "WHERE project_scope='trace_proj' AND canonical_name='PayInsufficient'"
            )

            # Superseded item still referenced actively by PayComplete
            reqs_src_id = conn.execute(
                "SELECT source_id FROM project_sources WHERE project_scope='trace_proj' AND relative_path='docs/reqs.md' LIMIT 1"
            ).fetchone()["source_id"]
            conn.execute(
                """
                INSERT INTO project_knowledge (
                    knowledge_id, project_scope, entity_type, canonical_name, description,
                    source_id, source_section, extraction_method, confidence,
                    plan_status, implementation_status, verification_status, deployment_status,
                    revision, superseded_by, valid_from, valid_to, is_current, tx_from, tx_to, metadata_json
                ) VALUES (
                    'pk-sup-old', 'trace_proj', 'ArchitectureDecision', 'LegacyFloatGateway', 'Replaced float gateway',
                    ?, 'Header', 'manual', 1.0,
                    'SUPERSEDED', 'REMOVED', 'NOT_VERIFIED', 'NOT_DEPLOYED',
                    1, 'PayMod', ?, ?, 0, ?, ?, '{}'
                )
                """,
                (reqs_src_id, t_old, t_new, t_old, t_new),
            )
            sem.add_fact("PayComplete", "USES", "LegacyFloatGateway", provenance="um_pie:trace_proj:docs/reqs.md", authority="REQUIREMENT")

        # Also modify PayStale on disk after indexing so disk hash drift triggers too
        (proj_root / "src" / "pay_stale.py").write_text("class PayStale:\n    version = 2\n", encoding="utf-8")

        digest_before = _db_table_digest(eng.conn)
        trace = eng.analyze_requirement_traceability(project_scope="trace_proj", project_root=proj_root)
        assert _db_table_digest(eng.conn) == digest_before

        by_req = {item.requirement_id: item for item in trace.items}
        assert by_req["REQ-01"].traceability_state == "COMPLETE"
        assert by_req["REQ-02"].traceability_state == "PARTIAL"
        assert by_req["REQ-03"].traceability_state == "MISSING_IMPLEMENTATION"
        assert by_req["REQ-04"].traceability_state == "MISSING_TEST"
        assert by_req["REQ-05"].traceability_state == "MISSING_VERIFICATION"
        assert by_req["REQ-06"].traceability_state == "VERIFICATION_FAILED"
        assert by_req["REQ-07"].traceability_state == "STALE_EVIDENCE"
        assert by_req["REQ-08"].traceability_state == "AMBIGUOUS_MAPPING"
        assert by_req["REQ-09"].traceability_state == "INSUFFICIENT_EVIDENCE"

        assert set(trace.state_counts.keys()) == set(CANONICAL_TRACEABILITY_STATES)
        assert all(trace.state_counts[s] == 1 for s in CANONICAL_TRACEABILITY_STATES)

        orphan_impl_paths = {o["file_path"] for o in trace.orphan_implementations}
        orphan_test_paths = {o["test"] for o in trace.orphan_tests}
        assert "src/orphan_helper.py" in orphan_impl_paths
        assert "tests/test_orphan_helper.py" in orphan_test_paths
        assert any(s["superseded_entity"] == "LegacyFloatGateway" for s in trace.superseded_active_references)
        assert "LegacyFloatGateway" in by_req["REQ-01"].superseded_references
    finally:
        eng.close()


def test_p5_cross_project_isolation_and_metamorphic_invariants(tmp_path: Path) -> None:
    """Prove zero cross-project leakage across shared DB and metamorphic determinism/monotonicity."""
    db_path = tmp_path / "iso.db"
    eng = UniMemoryEngine(db_path=db_path)

    root_a = tmp_path / "alpha"
    root_b = tmp_path / "beta"
    for rt, name, mod, req in [
        (root_a, "alpha", "AlphaModule", "REQ-A1: AlphaFeature — Alpha module logic."),
        (root_b, "beta", "BetaSecretModule", "REQ-B1: BetaSecretFeature — Beta secret logic."),
    ]:
        (rt / "docs").mkdir(parents=True)
        (rt / "docs" / "spec.md").write_text(
            f"---\ntitle: {mod}\nproject: {name}\nmodule: {mod}\n"
            "status: APPROVED\napproved_by: founder\ndocument_type: ARCHITECTURE\n---\n"
            f"# Modules\n- Module: {mod} — Core module of {name}.\n"
            f"# Requirements\n1. {req}\n",
            encoding="utf-8",
        )
        _stage_approve_integrate(eng, name, rt, "docs/spec.md")

    try:
        with db_transaction(eng.conn, immediate=True):
            eng.semantic.add_fact(
                "AlphaModule", "DEPENDS_ON", "AlphaSub1", provenance="um_pie:alpha:docs/spec.md", authority="ARCHITECTURE"
            )
            eng.semantic.add_fact(
                "AlphaSub1", "DEPENDS_ON", "AlphaSub2", provenance="um_pie:alpha:docs/spec.md", authority="ARCHITECTURE"
            )
            eng.semantic.add_fact(
                "BetaSecretModule", "DEPENDS_ON", "BetaSub1", provenance="um_pie:beta:docs/spec.md", authority="ARCHITECTURE"
            )

        # Impact in alpha must NEVER see Beta entities
        imp_a1 = eng.analyze_change_impact(project_scope="alpha", input_type="entity", input_reference="AlphaModule", max_depth=4)
        imp_a2 = eng.analyze_change_impact(project_scope="alpha", input_type="entity", input_reference="AlphaModule", max_depth=4)
        assert imp_a1.severity == imp_a2.severity
        assert [r.model_dump() for r in imp_a1.direct_impacts] == [r.model_dump() for r in imp_a2.direct_impacts]
        dumped_a = json.dumps(imp_a1.model_dump())
        assert "BetaSecretModule" not in dumped_a and "BetaSub1" not in dumped_a

        # Metamorphic: tighter max_depth=1 cannot exceed deeper traversal, and truncated cannot be I0
        imp_tight = eng.analyze_change_impact(project_scope="alpha", input_type="entity", input_reference="AlphaModule", max_depth=1)
        assert len(imp_tight.direct_impacts) + len(imp_tight.indirect_impacts) <= len(imp_a1.direct_impacts) + len(imp_a1.indirect_impacts)
        assert imp_tight.severity == "I5"

        # Traceability in alpha must NEVER see Beta requirements
        tr_a = eng.analyze_requirement_traceability(project_scope="alpha")
        assert json.dumps(tr_a.model_dump()).find("BetaSecret") == -1

        # Unknown cross-project lookup from alpha -> beta fails with I5 UNRESOLVED
        imp_cross = eng.analyze_change_impact(project_scope="alpha", input_type="entity", input_reference="BetaSecretModule")
        assert imp_cross.severity == "I5"
        assert imp_cross.evidence_quality == "UNRESOLVED"
    finally:
        eng.close()


def test_p5_synthetic_graph_performance_benchmarks(tmp_path: Path) -> None:
    """Measure bounded runtime across small, medium, dense, and cycle-heavy synthetic graphs (§10)."""
    scenarios = [
        ("small_20n_30e", 20, 30, False),
        ("medium_120n_240e", 120, 240, False),
        ("dense_200n_600e", 200, 600, True),
        ("cycle_heavy_50n", 50, 120, True),
    ]
    benchmark_results = []

    for sc_name, node_count, edge_count, add_cycles in scenarios:
        db_path = tmp_path / f"{sc_name}.db"
        eng = UniMemoryEngine(db_path=db_path)
        scope = sc_name
        now = datetime.now(UTC).isoformat()
        try:
            with db_transaction(eng.conn, immediate=True):
                eng.conn.execute(
                    """
                    INSERT INTO project_sources (
                        source_id, project_scope, source_type, relative_path, content_hash,
                        source_version, authority_level, parser_version, status, error_message,
                        first_seen_at, last_seen_at, last_processed_at, deleted_at
                    ) VALUES (?, ?, 'ARCHITECTURE', 'docs/arch.md', ?, '1.0', 'ARCHITECTURE', '1.0.0', 'ACTIVE', '', ?, ?, ?, NULL)
                    """,
                    (f"src-{scope}", scope, scope, now, now, now),
                )
                for i in range(node_count):
                    etype = "Requirement" if i % 4 == 0 else ("Module" if i % 4 == 1 else ("Component" if i % 4 == 2 else "Test"))
                    meta = json.dumps({"requirement_id": f"REQ-{i:03d}"}) if etype == "Requirement" else "{}"
                    eng.conn.execute(
                        """
                        INSERT INTO project_knowledge (
                            knowledge_id, project_scope, entity_type, canonical_name, description,
                            source_id, source_section, extraction_method, confidence,
                            plan_status, implementation_status, verification_status, deployment_status,
                            revision, superseded_by, valid_from, valid_to, is_current, tx_from, tx_to, metadata_json
                        ) VALUES (?, ?, ?, ?, ?, ?, 'Graph', 'bench', 1.0, 'APPROVED', 'NOT_STARTED', 'NOT_VERIFIED', 'NOT_DEPLOYED', 1, NULL, ?, NULL, 1, ?, NULL, ?)
                        """,
                        (f"pk-{scope}-{i}", scope, etype, f"Node{i}", f"Synthetic entity {i}", f"src-{scope}", now, now, meta),
                    )
                sem = eng.semantic
                for e in range(edge_count):
                    u = e % node_count
                    v = (u + 1 + (e // node_count)) % node_count
                    if not add_cycles and v <= u:
                        v = (u + 1) % node_count
                        if v <= u:
                            continue
                    sem.add_fact(
                        f"Node{u}",
                        "DEPENDS_ON",
                        f"Node{v}",
                        provenance=f"um_pie:{scope}:src-{scope}",
                        authority="ARCHITECTURE",
                    )

            t0 = time.perf_counter()
            imp = eng.analyze_change_impact(project_scope=scope, input_type="entity", input_reference="Node0", max_depth=4, max_nodes=250, max_edges=350)
            imp_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            t1 = time.perf_counter()
            sim = eng.simulate_architecture_change(
                project_scope=scope,
                proposed_changes={"proposed_dependencies": [{"source": "Node1", "target": "Node0"}]},
            )
            sim_ms = round((time.perf_counter() - t1) * 1000.0, 2)

            t2 = time.perf_counter()
            tr = eng.analyze_requirement_traceability(project_scope=scope)
            tr_ms = round((time.perf_counter() - t2) * 1000.0, 2)

            assert imp_ms < 2000.0
            assert sim_ms < 2000.0
            assert tr_ms < 2000.0
            if sc_name == "dense_200n_600e":
                assert imp.analysis_completeness == "INCOMPLETE"
                assert imp.severity == "I5"

            benchmark_results.append({
                "scenario": sc_name,
                "impact_ms": imp_ms,
                "sim_ms": sim_ms,
                "trace_ms": tr_ms,
                "completeness": imp.analysis_completeness,
                "sim_class": sim.result_classification,
                "reqs": tr.total_requirements,
            })
        finally:
            eng.close()

    assert len(benchmark_results) == 4


def test_p5_impact_submodules_direct_contract() -> None:
    """Verify split impact_models and impact_simulation modules directly."""
    assert issubclass(ChangeImpactEngine, _ImpactGraphMixin)
    assert issubclass(ChangeImpactEngine, _ImpactSimulationMixin)
    assert _max_sev("I1", "I4") == "I4"
