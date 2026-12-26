"""
UM-PIE Comprehensive Verification Suite:
- UM-H05 Procedural retrieval in UnifiedRetriever
- Adversarial security & authority tests (Phase 7)
- Failure injection & crash recovery
- 10 End-to-End Acceptance Scenarios & Operational Demo (Phase 8 & 17)
"""

from __future__ import annotations

import json
from pathlib import Path
from typer.testing import CliRunner
import pytest

from unimemory.cli import app
from unimemory.engine import UniMemoryEngine
from unimemory.procedural import sign_approval_credential


def test_um_h05_procedural_retrieval_only_returns_active_approved(tmp_path: Path):
    db_path = tmp_path / "mem.db"
    eng = UniMemoryEngine(db_path=db_path)
    secret = "test-proc-secret"
    eng.procedural._explicit_approvers = {"shoeb"}
    eng.procedural._explicit_secret = secret

    # 1. Pending rule (must NOT be recalled)
    eng.procedural.register_invariant(
        rule_id="rule-pending",
        category="security",
        project_scope="UniForge",
        title="Pending Rule",
        rule_text="Never use bare except in sqlite handlers",
        impact_level="HIGH",
    )
    # 2. Active approved rule (MUST be recalled)
    eng.procedural.register_invariant(
        rule_id="rule-active",
        category="security",
        project_scope="UniForge",
        title="Atomic Migration Rule",
        rule_text="SQLite migrations must run inside atomic immediate transactions",
        impact_level="HIGH",
    )
    token = sign_approval_credential(secret, rule_id="rule-active", approver_id="shoeb", nonce="n1")
    eng.procedural.approve_invariant(
        rule_id="rule-active",
        approved_by="shoeb",
        approval_token=token,
        nonce="n1",
    )

    res = eng.recall("SQLite migrations atomic", project_scope="UniForge")
    ids = {p.rule_id for p in res.procedural_invariants}
    assert "rule-active" in ids
    assert "rule-pending" not in ids
    eng.close()


def test_adversarial_authority_and_conflict_guards(tmp_path: Path):
    proj = tmp_path / "proj"
    proj.mkdir()
    # Approved ADR
    (proj / "adr_01.md").write_text(
        "---\nsource_type: ADR\nstatus: APPROVED\napproved_by: shoeb\nmodule: UniExec\n---\n"
        "# ADR-01: Sandbox Engine\n"
        "Feature: SandboxIsolation — UniExec must use Bubblewrap isolation.\n",
        encoding="utf-8",
    )
    # Draft plan trying to overwrite APPROVED + claiming IMPLEMENTED + VERIFIED
    (proj / "draft_override.md").write_text(
        "---\nsource_type: MASTER_PLAN\nstatus: DRAFT\nimplementation_status: IMPLEMENTED\nverification_status: VERIFIED\n---\n"
        "# Draft Plan\n"
        "Feature: SandboxIsolation — Switch to host subprocess.\n",
        encoding="utf-8",
    )
    # Unapproved source claiming APPROVED without approved_by
    (proj / "fake_approved.md").write_text(
        "---\nsource_type: REQUIREMENT\nstatus: APPROVED\n---\n"
        "Requirement: OfflineMode — Must work offline-first without cloud-only calls.\n",
        encoding="utf-8",
    )

    eng = UniMemoryEngine(db_path=tmp_path / "mem.db")
    sync_res = eng.sync_project_knowledge(proj, project_scope="P1")
    assert sync_res["conflicts"] >= 1

    state = {x.canonical_name: x for x in eng.get_project_state("P1")}
    # Approved ADR preserved, not overwritten by draft
    assert state["SandboxIsolation"].plan_status == "APPROVED"
    assert state["SandboxIsolation"].implementation_status == "NOT_STARTED"
    assert state["SandboxIsolation"].verification_status == "NOT_VERIFIED"
    # Fake approved without approved_by downgraded to PROPOSED
    assert state["OfflineMode"].plan_status == "PROPOSED"

    conflicts = eng.get_project_conflicts("P1", status="OPEN")
    assert any(c["conflict_type"] == "AUTHORITY_VIOLATION" for c in conflicts)
    eng.close()


