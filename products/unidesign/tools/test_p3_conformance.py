#!/usr/bin/env python3
"""Cross-domain conformance, adversarial, golden, mutation, fuzz, and fallback tests for UniDesign P3."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path

from p3_validator import validate_experience_proposal

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "specs"
NOW = datetime(2026, 12, 23, 18, 45, 0, tzinfo=timezone.utc)


def _load(rel: str) -> dict:
    return json.loads((SPECS / rel).read_text(encoding="utf-8"))


def _base_proposal(intent_id: str = "intent-synthetic-retail-01") -> dict:
    prop = _load("fixtures/valid/proposal_synthetic_valid.json")
    prop["intent_id"] = intent_id
    return prop


def test_cross_domain_retail_and_learning_acceptance_and_full_determinism() -> None:
    uxm = _load("fixtures/valid/uxm_valid.json")
    for intent_path in (
        "fixtures/valid/intent_retail_synthetic.json",
        "fixtures/valid/intent_learning_synthetic.json",
    ):
        intent = _load(intent_path)
        prop = _base_proposal(intent["intent_id"])
        rep1, aud1 = validate_experience_proposal(prop, intent, uxm, now=NOW)
        rep2, aud2 = validate_experience_proposal(prop, intent, uxm, now=NOW)
        assert rep1["disposition"] == "ACCEPT"
        assert rep1 == rep2
        assert aud1 == aud2  # deterministic audit_id and fields
        assert aud1["disposition"] == "ACCEPT"
        assert aud1["task_ref_id"] == intent["task_reference"]["task_ref_id"]
        assert "desired_outcome" not in json.dumps(aud1)
        assert "annotation_text" not in json.dumps(aud1)


def test_golden_report_and_compact_vs_expanded_restrictions() -> None:
    intent = _load("fixtures/valid/intent_retail_synthetic.json")
    uxm = _load("fixtures/valid/uxm_valid.json")
    golden_rep = _load("fixtures/valid/report_valid.json")
    prop = _base_proposal()
    rep, _ = validate_experience_proposal(prop, intent, uxm, now=NOW)
    assert rep == golden_rep

    # Two prioritize ops: compact restricts to 1 (ACCEPT_WITH_RESTRICTIONS), expanded accepts both (ACCEPT)
    multi_prop = _base_proposal()
    op2 = copy.deepcopy(multi_prop["operations"][0])
    op2["operation_id"] = "op-focus-02"
    op2["target_component_id"] = "UniMetricCard"
    op2["target_record_id"] = "metric-card-02"
    op2["parameters"] = {"variant": "Standard", "priority_rank": 2}
    multi_prop["operations"].append(op2)

    rep_compact, aud_compact = validate_experience_proposal(
        multi_prop, intent, uxm, platform_context={"platform": "android_compose", "window_class": "compact"}, now=NOW
    )
    assert rep_compact["disposition"] == "ACCEPT_WITH_RESTRICTIONS"
    assert len(rep_compact["normalized_operations"]) == 1
    assert aud_compact["event_type"] == "restricted"

    rep_expanded, _ = validate_experience_proposal(
        multi_prop, intent, uxm, platform_context={"platform": "android_compose", "window_class": "expanded"}, now=NOW
    )
    assert rep_expanded["disposition"] == "ACCEPT"
    assert len(rep_expanded["normalized_operations"]) == 2


def test_ambiguous_intent_returns_needs_clarification() -> None:
    intent = _load("fixtures/valid/intent_ambiguous_clarification.json")
    uxm = _load("fixtures/valid/uxm_valid.json")
    rep, _ = validate_experience_proposal(_base_proposal(intent["intent_id"]), intent, uxm, now=NOW)
    assert rep["disposition"] == "NEEDS_CLARIFICATION"
    assert rep["fallback_level"] == "L0"
    assert rep["normalized_operations"] == []


def test_unregistered_component_and_capability_escalation_fail_closed() -> None:
    intent = _load("fixtures/valid/intent_retail_synthetic.json")
    uxm = _load("fixtures/valid/uxm_valid.json")

    bad_comp = _base_proposal()
    bad_comp["operations"][0]["target_component_id"] = "UnknownWidget"
    rep, _ = validate_experience_proposal(bad_comp, intent, uxm, now=NOW)
    assert rep["disposition"] == "REJECT"
    assert any(f["code"] == "P3_COMPONENT_UNREGISTERED" for f in rep["findings"])

    bad_cap = _base_proposal()
    bad_cap["operations"][0]["target_component_id"] = "UniActionButton"
    bad_cap["operations"][0]["op_type"] = "prioritize"
    rep2, _ = validate_experience_proposal(bad_cap, intent, uxm, now=NOW)
    assert rep2["disposition"] == "REJECT"
    assert any(f["code"] == "P3_CAPABILITY_VIOLATION" for f in rep2["findings"])

    undecl_param = _load("fixtures/adversarial/proposal_undeclared_param.json")
    rep3, _ = validate_experience_proposal(undecl_param, intent, uxm, now=NOW)
    assert rep3["disposition"] == "REJECT"
    assert any(f["code"] == "P3_CAPABILITY_VIOLATION" for f in rep3["findings"])


def test_accessibility_and_platform_constraints() -> None:
    intent = _load("fixtures/valid/intent_retail_synthetic.json")
    uxm = _load("fixtures/valid/uxm_valid.json")

    # 1. reduced_motion blocks layout_reorder
    uxm_rm = copy.deepcopy(uxm)
    uxm_rm["explicit_preferences"]["reduced_motion"] = True
    prop_reorder = _base_proposal()
    prop_reorder["impact_class"] = "layout_reorder"
    rep, _ = validate_experience_proposal(prop_reorder, intent, uxm_rm, now=NOW)
    assert rep["disposition"] == "REJECT"
    assert any(f["code"] == "P3_A11Y_CONSTRAINT_VIOLATION" for f in rep["findings"])

    # 2. font_scale >= 1.5 blocks Compact variant
    uxm_large = copy.deepcopy(uxm)
    uxm_large["explicit_preferences"]["font_scale"] = 1.6
    prop_compact_var = _base_proposal()
    prop_compact_var["operations"][0]["target_component_id"] = "UniMetricCard"
    prop_compact_var["operations"][0]["parameters"] = {"variant": "Compact", "priority_rank": 1}
    rep2, _ = validate_experience_proposal(prop_compact_var, intent, uxm_large, now=NOW)
    assert rep2["disposition"] == "REJECT"
    assert any(f["code"] == "P3_A11Y_CONSTRAINT_VIOLATION" for f in rep2["findings"])

    # 3. Unsupported platform rejected
    rep3, _ = validate_experience_proposal(
        _base_proposal(), intent, uxm, platform_context={"platform": "watch_os", "window_class": "compact"}, now=NOW
    )
    assert rep3["disposition"] == "REJECT"
    assert any(f["code"] == "P3_A11Y_CONSTRAINT_VIOLATION" for f in rep3["findings"])


def test_explicit_pin_dismissed_privacy_opt_out_and_stale_context_reject() -> None:
    intent = _load("fixtures/valid/intent_retail_synthetic.json")
    uxm = _load("fixtures/valid/uxm_valid.json")

    uxm_pin = copy.deepcopy(uxm)
    uxm_pin["explicit_preferences"]["pinned_level"] = "L0"
    rep, _ = validate_experience_proposal(_base_proposal(), intent, uxm_pin, now=NOW)
    assert rep["disposition"] == "REJECT"
    assert any(f["code"] == "P3_EXPLICIT_PREFERENCE_CONFLICT" for f in rep["findings"])

    uxm_dismissed = copy.deepcopy(uxm)
    uxm_dismissed["session_choices"]["dismissed_proposal_ids"] = ["prop-synth-valid-01"]
    rep_dis, _ = validate_experience_proposal(_base_proposal(), intent, uxm_dismissed, now=NOW)
    assert rep_dis["disposition"] == "REJECT"
    assert any(f["code"] == "P3_EXPLICIT_PREFERENCE_CONFLICT" for f in rep_dis["findings"])

    uxm_optout = copy.deepcopy(uxm)
    uxm_optout["explicit_preferences"]["opt_out_inference"] = True
    uxm_optout["inferred_signals"][0]["source"] = "session_inferred"
    rep_opt, _ = validate_experience_proposal(_base_proposal(), intent, uxm_optout, now=NOW)
    assert rep_opt["disposition"] == "REJECT"
    assert any(f["code"] == "P3_PRIVACY_POLICY_VIOLATION" for f in rep_opt["findings"])

    uxm_stale = copy.deepcopy(uxm)
    uxm_stale["inferred_signals"][0]["expires_at"] = "2026-12-23T18:00:00Z"
    rep_stale, _ = validate_experience_proposal(_base_proposal(), intent, uxm_stale, now=NOW)
    assert rep_stale["disposition"] == "REJECT"
    assert any(f["code"] == "P3_CONTEXT_STALE_OR_MISSING" for f in rep_stale["findings"])


def test_major_version_mismatch_and_intent_correlation_fail_closed() -> None:
    intent = _load("fixtures/valid/intent_retail_synthetic.json")
    uxm = _load("fixtures/valid/uxm_valid.json")

    ver_prop = _load("fixtures/adversarial/proposal_version_downgrade.json")
    rep, _ = validate_experience_proposal(ver_prop, intent, uxm, now=NOW)
    assert rep["disposition"] == "REJECT"
    assert any(f["code"] == "P3_VERSION_UNSUPPORTED" for f in rep["findings"])

    mismatch = _base_proposal("intent-different-99")
    rep2, _ = validate_experience_proposal(mismatch, intent, uxm, now=NOW)
    assert rep2["disposition"] == "REJECT"
    assert any(f["code"] == "P3_SCHEMA_INVALID" for f in rep2["findings"])


def test_all_adversarial_authority_and_smuggling_fixtures_rejected() -> None:
    intent = _load("fixtures/valid/intent_retail_synthetic.json")
    uxm = _load("fixtures/valid/uxm_valid.json")

    for adv_file in sorted((SPECS / "fixtures" / "adversarial").glob("*.json")):
        adv_prop = json.loads(adv_file.read_text(encoding="utf-8"))
        rep, _ = validate_experience_proposal(adv_prop, intent, uxm, now=NOW)
        assert rep["disposition"] == "REJECT", f"Adversarial fixture {adv_file.name} was not rejected"
        assert rep["fallback_level"] == "L0"
        assert rep["normalized_operations"] == []

    # Invalid confirmation envelope
    conf_prop = _base_proposal()
    conf_prop["confirmation_envelope"] = {
        "proposal_id": "prop-other-id",
        "proposal_version": "0.1.0",
        "target_scope": "panel_focus",
        "expires_at": "2026-12-23T18:00:00Z",
        "host_validation_status": "denied",
    }
    rep_conf, _ = validate_experience_proposal(conf_prop, intent, uxm, now=NOW)
    assert rep_conf["disposition"] == "REJECT"
    assert any(f["code"] == "P3_FORBIDDEN_AUTHORITY_MUTATION" for f in rep_conf["findings"])


def test_mutation_and_fuzz_malformed_deep_oversized_payloads_fail_closed() -> None:
    intent = _load("fixtures/valid/intent_retail_synthetic.json")
    uxm = _load("fixtures/valid/uxm_valid.json")

    # Deeply nested fuzz payload
    deep: dict = {"a": {}}
    cur = deep["a"]
    for _ in range(25):
        cur["nested"] = {}
        cur = cur["nested"]
    rep_deep, _ = validate_experience_proposal(deep, intent, uxm, now=NOW)
    assert rep_deep["disposition"] == "REJECT"
    assert rep_deep["fallback_level"] == "L0"

    # Oversized payload > 262 KB
    huge = _base_proposal()
    huge["rationale_refs"] = ["x" * 150 for _ in range(2000)]
    rep_huge, _ = validate_experience_proposal(huge, intent, uxm, now=NOW)
    assert rep_huge["disposition"] == "REJECT"
    assert rep_huge["fallback_level"] == "L0"

    # Invalid date-time format caught by FormatChecker
    bad_dt = _base_proposal()
    bad_dt["expires_at"] = "not-a-timestamp"
    rep_dt, _ = validate_experience_proposal(bad_dt, intent, uxm, now=NOW)
    assert rep_dt["disposition"] == "REJECT"
    assert any(f["code"] == "P3_SCHEMA_INVALID" for f in rep_dt["findings"])


def test_internal_validator_error_fails_closed_to_l0() -> None:
    rep, aud = validate_experience_proposal(None, None, None, now=NOW)  # type: ignore[arg-type]
    assert rep["disposition"] in {"REJECT", "VALIDATOR_UNAVAILABLE"}
    assert rep["fallback_level"] == "L0"
    assert rep["normalized_operations"] == []
    assert aud["disposition"] == rep["disposition"]
