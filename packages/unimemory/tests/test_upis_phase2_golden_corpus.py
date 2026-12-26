"""
UPIS Phase 2 Golden Corpus & Acceptance Tests (UADP v1.0).

Covers:
1. 15 UPIS document categories + deterministic requirement, table, invariant extraction & line provenance.
2. Ambiguity detection (flagged UNRESOLVED, never converted to verified fact).
3. Project-scoped entity resolution + reversible alias candidate review (no silent auto-merge).
4. Strictly read-only UniGov `.unigov/state.db` adapter (URI ?mode=ro + PRAGMA query_only + SHA-256 unchanged).
5. Golden Corpus deterministic repeatability & project isolation.
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from pathlib import Path

import pytest

from unimemory.project_intelligence import (
    ProjectRegistry,
    classify_source_category,
)
from unimemory.project_intelligence.extractor import extract_from_markdown, parse_frontmatter
from unimemory.project_intelligence.unigov_adapter import _open_unigov_readonly

CORPUS_DIR = Path(__file__).parent / "corpus"


def test_p2_document_classification_15_categories() -> None:
    cases = [
        ("docs/vision.md", {}, "PROJECT_VISION"),
        ("docs/master_plan.md", {}, "MASTER_PLAN"),
        ("docs/architecture.md", {}, "ARCHITECTURE"),
        ("docs/requirements.md", {}, "REQUIREMENT"),
        ("docs/tech_spec.md", {}, "TECHNICAL_SPEC"),
        ("docs/session_module_spec.md", {}, "MODULE_SPEC"),
        ("docs/rpc_interface_spec.md", {}, "INTERFACE_SPEC"),
        ("docs/adr_001.md", {}, "ADR"),
        ("docs/wbs_plan.md", {}, "TASK_PLAN"),
        ("docs/invariants.md", {}, "INVARIANT_DOC"),
        ("docs/verification_report.md", {}, "VERIFICATION_REPORT"),
        ("docs/audit_report.md", {}, "AUDIT_REPORT"),
        ("docs/test_report.md", {}, "TEST_REPORT"),
        ("docs/release_notes.md", {}, "RELEASE_NOTE"),
        ("docs/incident_report.md", {}, "INCIDENT_REPORT"),
        ("docs/maintenance_log.md", {}, "MAINTENANCE_RECORD"),
    ]
    for path, fm, expected in cases:
        assert classify_source_category(path, fm) == expected


def test_p2_golden_corpus_extraction_provenance_ambiguity_and_repeatability(tmp_path: Path) -> None:
    """Golden Corpus produces deterministic, repeatable results with exact line provenance and ambiguity flags."""
    proj_1 = tmp_path / "proj_1"
    proj_2 = tmp_path / "proj_2"
    shutil.copytree(CORPUS_DIR, proj_1)
    shutil.copytree(CORPUS_DIR, proj_2)

    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    registry.register_project("golden_1", proj_1)
    registry.register_project("golden_2", proj_2)

    eng_1 = registry.open_project_engine("golden_1")
    eng_2 = registry.open_project_engine("golden_2")
    try:
        res_1 = eng_1.sync_project_knowledge(proj_1, project_scope="golden_1")
        res_2 = eng_2.sync_project_knowledge(proj_2, project_scope="golden_2")

        assert res_1["discovered"] == 5
        assert res_2["discovered"] == res_1["discovered"]
        assert res_2["extracted"] == res_1["extracted"]
        assert res_1["errors"] == 0
        assert res_1["conflicts"] >= 1  # 03_conflicting_plan.md triggers AUTHORITY_VIOLATION

        state_1 = eng_1.get_project_state("golden_1")
        state_2 = eng_2.get_project_state("golden_2")

        # Deterministic repeatability across independent DBs
        sig_1 = [(i.entity_type, i.canonical_name, i.plan_status, i.source_section) for i in state_1]
        sig_2 = [(i.entity_type, i.canonical_name, i.plan_status, i.source_section) for i in state_2]
        assert sig_1 == sig_2

        names = {i.canonical_name for i in state_1}
        assert "SessionPersistence" in names
        assert "SessionIsolation" in names
        assert "SessionRPC" in names
        assert "INV-EXEC-001" in names
        assert "CheckpointRecovery" in names
        assert "DurableSessionStore" in names

        # Check line provenance & ambiguity on 05_ambiguous_requirements.md
        amb_text = (CORPUS_DIR / "05_ambiguous_requirements.md").read_text(encoding="utf-8")
        fm, body = parse_frontmatter(amb_text)
        amb_items, _ = extract_from_markdown(
            relative_path="05_ambiguous_requirements.md",
            text=body,
            frontmatter=fm,
            source_category="REQUIREMENT",
        )
        fast_sync = next(i for i in amb_items if i.canonical_name == "FastSync")
        assert fast_sync.metadata["ambiguous"] is True
        assert fast_sync.metadata["certainty"] == "UNRESOLVED"
        assert fast_sync.confidence == 0.5
        assert fast_sync.metadata["line_start"] >= 1
    finally:
        eng_1.close()
        eng_2.close()


def test_p2_entity_resolution_candidates_no_silent_automerge(tmp_path: Path) -> None:
    """Ambiguous / fuzzy entity names stage PENDING candidates and never auto-merge."""
    proj_root = tmp_path / "er_proj"
    proj_root.mkdir()
    shutil.copytree(CORPUS_DIR, proj_root / "docs")

    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    registry.register_project("er_proj", proj_root)
    eng = registry.open_project_engine("er_proj")
    try:
        eng.sync_project_knowledge(proj_root, project_scope="er_proj")

        # Exact match
        r_exact = eng.resolve_project_entity("er_proj", "sessionpersistence")
        assert r_exact["match_type"] == "EXACT"
        assert r_exact["resolved"]["canonical_name"] == "SessionPersistence"

        # Normalized unique match
        r_norm = eng.resolve_project_entity("er_proj", "session_persistence")
        assert r_norm["match_type"] == "NORMALIZED_UNIQUE"
        assert r_norm["resolved"]["canonical_name"] == "SessionPersistence"

        # Fuzzy / ambiguous query -> must NOT auto-merge; creates PENDING candidate
        r_fuzzy = eng.resolve_project_entity("er_proj", "SessionPersistance")
        assert r_fuzzy["resolved"] is None
        assert r_fuzzy["ambiguous"] is True
        assert len(r_fuzzy["candidates"]) >= 1

        pending = eng.list_entity_candidates("er_proj", status="PENDING")
        assert any(c["source_name"] == "SessionPersistance" for c in pending)
        cand_id = next(c["candidate_id"] for c in pending if c["source_name"] == "SessionPersistance")

        # Explicit acceptance -> resolves via ALIAS
        accepted = eng.accept_entity_candidate(cand_id)
        assert accepted["status"] == "ACCEPTED"
        r_aliased = eng.resolve_project_entity("er_proj", "SessionPersistance")
        assert r_aliased["match_type"] == "ALIAS"

        # Reversible rejection -> removes alias
        rejected = eng.reject_entity_candidate(cand_id)
        assert rejected["status"] == "REJECTED"
        r_after_reject = eng.resolve_project_entity("er_proj", "SessionPersistance")
        assert r_after_reject["match_type"] != "ALIAS"
    finally:
        eng.close()


def test_p2_unigov_readonly_adapter_preserves_state_db_hash(tmp_path: Path) -> None:
    """UniGov state.db is opened strictly read-only and its SHA-256 hash is 100% unchanged."""
    proj_root = tmp_path / "unigov_proj"
    unigov_dir = proj_root / ".unigov"
    unigov_dir.mkdir(parents=True)
    state_db = unigov_dir / "state.db"

    with sqlite3.connect(str(state_db)) as conn:
        conn.executescript("""
            CREATE TABLE project_vision (
                id INTEGER PRIMARY KEY,
                project_name TEXT,
                core_objective TEXT,
                hard_constraints_json TEXT
            );
            CREATE TABLE tasks (
                task_id TEXT PRIMARY KEY,
                parent_id TEXT,
                level TEXT,
                title TEXT,
                description TEXT,
                status TEXT,
                layer TEXT,
                verify_cmd TEXT
            );
            CREATE TABLE task_dependencies (
                task_id TEXT,
                depends_on_task_id TEXT
            );
            CREATE TABLE invariants (
                invariant_id TEXT PRIMARY KEY,
                layer TEXT,
                title TEXT,
                rule_type TEXT,
                enforcement TEXT,
                source_doc TEXT
            );
            INSERT INTO project_vision VALUES (1, 'UniExec', 'Deterministic Sandboxing', '["No root escalation"]');
            INSERT INTO tasks VALUES ('T-1', NULL, 'MODULE', 'SandboxCore', 'Core bwrap runner', 'COMPLETED', 'LAYER_1_DOMAIN', 'pytest');
            INSERT INTO tasks VALUES ('T-2', 'T-1', 'TASK', 'SessionRecovery', 'Restore sessions', 'READY', 'LAYER_2_DATA', 'pytest');
            INSERT INTO task_dependencies VALUES ('T-2', 'T-1');
            INSERT INTO invariants VALUES ('INV-UG-01', 'LAYER_1_DOMAIN', 'Zero float math', 'STATIC', 'BLOCK_BUILD', 'SPEC.md');
        """)

    before_sha256 = hashlib.sha256(state_db.read_bytes()).hexdigest()

    # Verify raw connection refuses any write
    ro_conn = _open_unigov_readonly(state_db)
    try:
        with pytest.raises(sqlite3.OperationalError):
            ro_conn.execute("DELETE FROM tasks;")
    finally:
        ro_conn.close()

    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    registry.register_project("unigov_proj", proj_root)
    eng = registry.open_project_engine("unigov_proj")
    try:
        sync_res = eng.sync_unigov_plan(proj_root, project_scope="unigov_proj")
        assert sync_res["tasks_read"] == 2
        assert sync_res["dependencies_read"] == 1
        assert sync_res["invariants_read"] == 1

        state = eng.get_project_state("unigov_proj")
        names = {i.canonical_name for i in state}
        assert "SandboxCore" in names
        assert "SessionRecovery" in names
        assert "INV-UG-01" in names

        # UniGov COMPLETED task must NOT be treated as UniVerify VERIFIED
        sr = next(i for i in state if i.canonical_name == "SessionRecovery")
        assert sr.verification_status == "NOT_VERIFIED"
    finally:
        eng.close()

    after_sha256 = hashlib.sha256(state_db.read_bytes()).hexdigest()
    assert before_sha256 == after_sha256
