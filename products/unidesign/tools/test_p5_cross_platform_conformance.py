#!/usr/bin/env python3
"""P5.5 Cross-Platform Conformance & Contract Parity Tests (Python P3 + Web TS Adapter Handoff)."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from generate_shared_contracts import OUT_KT, OUT_TS, generate_kotlin, generate_ts
from p3_validator import validate_experience_proposal

ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT.parents[1]
SPECS = ROOT / "specs"
WEB_SDK = REPO_ROOT / "sdk" / "uniui" / "sdk" / "web"
NOW = datetime(2026, 12, 23, 18, 45, 0, tzinfo=timezone.utc)


def test_generated_web_and_kotlin_contracts_have_zero_drift() -> None:
    assert OUT_TS.read_text(encoding="utf-8") == generate_ts(), "sdk/uniui/sdk/web/src/generated_contracts.ts drifted"
    assert OUT_KT.read_text(encoding="utf-8") == generate_kotlin(), "GeneratedSharedContracts.kt drifted"


def test_web_sdk_unit_suite_passes() -> None:
    proc = subprocess.run(["npm", "test"], cwd=WEB_SDK, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Web SDK tests failed:\n{proc.stdout}\n{proc.stderr}"


def _run_web_adapter_handoff(proposal: dict, disposition: str, use_web_catalogue: bool) -> dict:
    node_script = """
import { evaluateWebProposal } from './src/adapter.ts';
import { TRUSTED_COMPONENT_CATALOGUE } from './src/generated_contracts.ts';

const prop = JSON.parse(process.argv[1]);
const disposition = process.argv[2];
const useWebCatalogue = process.argv[3] === 'true';

const baseState = {
  activeLevel: 'L0',
  pinnedLevel: null,
  reducedMotion: false,
  fontScale: 1.0,
  continuity: {
    taskReference: 'synth-task-retail-01',
    userEnteredDrafts: { note: 'keep-me' },
    focusTargetId: null,
    scrollAnchorId: null,
    currentProgress: 0.2
  },
  activePlan: null
};
const conf = {
  confirmedByUser: true,
  confirmationToken: 'conf-token-01',
  confirmedAtEpochMs: 4000,
  expiresAtEpochMs: 9000
};
const webInput = {
  schemaVersion: prop.schema_version,
  catalogueVersion: prop.catalogue_version,
  proposalId: prop.proposal_id,
  disposition,
  targetLevel: prop.target_experience_level,
  taskReference: 'synth-task-retail-01',
  contextExpiresAtEpochMs: 10000,
  nowEpochMs: 5000,
  operations: (prop.operations || []).map(o => ({
    operationId: o.operation_id,
    targetComponentId: o.target_component_id,
    operationType: o.op_type,
    variant: o.parameters?.variant,
    priorityRank: o.parameters?.priority_rank,
    propertyUpdates: o.parameters
  })),
  confirmationEnvelope: conf
};

const catalogue = useWebCatalogue
  ? TRUSTED_COMPONENT_CATALOGUE.map(c =>
      c.componentId === 'UniPanel' ? { ...c, platformSupport: [...c.platformSupport, 'web_react'] } : c
    )
  : TRUSTED_COMPONENT_CATALOGUE;

const res = evaluateWebProposal(webInput, baseState, catalogue);
console.log(JSON.stringify(res));
"""
    proc = subprocess.run(
        [
            "node",
            "--experimental-strip-types",
            "--input-type=module",
            "-e",
            node_script,
            json.dumps(proposal),
            disposition,
            "true" if use_web_catalogue else "false",
        ],
        cwd=WEB_SDK,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Web adapter handoff failed:\n{proc.stdout}\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


def test_cross_platform_parity_on_all_valid_and_adversarial_p3_fixtures() -> None:
    intent = json.loads((SPECS / "fixtures" / "valid" / "intent_retail_synthetic.json").read_text(encoding="utf-8"))
    uxm = json.loads((SPECS / "fixtures" / "valid" / "uxm_valid.json").read_text(encoding="utf-8"))

    valid_files = sorted((SPECS / "fixtures" / "valid").glob("proposal_*.json"))
    adv_files = sorted((SPECS / "fixtures" / "adversarial").glob("proposal_*.json"))
    assert len(valid_files) >= 1, "Expected at least 1 valid proposal fixture"
    assert len(adv_files) >= 4, f"Expected at least 4 adversarial proposal fixtures, got {len(adv_files)}"

    for vf in valid_files:
        prop = json.loads(vf.read_text(encoding="utf-8"))
        py_rep, _ = validate_experience_proposal(prop, intent, uxm, now=NOW)
        assert py_rep["disposition"] == "ACCEPT"
        assert py_rep["fallback_level"] == "L0"

        web_default = _run_web_adapter_handoff(prop, py_rep["disposition"], use_web_catalogue=False)
        assert web_default["kind"] == "FallbackL0"
        assert web_default["reason"] == "PLATFORM_UNSUPPORTED"
        assert web_default["continuity"]["userEnteredDrafts"]["note"] == "keep-me"

        web_enabled = _run_web_adapter_handoff(prop, py_rep["disposition"], use_web_catalogue=True)
        assert web_enabled["kind"] == "Applied"
        assert web_enabled["nextState"]["activeLevel"] == "L2"
        assert web_enabled["continuity"]["userEnteredDrafts"]["note"] == "keep-me"

    # Every adversarial fixture: Python raw validator rejects -> Web post-validation adapter handoff fails closed to L0
    for af in adv_files:
        adv_prop = json.loads(af.read_text(encoding="utf-8"))
        py_rep, _ = validate_experience_proposal(adv_prop, intent, uxm, now=NOW)
        assert py_rep["disposition"] == "REJECT", f"{af.name} was not rejected by Python P3"
        assert py_rep["fallback_level"] == "L0"
        assert len(py_rep["findings"]) >= 1
        assert py_rep["normalized_operations"] == []

        web_handoff = _run_web_adapter_handoff(adv_prop, py_rep["disposition"], use_web_catalogue=True)
        assert web_handoff["kind"] == "FallbackL0", f"Web adapter did not fail closed on {af.name}"
        assert web_handoff["nextState"]["activeLevel"] == "L0"
        assert web_handoff["continuity"]["userEnteredDrafts"]["note"] == "keep-me"
