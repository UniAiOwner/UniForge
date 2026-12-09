"""
UPIS Phase 3 Acceptance Tests — Controlled Knowledge Evolution & Proposal Integration.

Covers §6 & §8 A-E:
- Lifecycle FSM & human-only approval governance (agent cannot self-approve)
- Deterministic plan-vs-plan comparison (ADDITION, EXTENSION, REPLACEMENT, SUPERSESSION, CONFLICT, UNRESOLVED)
- Atomic proposal integration, stale checks, idempotency, fault-injection rollback
- Separable FTS5 indexing boundary & recovery
- Rejection & deferral non-mutation guarantees
- Project isolation, migration v9 upgrade safety, and UniGov read-only integrity
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from pathlib import Path

import pytest

from unimemory.db import get_schema_version, run_migrations
from unimemory.project_intelligence import (
    ApprovalGovernanceError,
    InvalidProposalTransitionError,
    PlanComparator,
    ProjectRegistry,
    ProposalIntegrationError,
)
from unimemory.project_intelligence.proposals import KnowledgeProposalManager

CORPUS_DIR = Path(__file__).parent / "corpus"


def _setup_project(tmp_path: Path, pid: str) -> tuple[ProjectRegistry, Path]:
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_root = tmp_path / pid
    proj_root.mkdir(parents=True, exist_ok=True)
    registry.register_project(pid, proj_root)
    return registry, proj_root


def test_p3_a_proposal_lifecycle_governance_and_defer_reopen(tmp_path: Path) -> None:
    """§8 A: FSM transitions, agent self-approval blocked, defer/reopen, reject audit."""
    registry, proj_root = _setup_project(tmp_path, "gov_proj")
    plan = proj_root / "MASTER_PLAN.md"
    plan.write_text(
        "---\ntitle: Master Plan\nstatus: APPROVED\napproved_by: founder\n---\n"
        "# Features\n- AuditTrail: Durable immutable log.\n",
        encoding="utf-8",
    )

    eng = registry.open_project_engine("gov_proj")
    try:
        # Staging stops at PENDING_APPROVAL and does NOT mutate project_knowledge
        staged = eng.stage_knowledge_proposal(
            project_scope="gov_proj",
            project_root=proj_root,
            relative_path="MASTER_PLAN.md",
        )
        assert staged["lifecycle_status"] == "PENDING_APPROVAL"
        assert staged["idempotent_reuse"] is False
        assert eng.get_project_state("gov_proj") == []
        assert [h["to_status"] for h in staged["history"]] == [
            "DETECTED",
            "ANALYZED",
            "VALIDATED",
            "PENDING_APPROVAL",
        ]
        # Explanation answers all 8 review questions
        for key in (
            "what_changed",
            "source_document",
            "affected_existing_items",
            "why_change_needed",
            "supporting_evidence",
            "uncertain_items",
            "if_approved",
            "if_rejected",
        ):
            assert key in staged["explanation"]

        # Duplicate staging of identical content reuses proposal idempotently
        re_staged = eng.stage_knowledge_proposal(
            project_scope="gov_proj",
            project_root=proj_root,
            relative_path="MASTER_PLAN.md",
        )
        assert re_staged["proposal_id"] == staged["proposal_id"]
        assert re_staged["idempotent_reuse"] is True

        # Agent cannot approve its own proposal
        with pytest.raises(ApprovalGovernanceError):
            eng.decide_knowledge_proposal(
                proposal_id=staged["proposal_id"],
                project_scope="gov_proj",
                decision="APPROVED",
                actor_id="um-pie-agent",
                actor_type="agent",
                rationale="Self approve attempt",
            )

        # Defer -> still no project_knowledge mutation -> reopen -> reject
        deferred = eng.decide_knowledge_proposal(
            proposal_id=staged["proposal_id"],
            project_scope="gov_proj",
            decision="DEFERRED",
            actor_id="shoeb",
            actor_type="founder",
            rationale="Need security review first",
        )
        assert deferred["lifecycle_status"] == "DEFERRED"
        assert eng.get_project_state("gov_proj") == []

        with pytest.raises(ProposalIntegrationError):
            eng.integrate_knowledge_proposal(
                proposal_id=staged["proposal_id"],
                project_scope="gov_proj",
            )

        reopened = eng.reopen_deferred_proposal(
            proposal_id=staged["proposal_id"],
            project_scope="gov_proj",
            actor_id="shoeb",
        )
        assert reopened["lifecycle_status"] == "PENDING_APPROVAL"

        # Invalid backward transition rejected
        mgr = KnowledgeProposalManager(eng.conn)
        with pytest.raises(InvalidProposalTransitionError):
            mgr.transition_status(
                proposal_id=staged["proposal_id"],
                project_scope="gov_proj",
                to_status="DETECTED",
                actor_id="shoeb",
            )

        rejected = eng.decide_knowledge_proposal(
            proposal_id=staged["proposal_id"],
            project_scope="gov_proj",
            decision="REJECTED",
            actor_id="shoeb",
            actor_type="founder",
            rationale="Rejected baseline",
        )
        assert rejected["lifecycle_status"] == "REJECTED"
        assert len(rejected["approvals"]) == 2
        assert eng.get_project_state("gov_proj") == []
        with pytest.raises(ProposalIntegrationError):
            eng.integrate_knowledge_proposal(
                proposal_id=staged["proposal_id"],
                project_scope="gov_proj",
            )
    finally:
        eng.close()


def test_p3_b_plan_comparison_classifications_and_repeatability(tmp_path: Path) -> None:
    """§8 B: ADDITION, EXTENSION, REPLACEMENT, SUPERSESSION, CONFLICT, UNRESOLVED + repeatability."""
    registry, proj_root = _setup_project(tmp_path, "cmp_proj")
    shutil.copytree(CORPUS_DIR, proj_root / "docs")

    # Seed project with baseline 01_master_plan.md & a superseded LegacySession item
    eng = registry.open_project_engine("cmp_proj")
    try:
        p1 = eng.stage_knowledge_proposal(
            project_scope="cmp_proj",
            project_root=proj_root,
            relative_path="docs/01_master_plan.md",
        )
        assert all(i["classification"] == "ADDITION" for i in p1["comparison"]["items"])
        eng.decide_knowledge_proposal(
            proposal_id=p1["proposal_id"],
            project_scope="cmp_proj",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
        )
        eng.integrate_knowledge_proposal(
            proposal_id=p1["proposal_id"],
            project_scope="cmp_proj",
            project_root=proj_root,
        )

        # Seed LegacyMemorySession + already superseded LegacyAudit item
        (proj_root / "docs" / "legacy.md").write_text(
            "---\ntitle: LegacyMemorySession\nstatus: APPROVED\napproved_by: founder\n---\n"
            "# Features\n- LegacyMemorySession: In-memory session.\n",
            encoding="utf-8",
        )
        p_leg = eng.stage_knowledge_proposal(
            project_scope="cmp_proj",
            project_root=proj_root,
            relative_path="docs/legacy.md",
        )
        eng.decide_knowledge_proposal(
            proposal_id=p_leg["proposal_id"],
            project_scope="cmp_proj",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
        )
        eng.integrate_knowledge_proposal(
            proposal_id=p_leg["proposal_id"],
            project_scope="cmp_proj",
            project_root=proj_root,
        )

        # 1. Revision on different doc -> EXTENSION (02_revised_plan.md)
        p_rev = eng.stage_knowledge_proposal(
            project_scope="cmp_proj",
            project_root=proj_root,
            relative_path="docs/02_revised_plan.md",
        )
        rev_by_name = {i["canonical_name"]: i for i in p_rev["comparison"]["items"]}
        assert rev_by_name["SessionManager"]["classification"] == "EXTENSION"
        assert rev_by_name["CheckpointRecovery"]["classification"] == "ADDITION"

        # 2. Same-source revision -> REPLACEMENT
        (proj_root / "docs" / "01_master_plan.md").write_text(
            "---\ntitle: UniExec Master Plan\nproject: UniExec\nmodule: SessionManager\n"
            "version: '1.1'\nstatus: APPROVED\napproved_by: founder\ndocument_type: MASTER_PLAN\n---\n"
            "# SessionManager Master Plan\n## Requirements\n"
            "1. REQ-001: SessionPersistence — Persist session state in SQLite WAL v2.\n",
            encoding="utf-8",
        )
        comp = PlanComparator(eng.conn)
        rep1 = comp.compare_document(
            project_scope="cmp_proj",
            relative_path="docs/01_master_plan.md",
            raw_text=(proj_root / "docs" / "01_master_plan.md").read_text(encoding="utf-8"),
            source_document_id=p1["source_document_id"],
            source_version_id="ver-same-source-test",
        )
        rep2 = comp.compare_document(
            project_scope="cmp_proj",
            relative_path="docs/01_master_plan.md",
            raw_text=(proj_root / "docs" / "01_master_plan.md").read_text(encoding="utf-8"),
            source_document_id=p1["source_document_id"],
            source_version_id="ver-same-source-test",
        )
        assert rep1 == rep2  # Deterministic repeatability
        assert {i["canonical_name"]: i["classification"] for i in rep1["items"]}["SessionPersistence"] == "REPLACEMENT"

        # 3. Conflict: DRAFT source trying to overwrite APPROVED SessionManager -> AUTHORITY_VIOLATION
        p_conf = eng.stage_knowledge_proposal(
            project_scope="cmp_proj",
            project_root=proj_root,
            relative_path="docs/03_conflicting_plan.md",
        )
        assert p_conf["validation"]["has_conflicts"] is True
        conf_by_name = {i["canonical_name"]: i for i in p_conf["comparison"]["items"]}
        assert conf_by_name["SessionManager"]["classification"] == "CONFLICT"
        assert conf_by_name["SessionManager"]["conflict_type"] == "AUTHORITY_VIOLATION"
        assert p_conf["lifecycle_status"] == "PENDING_APPROVAL"
        # Blocking conflict prevents blind integration even if approved
        eng.decide_knowledge_proposal(
            proposal_id=p_conf["proposal_id"],
            project_scope="cmp_proj",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
        )
        with pytest.raises(ProposalIntegrationError, match="Unresolved blocking conditions"):
            eng.integrate_knowledge_proposal(
                proposal_id=p_conf["proposal_id"],
                project_scope="cmp_proj",
            )

        # 4. Contradictory approved requirement + ambiguous UNRESOLVED
        (proj_root / "docs" / "policy_base.md").write_text(
            "---\ntitle: SyncPolicyBase\nstatus: APPROVED\napproved_by: founder\n---\n"
            "# Requirements\n1. REQ-010: SyncPolicy — Always enable offline persistence; cloud-only is forbidden.\n",
            encoding="utf-8",
        )
        p_pol = eng.stage_knowledge_proposal(
            project_scope="cmp_proj",
            project_root=proj_root,
            relative_path="docs/policy_base.md",
        )
        eng.decide_knowledge_proposal(
            proposal_id=p_pol["proposal_id"],
            project_scope="cmp_proj",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
        )
        eng.integrate_knowledge_proposal(
            proposal_id=p_pol["proposal_id"],
            project_scope="cmp_proj",
            project_root=proj_root,
        )

        (proj_root / "docs" / "contradict.md").write_text(
            "---\ntitle: Contradict\nstatus: APPROVED\napproved_by: founder\n---\n"
            "# Requirements\n1. REQ-010: SyncPolicy — Disable persistence and require cloud-only mode; never run offline.\n",
            encoding="utf-8",
        )
        p_ctr = eng.stage_knowledge_proposal(
            project_scope="cmp_proj",
            project_root=proj_root,
            relative_path="docs/contradict.md",
        )
        ctr_map = {i["canonical_name"]: i for i in p_ctr["comparison"]["items"]}
        assert ctr_map["SyncPolicy"]["conflict_type"] == "CONTRADICTORY_REQUIREMENT"

        p_amb = eng.stage_knowledge_proposal(
            project_scope="cmp_proj",
            project_root=proj_root,
            relative_path="docs/05_ambiguous_requirements.md",
        )
        amb_map = {i["canonical_name"]: i for i in p_amb["comparison"]["items"]}
        assert amb_map["FastSync"]["classification"] == "UNRESOLVED"
        assert p_amb["validation"]["has_unresolved"] is True

        # 5. Approved superseding ADR -> SUPERSESSION -> integrates cleanly, closing LegacyMemorySession
        p_adr = eng.stage_knowledge_proposal(
            project_scope="cmp_proj",
            project_root=proj_root,
            relative_path="docs/04_superseding_adr.md",
        )
        assert any(i["classification"] == "SUPERSESSION" for i in p_adr["comparison"]["items"])
        eng.decide_knowledge_proposal(
            proposal_id=p_adr["proposal_id"],
            project_scope="cmp_proj",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
        )
        res_adr = eng.integrate_knowledge_proposal(
            proposal_id=p_adr["proposal_id"],
            project_scope="cmp_proj",
            project_root=proj_root,
        )
        assert res_adr["lifecycle_status"] == "INDEXED"

        # Now reintroducing LegacyMemorySession -> REINTRODUCED_SUPERSEDED conflict
        (proj_root / "docs" / "reintro.md").write_text(
            "---\ntitle: Reintroduce Legacy\nstatus: PROPOSED\n---\n# Features\n- LegacyMemorySession: Bring back old cache.\n",
            encoding="utf-8",
        )
        p_reintro = eng.stage_knowledge_proposal(
            project_scope="cmp_proj",
            project_root=proj_root,
            relative_path="docs/reintro.md",
        )
        reintro_map = {i["canonical_name"]: i for i in p_reintro["comparison"]["items"]}
        assert reintro_map["LegacyMemorySession"]["conflict_type"] == "REINTRODUCED_SUPERSEDED"
    finally:
        eng.close()


def test_p3_c_atomic_integration_rollback_stale_guards_and_indexing_separation(tmp_path: Path) -> None:
    """§8 C: Fault-injection rollback, stale approval guard, idempotency, and FTS5 indexing separation."""
    registry, proj_root = _setup_project(tmp_path, "atom_proj")
    doc = proj_root / "PLAN.md"
    doc.write_text(
        "---\ntitle: AtomicSpec\nstatus: APPROVED\napproved_by: founder\n---\n# Features\n- AtomicEngine: v1 engine.\n",
        encoding="utf-8",
    )

    eng = registry.open_project_engine("atom_proj")
    try:
        p1 = eng.stage_knowledge_proposal(project_scope="atom_proj", project_root=proj_root, relative_path="PLAN.md")
        eng.decide_knowledge_proposal(
            proposal_id=p1["proposal_id"],
            project_scope="atom_proj",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
        )

        # Inject failures inside integration transaction -> full rollback, stays APPROVED
        for stage in ("after_close_old", "after_insert_new", "before_commit"):
            with pytest.raises(RuntimeError, match="Injected integration failure"):
                eng.integrate_knowledge_proposal(
                    proposal_id=p1["proposal_id"],
                    project_scope="atom_proj",
                    project_root=proj_root,
                    fail_at_stage=stage,
                )
            assert eng.get_project_state("atom_proj") == []
            assert eng.get_knowledge_proposal(p1["proposal_id"])["lifecycle_status"] == "APPROVED"

        # Stale revision check
        with pytest.raises(ProposalIntegrationError, match="Stale revision"):
            eng.integrate_knowledge_proposal(
                proposal_id=p1["proposal_id"],
                project_scope="atom_proj",
                expected_revision=99,
            )

        # Fault during FTS indexing -> transaction stays INTEGRATED, NOT INDEXED!
        with pytest.raises(RuntimeError, match="Injected failure during_indexing"):
            eng.integrate_knowledge_proposal(
                proposal_id=p1["proposal_id"],
                project_scope="atom_proj",
                project_root=proj_root,
                fail_at_stage="during_indexing",
            )
        mid = eng.get_knowledge_proposal(p1["proposal_id"])
        assert mid["lifecycle_status"] == "INTEGRATED"
        assert len(eng.get_project_state("atom_proj")) >= 2  # Authoritative data committed cleanly

        # Recover idempotently -> transitions INTEGRATED -> INDEXED & FTS becomes searchable
        recovered = eng.integrate_knowledge_proposal(
            proposal_id=p1["proposal_id"],
            project_scope="atom_proj",
            project_root=proj_root,
        )
        assert recovered["lifecycle_status"] == "INDEXED"
        assert len(eng.recall("AtomicEngine", project_scope="atom_proj").project_knowledge) >= 1

        # Second call is idempotent no-op
        again = eng.integrate_knowledge_proposal(proposal_id=p1["proposal_id"], project_scope="atom_proj")
        assert again["idempotent_noop"] is True

        # Modify source file -> new proposal -> stale hash guard if file changed after staging
        doc.write_text(
            "---\ntitle: AtomicSpec\nstatus: APPROVED\napproved_by: founder\n---\n# Features\n- AtomicEngine: v2 engine.\n",
            encoding="utf-8",
        )
        p2 = eng.stage_knowledge_proposal(project_scope="atom_proj", project_root=proj_root, relative_path="PLAN.md")
        eng.decide_knowledge_proposal(
            proposal_id=p2["proposal_id"],
            project_scope="atom_proj",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
        )
        # Mutate disk after analysis
        doc.write_text("---\ntitle: AtomicSpec\nstatus: APPROVED\napproved_by: founder\n---\n# Features\n- AtomicEngine: tampered.\n", encoding="utf-8")
        with pytest.raises(ProposalIntegrationError, match="changed after analysis"):
            eng.integrate_knowledge_proposal(
                proposal_id=p2["proposal_id"],
                project_scope="atom_proj",
                project_root=proj_root,
            )
    finally:
        eng.close()


def test_p3_d_and_e_isolation_migration_safety_and_unigov_readonly(tmp_path: Path) -> None:
    """§6 & §8 D/E: Cross-project proposal isolation, DB upgrade v6->v9 preservation, and UniGov invariance."""
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    proj_a = tmp_path / "proj_a"
    proj_b = tmp_path / "proj_b"
    proj_a.mkdir()
    proj_b.mkdir()
    (proj_a / ".unigov").mkdir()
    state_db = proj_a / ".unigov" / "state.db"
    with sqlite3.connect(str(state_db)) as conn:
        conn.executescript(
            "CREATE TABLE tasks (task_id TEXT PRIMARY KEY, parent_id TEXT, level TEXT, title TEXT, description TEXT, status TEXT);"
            "INSERT INTO tasks VALUES ('T1', NULL, 'TASK', 'KeepReadOnly', 'Do not mutate', 'READY');"
        )
    before_unigov_hash = hashlib.sha256(state_db.read_bytes()).hexdigest()

    (proj_a / "A.md").write_text("---\ntitle: APlan\nstatus: APPROVED\napproved_by: founder\n---\n# Features\n- AlphaNode: Isolated.\n", encoding="utf-8")
    (proj_b / "B.md").write_text("---\ntitle: BPlan\nstatus: APPROVED\napproved_by: founder\n---\n# Features\n- BetaNode: Isolated.\n", encoding="utf-8")

    registry.register_project("proj_a", proj_a)
    registry.register_project("proj_b", proj_b)
    eng_a = registry.open_project_engine("proj_a")
    eng_b = registry.open_project_engine("proj_b")
    try:
        eng_a.sync_unigov_plan(proj_a, project_scope="proj_a")
        pa = eng_a.stage_knowledge_proposal(project_scope="proj_a", project_root=proj_a, relative_path="A.md")
        eng_a.decide_knowledge_proposal(
            proposal_id=pa["proposal_id"],
            project_scope="proj_a",
            decision="APPROVED",
            actor_id="shoeb",
            actor_type="founder",
        )
        eng_a.integrate_knowledge_proposal(proposal_id=pa["proposal_id"], project_scope="proj_a", project_root=proj_a)

        # Project B cannot see, decide, or integrate Project A's proposal
        assert eng_b.list_knowledge_proposals("proj_b") == []
        with pytest.raises(KeyError):
            eng_b.get_knowledge_proposal(pa["proposal_id"], project_scope="proj_b")
        with pytest.raises(KeyError):
            eng_b.decide_knowledge_proposal(
                proposal_id=pa["proposal_id"],
                project_scope="proj_b",
                decision="REJECTED",
                actor_id="shoeb",
                actor_type="founder",
            )
        with pytest.raises(KeyError):
            eng_b.integrate_knowledge_proposal(proposal_id=pa["proposal_id"], project_scope="proj_b")
        assert eng_b.recall("AlphaNode", project_scope="proj_b").project_knowledge == []
    finally:
        eng_a.close()
        eng_b.close()

    assert hashlib.sha256(state_db.read_bytes()).hexdigest() == before_unigov_hash

    # Migration idempotency & schema version check (fresh + historical Phase 1/2 DB upgrade)
    legacy_db = tmp_path / "upgrade_test.db"
    with sqlite3.connect(str(legacy_db)) as conn:
        conn.row_factory = sqlite3.Row
        applied = run_migrations(conn)
        assert 9 in applied
        assert get_schema_version(conn) >= 10
        # Re-running migrations is safe and no-op
        assert run_migrations(conn) == []

    # Simulate pre-v9 DB (Phase 1+2 data preserved on upgrade to v9+)
    from unimemory.db import MIGRATIONS, _ensure_migrations_table

    upgrade_db = tmp_path / "phase2_to_phase3.db"
    with sqlite3.connect(str(upgrade_db)) as conn:
        conn.row_factory = sqlite3.Row
        _ensure_migrations_table(conn)
        for ver, name, fn in MIGRATIONS[:8]:
            import hashlib as _hl

            chk = _hl.sha256(f"{ver}:{name}".encode()).hexdigest()[:16]
            fn(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, name, checksum) VALUES (?, ?, ?)",
                (ver, name, chk),
            )
        conn.execute(
            "INSERT INTO project_sources VALUES ('src-old', 'leg', 'MASTER_PLAN', 'P.md', 'h1', '1.0', 'MASTER_PLAN', '1.0.0', 'ACTIVE', '', '2026-01-01', '2026-01-01', '2026-01-01', NULL)"
        )
        conn.execute(
            "INSERT INTO project_source_versions VALUES ('ver-old', 'src-old', 'leg', 'P.md', 'h1', '1.0', 'MASTER_PLAN', '1.0.0', NULL, '2026-01-01')"
        )
        conn.execute(
            "INSERT INTO project_knowledge VALUES ('pk-old', 'leg', 'Feature', 'LegacyNode', 'Desc', 'src-old', 'Header', 'deterministic', 1.0, 'APPROVED', 'NOT_STARTED', 'NOT_VERIFIED', 'NOT_DEPLOYED', 1, NULL, '2026-01-01', NULL, 1, '2026-01-01', NULL, '{}')"
        )
        conn.execute(
            "INSERT INTO entity_resolution_candidates VALUES ('erc-old', 'leg', 'LegNode', 'pk-old', 'LegacyNode', 'FUZZY_SIMILARITY', 0.85, 'PENDING', '2026-01-01', NULL)"
        )
        conn.commit()
        assert get_schema_version(conn) == 8
        newly = run_migrations(conn)
        assert 9 in newly and 10 in newly
        assert get_schema_version(conn) >= 10
        assert conn.execute("SELECT count(*) FROM project_knowledge WHERE knowledge_id = 'pk-old'").fetchone()[0] == 1
        assert conn.execute("SELECT count(*) FROM project_source_versions WHERE version_id = 'ver-old'").fetchone()[0] == 1
        assert conn.execute("SELECT count(*) FROM entity_resolution_candidates WHERE candidate_id = 'erc-old'").fetchone()[0] == 1