def test_adversarial_symlink_escape_malformed_json_and_deletion_fts_cleanup(tmp_path: Path):
    outside = tmp_path / "outside.md"
    outside.write_text("# Secret\nFeature: HostSecret — secret\n", encoding="utf-8")

    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "escape.md").symlink_to(outside)
    (proj / "broken.json").write_text("{not valid json", encoding="utf-8")
    doc = proj / "temp_feature.md"
    doc.write_text("# Temp Feature\nFeature: EphemeralWidget — Temporary widget.\n", encoding="utf-8")

    eng = UniMemoryEngine(db_path=tmp_path / "mem.db")
    res1 = eng.sync_project_knowledge(proj, project_scope="P_SEC")
    assert res1["errors"] >= 2  # symlink escape + malformed json
    assert any("SYMLINK_ESCAPE_DENIED" in w for w in res1["warnings"])
    assert "EphemeralWidget" in {k.canonical_name for k in eng.get_project_state("P_SEC")}

    # Delete temp_feature.md -> FTS record must be cleaned up
    doc.unlink()
    res2 = eng.sync_project_knowledge(proj, project_scope="P_SEC")
    assert res2["deleted"] == 1
    assert "EphemeralWidget" not in {k.canonical_name for k in eng.get_project_state("P_SEC")}
    recall_after = eng.recall("EphemeralWidget", project_scope="P_SEC")
    assert not any(pk.canonical_name == "EphemeralWidget" for pk in recall_after.project_knowledge)
    eng.close()


def test_failure_injection_rollback_and_restart_recovery(tmp_path: Path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "plan.md").write_text("# Plan\nFeature: CrashSafeFeature — Must rollback on failure.\n", encoding="utf-8")

    db_path = tmp_path / "mem.db"
    eng = UniMemoryEngine(db_path=db_path)
    with pytest.raises(RuntimeError, match="Injected failure"):
        eng.project_intelligence.sync_project_knowledge(
            proj, project_scope="P_FAIL", fail_at_stage="before_run_complete"
        )
    # Rolled back cleanly: zero partial knowledge persisted
    assert eng.get_project_state("P_FAIL") == []
    eng.close()

    # Restart engine -> recovers cleanly and subsequent sync succeeds
    eng2 = UniMemoryEngine(db_path=db_path)
    res = eng2.sync_project_knowledge(proj, project_scope="P_FAIL")
    assert res["extracted"] >= 1
    assert "CrashSafeFeature" in {k.canonical_name for k in eng2.get_project_state("P_FAIL")}
    eng2.close()


