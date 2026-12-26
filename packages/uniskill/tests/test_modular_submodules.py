"""Contract tests for modularized uniskill learning and CLI submodules."""
from __future__ import annotations

from pathlib import Path

from uniskill import trust as trust_facade
from uniskill.cli import app, trust_app
from uniskill.cli_ops import doctor_cmd, register_ops_commands
from uniskill.cli_trust import register_trust_and_lifecycle_commands
from uniskill.cli_trust import trust_app as trust_sub_app
from uniskill.contracts import evidence as evidence_facade
from uniskill.contracts.evidence_models import (
    EvidenceRecord,
    EvidenceType,
    TrustTier,
    evaluate_trust_tier,
)
from uniskill.contracts.evidence_store import ContractPersistenceStore
from uniskill.contracts.lifecycle import SkillLifecycleState
from uniskill.contracts.manifest import ProvenanceRecord, SkillManifest
from uniskill.learning_lifecycle import LearningProposalLedger
from uniskill.learning_models import (
    LEARNING_SCHEMA_VERSION,
    LearningClassification,
    compute_candidate_digest,
    screen_candidate_lesson,
)
from uniskill.learning_telemetry import (
    SkillOutcomeType,
    audit_skill_hygiene,
    compute_skill_effectiveness,
    record_skill_outcome,
)
from uniskill.trust_checks import _scan_filesystem_security, check_compatibility_assurance
from uniskill.trust_models import TrustPolicy, normalize_repo_url


def test_learning_submodules_contracts(tmp_path: Path) -> None:
    assert LEARNING_SCHEMA_VERSION == 1
    digest = compute_candidate_digest("Always validate input bounds.")
    assert len(digest) == 64

    screening = screen_candidate_lesson(
        candidate_lesson="Always validate input bounds before running.",
        source_component="uniskill.cli",
        source_observation_ids=["obs-1"],
    )
    assert screening.accepted is True
    assert screening.classification == LearningClassification.CANDIDATE_LESSON

    db_path = tmp_path / "state.db"
    ledger = LearningProposalLedger(db_path)
    assert ledger.get_schema_version() == LEARNING_SCHEMA_VERSION

    tel_id = record_skill_outcome(
        db_path,
        skill_id="sample-skill",
        outcome=SkillOutcomeType.APPLIED_CLEAN,
    )
    assert tel_id.startswith("tel-")
    eff = compute_skill_effectiveness(db_path, skill_id="sample-skill")
    assert eff["skills"][0]["helpful_count"] == 1

    hygiene = audit_skill_hygiene(tmp_path / "missing-skills")
    assert hygiene["scanned_skills"] == 0


def test_cli_submodules_contracts() -> None:
    assert trust_sub_app is trust_app
    assert callable(doctor_cmd)
    assert callable(register_ops_commands)
    assert callable(register_trust_and_lifecycle_commands)
    registered_names = {
        cmd.name or (cmd.callback.__name__ if cmd.callback else "")
        for cmd in app.registered_commands
    }
    assert {"status", "doctor", "ensure", "outdated", "extract", "compose", "hygiene", "effectiveness"}.issubset(
        registered_names
    )


def test_evidence_models_and_store_contracts(tmp_path: Path) -> None:
    rec = EvidenceRecord(
        evidence_id="ev-1",
        skill_id="mod-skill",
        skill_version="1.0.0",
        evidence_type=EvidenceType.PARSE_VALIDATION,
        issuer_id="uniai",
        verifier_id="univerify",
        purpose="parse-check",
        artifact_digest="a" * 64,
    )
    assert rec.verify_integrity()
    assert evaluate_trust_tier([rec], expected_artifact_digest="a" * 64) == TrustTier.T1_PARSED

    store = ContractPersistenceStore(tmp_path / "contracts.db")
    manifest = SkillManifest(
        skill_id="mod-skill",
        name="Modular Skill",
        version="1.0.0",
        description="Test modular store contract.",
        author="UniAi",
        publisher="uniai-core",
        capabilities=["test"],
        required_permissions=["workspace.read"],
        provenance=ProvenanceRecord(
            source_repo="https://github.com/UniAiOwner/UniForge-2.0",
            source_revision="abc1234",
            publisher_id="uniai-core",
        ),
    )
    digest = store.register_manifest(manifest, "a" * 64)
    assert len(digest) == 64
    state = store.get_state("mod-skill", "1.0.0")
    assert state is not None
    assert state["current_state"] == SkillLifecycleState.DISCOVERED
    assert evidence_facade.ContractPersistenceStore is ContractPersistenceStore
    assert evidence_facade.EvidenceRecord is EvidenceRecord


def test_trust_models_and_checks_contracts(tmp_path: Path) -> None:
    assert normalize_repo_url("HTTPS://GitHub.com/UniAi/Repo.git/") == "https://github.com/uniai/repo"
    skill_dir = tmp_path / "skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text("# Skill", encoding="utf-8")
    fs_ok, fs_err = _scan_filesystem_security(skill_dir)
    assert fs_ok is True
    assert fs_err is None

    policy = TrustPolicy(allowed_permissions=frozenset({"workspace.read"}))
    manifest = SkillManifest(
        skill_id="mod-skill",
        name="Modular Skill",
        version="1.0.0",
        description="Test modular trust checks.",
        author="UniAi",
        publisher="uniai-core",
        capabilities=["test"],
        required_permissions=["workspace.read"],
        provenance=ProvenanceRecord(
            source_repo="https://github.com/UniAiOwner/UniForge-2.0",
            source_revision="abc1234",
            publisher_id="uniai-core",
        ),
    )
    passed: list[str] = []
    failed: list[str] = []
    blockers: list[str] = []
    reasons: list[str] = []
    assert check_compatibility_assurance(
        manifest=manifest,
        policy=policy,
        passed=passed,
        failed=failed,
        blockers=blockers,
        reasons=reasons,
    )
    assert "compatibility.permissions" in passed
    assert trust_facade.TrustPolicy is TrustPolicy
    assert trust_facade._scan_filesystem_security is _scan_filesystem_security


def test_hygiene_directive_conflict_and_domain_scoping(tmp_path: Path) -> None:
    from uniskill.learning_telemetry import audit_skill_hygiene

    s1 = tmp_path / "ui-a"
    s2 = tmp_path / "sec-b"
    s3 = tmp_path / "sec-c"
    for d in (s1, s2, s3):
        d.mkdir(parents=True)

    (s1 / "SKILL.md").write_text("---\nname: ui-a\n---\nAlways align grid cards nicely.\n", encoding="utf-8")
    (s2 / "SKILL.md").write_text(
        "---\nname: sec-b\n---\nAlways validate oauth2 jwt tokens strictly.\n",
        encoding="utf-8",
    )
    (s3 / "SKILL.md").write_text(
        "---\nname: sec-c\n---\nNever validate oauth2 jwt tokens locally.\n",
        encoding="utf-8",
    )

    rep = audit_skill_hygiene(tmp_path)
    assert rep["scanned_skills"] == 3
    assert rep["duplicate_pairs"] == []
    assert rep["conflict_pairs"] == [{"skill_a": "sec-b", "skill_b": "sec-c"}]
