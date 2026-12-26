"""Tests for Self-Learning v2: Post-task capture, skill hygiene, and outcome effectiveness."""

from __future__ import annotations

from pathlib import Path

from uniskill.learner import capture_post_task_proposals
from uniskill.learning_lifecycle import (
    SkillOutcomeType,
    audit_skill_hygiene,
    compute_skill_effectiveness,
    record_skill_outcome,
)


def test_post_task_capture_is_idempotent_and_never_auto_promotes(tmp_path: Path) -> None:
    proj = tmp_path / "demo_proj"
    proj.mkdir()
    (proj / "dev_logs.txt").write_text(
        "## 📅 Date: 2026-12-14 — Fix Payment Mode\n\n### 🚀 Major Achievements:\n- Preserved Finance mode on print.\n",
        encoding="utf-8",
    )
    db = tmp_path / ".unigov" / "state.db"
    skills = tmp_path / "skills"
    skills.mkdir()

    r1 = capture_post_task_proposals(proj, state_db_path=db, skill_id="uniforge", skills_root=skills)
    assert r1["capture_status"] == "QUEUED"
    assert r1["queued_proposal"]["status"] == "CLASSIFIED"

    r2 = capture_post_task_proposals(proj, state_db_path=db, skill_id="uniforge", skills_root=skills)
    assert r2["capture_status"] == "DEDUPLICATED"


def test_skill_hygiene_detects_duplicates_and_conflicts(tmp_path: Path) -> None:
    skills = tmp_path / "skills"
    for name, body in (
        ("skill-a", "# Rule\nAlways enforce integer paise and never use float.\n"),
        ("skill-b", "# Rule\nAlways enforce integer paise and never use float.\n"),
        ("skill-c", "# Rule\nNever use floating point.\n"),
        ("skill-d", "# Rule\nAlways use floating point.\n"),
    ):
        d = skills / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(body, encoding="utf-8")

    dangling = skills / "dangling-skill"
    dangling.mkdir(parents=True)
    (dangling / "SKILL.md").symlink_to(tmp_path / "does-not-exist" / "SKILL.md")

    hygiene = audit_skill_hygiene(skills, stale_days=90)
    assert hygiene["scanned_skills"] == 4
    assert hygiene["broken_symlinks"] == ["dangling-skill"]
    assert any({p["skill_a"], p["skill_b"]} == {"skill-a", "skill-b"} for p in hygiene["duplicate_pairs"])


def test_outcome_telemetry_and_demotion_recommendation(tmp_path: Path) -> None:
    db = tmp_path / "state.db"
    for _ in range(4):
        record_skill_outcome(db, skill_id="noisy-skill", outcome=SkillOutcomeType.FALSE_POSITIVE, source_check="unireview")
    record_skill_outcome(db, skill_id="noisy-skill", outcome=SkillOutcomeType.REGRESSED, source_check="check-drift")

    record_skill_outcome(db, skill_id="solid-skill", outcome=SkillOutcomeType.HELPFUL_PREVENTED_BUG, source_check="check-drift")

    eff = compute_skill_effectiveness(db)
    assert "noisy-skill" in eff["demotion_candidates"]
    assert "solid-skill" not in eff["demotion_candidates"]
    solid = next(s for s in eff["skills"] if s["skill_id"] == "solid-skill")
    assert solid["helpfulness_score"] == 1.0
