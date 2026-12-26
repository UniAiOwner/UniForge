"""Unit tests for `unimemory.project_intelligence.authority` transition invariants."""

from __future__ import annotations

from unimemory.project_intelligence.authority import (
    classify_source_category,
    determine_allowed_statuses,
)


def test_classify_source_category_deterministic_rules() -> None:
    assert classify_source_category("src/app/main.py", {}) == "SOURCE_CODE"
    assert classify_source_category("docs/ADR-001.md", {}) == "ADR"
    assert classify_source_category("docs/notes.md", {"document_type": "TEST_REPORT"}) == "TEST_REPORT"
    assert classify_source_category("PLANNING/master_roadmap.md", {}) == "MASTER_PLAN"


def test_determine_allowed_statuses_enforces_authority_boundaries() -> None:
    # Plan cannot self-approve without approved_by and cannot claim IMPLEMENTED/VERIFIED
    plan_s, impl_s, ver_s, warns = determine_allowed_statuses(
        "MASTER_PLAN",
        {"status": "APPROVED", "implementation_status": "IMPLEMENTED", "verification_status": "VERIFIED"},
    )
    assert plan_s == "PROPOSED"
    assert impl_s == "NOT_STARTED"
    assert ver_s == "NOT_VERIFIED"
    assert len(warns) == 3

    # Plan with explicit approved_by becomes APPROVED
    plan_ok, _, _, warns_ok = determine_allowed_statuses(
        "MASTER_PLAN",
        {"status": "APPROVED", "approved_by": "Shoeb Ahmad"},
    )
    assert plan_ok == "APPROVED"
    assert warns_ok == []

    # Verification authority can establish VERIFIED
    _, _, ver_ok, ver_warns = determine_allowed_statuses(
        "TEST_REPORT",
        {"verification_status": "VERIFIED"},
    )
    assert ver_ok == "VERIFIED"
    assert ver_warns == []
