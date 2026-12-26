#!/usr/bin/env python3
"""P6.4 UniCortex Flagship operator Outcome, Human-Factors & Synthetic Benchmark Evaluation."""
from __future__ import annotations

import copy
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from p3_validator import validate_experience_proposal

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "specs"
NOW = datetime(2026, 12, 23, 18, 45, 0, tzinfo=timezone.utc)


def test_unicortex_pilot_l0_to_l3_outcomes_benchmark_and_fallback() -> None:
    intent = json.loads((SPECS / "fixtures" / "valid" / "intent_retail_synthetic.json").read_text(encoding="utf-8"))
    uxm = json.loads((SPECS / "fixtures" / "valid" / "uxm_valid.json").read_text(encoding="utf-8"))
    base_prop = json.loads((SPECS / "fixtures" / "valid" / "proposal_synthetic_valid.json").read_text(encoding="utf-8"))

    # 1. Counterfactual L0 vs L2 scan-depth comparison on 12-item synthetic triage queue
    urgent_item_id = base_prop["operations"][0]["target_record_id"]
    l0_fifo_queue = [f"item-{i:02d}" for i in range(11)]
    l0_fifo_queue.insert(8, urgent_item_id)  # 9th item in FIFO baseline
    l0_scan_steps = l0_fifo_queue.index(urgent_item_id) + 1

    t0 = time.perf_counter()
    rep, aud = validate_experience_proposal(base_prop, intent, uxm, now=NOW)
    latency_ms = (time.perf_counter() - t0) * 1000.0

    assert rep["disposition"] == "ACCEPT"
    assert latency_ms < 250.0  # deterministic local validation well under interactive budget
    assert all(rep["user_explanation"].get(k) for k in ("summary", "reason", "scope", "expected_effect", "reversal_path"))
    assert aud["event_type"] == "validated"

    # L2 prioritized rank-1 from validated normalized_operations moves urgent item to index 0
    prioritized_ops = sorted(
        (
            op
            for op in rep["normalized_operations"]
            if op.get("op_type") == "prioritize" and "priority_rank" in op.get("parameters", {})
        ),
        key=lambda op: op["parameters"]["priority_rank"],
    )
    assert len(prioritized_ops) >= 1
    target_record = prioritized_ops[0]["target_record_id"]
    l2_queue = [target_record] + [x for x in l0_fifo_queue if x != target_record]
    l2_scan_steps = l2_queue.index(urgent_item_id) + 1
    assert l0_scan_steps == 9
    assert l2_scan_steps == 1
    assert len(l2_queue) == len(l0_fifo_queue)

    # 2. Accessibility hard-gate: font_scale >= 1.5 blocks Compact variant
    uxm_large = copy.deepcopy(uxm)
    uxm_large["explicit_preferences"]["font_scale"] = 1.6
    compact_prop = copy.deepcopy(base_prop)
    compact_prop["operations"][0]["target_component_id"] = "UniMetricCard"
    compact_prop["operations"][0]["parameters"] = {"variant": "Compact", "priority_rank": 1}
    rep_a11y, _ = validate_experience_proposal(compact_prop, intent, uxm_large, now=NOW)
    assert rep_a11y["disposition"] == "REJECT"
    assert any(f["code"] == "P3_A11Y_CONSTRAINT_VIOLATION" for f in rep_a11y["findings"])

    # 3. P6.1 Synthetic Context Fallback: expired signal -> REJECT + L0
    uxm_expired = copy.deepcopy(uxm)
    uxm_expired["inferred_signals"][0]["expires_at"] = "2026-12-23T18:00:00Z"
    rep_exp, _ = validate_experience_proposal(base_prop, intent, uxm_expired, now=NOW)
    assert rep_exp["disposition"] == "REJECT"
    assert rep_exp["fallback_level"] == "L0"

    # 4. L3 ineligible dynamic composition fails closed to L0
    l3_ineligible = copy.deepcopy(base_prop)
    l3_ineligible["operations"][0]["target_component_id"] = "UnverifiedDynamicCanvas"
    rep_l3, _ = validate_experience_proposal(l3_ineligible, intent, uxm, now=NOW)
    assert rep_l3["disposition"] == "REJECT"
    assert rep_l3["fallback_level"] == "L0"
    assert rep_l3["normalized_operations"] == []