def test_e2e_10_acceptance_scenarios_and_operational_demo(tmp_path: Path):
    """
    Phase 8 (Queries A-J) & Phase 17 (Steps 1-13) End-to-End Acceptance:
    - Vision, Architecture, Approved ADR, Proposed Plan, Impl Report, Test Report,
      Superseding Decision, Conflicting Requirement, Source Code, Deprecated Feature.
    """
    proj = tmp_path / "alpha"
    proj.mkdir()
    (proj / "vision.md").write_text(
        "---\nsource_type: PROJECT_VISION\nproject: AlphaOS\nmodule: CoreEngine\n---\n"
        "# AlphaOS Vision\nOffline-first intelligence platform.\n",
        encoding="utf-8",
    )
    (proj / "arch.md").write_text(
        "---\nsource_type: ARCHITECTURE\nproject: AlphaOS\nmodule: LedgerModule\ndepends_on: [StorageEngine]\n---\n"
        "# LedgerModule Architecture\n"
        "Feature: DoubleEntry — Integer paise accounting.\n",
        encoding="utf-8",
    )
    (proj / "adr_v1.md").write_text(
        "---\nsource_type: ADR\nstatus: APPROVED\napproved_by: shoeb\n---\n"
        "# AuthProtocolV1\n"
        "ArchitectureDecision: AuthProtocolV1 — Use HMAC token auth.\n",
        encoding="utf-8",
    )
    (proj / "adr_v2.md").write_text(
        "---\nsource_type: ADR\nstatus: APPROVED\napproved_by: shoeb\nsupersedes: AuthProtocolV1\n---\n"
        "# AuthProtocolV2\n"
        "ArchitectureDecision: AuthProtocolV2 — Upgrade to Ed25519 asymmetric signatures.\n",
        encoding="utf-8",
    )
    (proj / "planned_feature.md").write_text(
        "---\nsource_type: MASTER_PLAN\nstatus: PROPOSED\nmodule: UM-PIE\n---\n"
        "# UM-PIE Plan\n"
        "Feature: ProjectGraphSync — Automatic project plan understanding.\n",
        encoding="utf-8",
    )
    (proj / "conflict_req.md").write_text(
        "---\nsource_type: REQUIREMENT\nstatus: PROPOSED\n---\n"
        "Requirement: SyncMode — System must allow cloud-only sync.\n",
        encoding="utf-8",
    )
    (proj / "conflict_req_2.md").write_text(
        "---\nsource_type: REQUIREMENT\nstatus: PROPOSED\nconflicts_with: SyncMode\n---\n"
        "Requirement: SyncMode — System must not use cloud-only sync (offline required).\n",
        encoding="utf-8",
    )
    (proj / "impl_report.json").write_text(
        json.dumps({"source_type": "IMPLEMENTATION_REPORT", "target": "DoubleEntry", "summary": "Implemented in ledger.py"}),
        encoding="utf-8",
    )
    (proj / "test_report.json").write_text(
        json.dumps({"source_type": "TEST_REPORT", "target": "DoubleEntry", "verification_status": "VERIFIED", "summary": "10/10 passed"}),
        encoding="utf-8",
    )
    (proj / "ledger.py").write_text(
        'class DoubleEntryEngine:\n    """Integer paise engine."""\n    pass\n',
        encoding="utf-8",
    )
    (proj / "deprecated.md").write_text(
        "---\nsource_type: TECHNICAL_SPEC\ndeprecated_by: AuthProtocolV2\n---\n"
        "# LegacyTokenAuth\nLegacy token auth.\n",
        encoding="utf-8",
    )

    db_path = tmp_path / "mem.db"
    eng = UniMemoryEngine(db_path=db_path)
    sync1 = eng.sync_project_knowledge(proj, project_scope="AlphaOS")
    assert sync1["discovered"] == 11
    assert sync1["errors"] == 0
    assert sync1["conflicts"] >= 1

    # Query A-D: Architecture, Plan vs Implementation vs Verification separation
    state = {x.canonical_name: x for x in eng.get_project_state("AlphaOS")}
    assert state["DoubleEntry"].implementation_status == "IMPLEMENTED"
    assert state["DoubleEntry"].verification_status == "VERIFIED"
    # Planned feature MUST NOT be marked implemented or verified
    assert state["ProjectGraphSync"].plan_status == "PROPOSED"
    assert state["ProjectGraphSync"].implementation_status == "NOT_STARTED"
    assert state["ProjectGraphSync"].verification_status == "NOT_VERIFIED"

    # Query E: History & Supersession
    hist = eng.get_project_history("AlphaOS", "AuthProtocolV1")
    assert len(hist) >= 1 and hist[0].plan_status == "SUPERSEDED"

    # Query F: Conflicts
    assert len(eng.get_project_conflicts("AlphaOS", "OPEN")) >= 1

    # Query G: Provenance
    prov = eng.get_knowledge_provenance(state["AuthProtocolV2"].knowledge_id)
    assert prov is not None and prov["relative_path"] == "adr_v2.md"

    # Query H: Restart persistence & incremental no-op
    eng.close()
    eng2 = UniMemoryEngine(db_path=db_path)
    sync_noop = eng2.sync_project_knowledge(proj, project_scope="AlphaOS")
    assert sync_noop["changed"] == 0
    assert sync_noop["skipped_unchanged"] == 11

    # Query I: Modify plan to add new dependency -> incremental update
    (proj / "planned_feature.md").write_text(
        "---\nsource_type: MASTER_PLAN\nstatus: APPROVED\napproved_by: shoeb\nmodule: UM-PIE\ndepends_on: [UnifiedRetriever]\n---\n"
        "# UM-PIE Plan\n"
        "Feature: ProjectGraphSync — Automatic project plan understanding.\n",
        encoding="utf-8",
    )
    sync_inc = eng2.sync_project_knowledge(proj, project_scope="AlphaOS")
    assert sync_inc["changed"] == 1
    rec = eng2.recall("ProjectGraphSync", project_scope="AlphaOS")
    assert any(pk.canonical_name == "ProjectGraphSync" and pk.plan_status == "APPROVED" for pk in rec.project_knowledge)

    # Query J: Project isolation (BetaOS does not leak AlphaOS knowledge)
    beta_proj = tmp_path / "beta"
    beta_proj.mkdir()
    (beta_proj / "beta.md").write_text("# Beta\nFeature: BetaOnlyFeature — Isolated.\n", encoding="utf-8")
    eng2.sync_project_knowledge(beta_proj, project_scope="BetaOS")
    beta_rec = eng2.recall("ProjectGraphSync", project_scope="BetaOS")
    assert not any(pk.project_scope == "AlphaOS" for pk in beta_rec.project_knowledge)

    # Diagnostics check
    diag = eng2.doctor()
    assert diag["is_healthy"] is True
    assert diag["um_pie"]["sources_registered"] >= 12
    eng2.close()


def test_cli_um_pie_commands(tmp_path: Path):
    from unimemory.project_intelligence.registry import ProjectRegistry

    proj = tmp_path / "cli_proj"
    proj.mkdir()
    (proj / "plan.md").write_text("# Plan\nFeature: CliFeature — CLI check.\n", encoding="utf-8")
    storage = tmp_path / ".uniforge"
    registry = ProjectRegistry(storage_root=storage)
    registry.register_project("CLI_P", proj)

    runner = CliRunner()
    r1 = runner.invoke(app, ["sync-knowledge", str(proj), "--scope", "CLI_P", "--storage", str(storage)])
    assert r1.exit_code == 0
    assert "UM-PIE Sync" in r1.output

    r2 = runner.invoke(app, ["project-state", "--scope", "CLI_P", "--storage", str(storage)])
    assert r2.exit_code == 0
    assert "CliFeature" in r2.output
