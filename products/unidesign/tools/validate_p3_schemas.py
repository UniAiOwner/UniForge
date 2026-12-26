#!/usr/bin/env python3
"""Deterministic validator for UniDesign P3 JSON Schemas and synthetic/adversarial fixtures."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
from jsonschema import FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "specs"
_FORMAT_CHECKER = FormatChecker()


def build_registry() -> Registry:
    resources = []
    for schema_path in sorted(SPECS.rglob("*.schema.json")):
        data = json.loads(schema_path.read_text(encoding="utf-8"))
        schema_id = data.get("$id")
        if schema_id:
            resources.append((schema_id, Resource.from_contents(data)))
    return Registry().with_resources(resources)


def pick_schema(fixture_name: str) -> Path:
    if fixture_name.startswith("intent_"):
        return SPECS / "intent" / "intent.schema.json"
    if fixture_name.startswith("goal_"):
        return SPECS / "intent" / "goal.schema.json"
    if fixture_name.startswith("context_"):
        return SPECS / "context" / "context-signal.schema.json"
    if fixture_name.startswith("uxm_"):
        return SPECS / "context" / "ux-model.schema.json"
    if fixture_name.startswith("component_"):
        return SPECS / "catalogue" / "component.schema.json"
    if fixture_name.startswith("proposal_"):
        return SPECS / "proposal" / "experience-proposal.schema.json"
    if fixture_name.startswith("report_"):
        return SPECS / "validation" / "validation-report.schema.json"
    if fixture_name.startswith("audit_"):
        return SPECS / "audit" / "audit-record.schema.json"
    raise ValueError(f"Cannot infer schema for fixture: {fixture_name}")


def main() -> int:
    registry = build_registry()
    valid_dir = SPECS / "fixtures" / "valid"
    invalid_dir = SPECS / "fixtures" / "invalid"
    adversarial_dir = SPECS / "fixtures" / "adversarial"

    # Validate all P2 component catalogue entries against component.schema.json
    comp_schema = json.loads((SPECS / "catalogue" / "component.schema.json").read_text(encoding="utf-8"))
    catalogue_data = json.loads((SPECS / "catalogue" / "p2_component_catalogue.json").read_text(encoding="utf-8"))
    comp_validator = jsonschema.Draft202012Validator(comp_schema, registry=registry, format_checker=_FORMAT_CHECKER)
    for entry in catalogue_data.get("components", []):
        comp_validator.validate(entry)

    valid_count = 0
    for fpath in sorted(valid_dir.glob("*.json")):
        schema = json.loads(pick_schema(fpath.name).read_text(encoding="utf-8"))
        instance = json.loads(fpath.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(schema, registry=registry, format_checker=_FORMAT_CHECKER).validate(instance)
        valid_count += 1

    invalid_count = 0
    for fpath in sorted(invalid_dir.glob("*.json")):
        schema = json.loads(pick_schema(fpath.name).read_text(encoding="utf-8"))
        instance = json.loads(fpath.read_text(encoding="utf-8"))
        try:
            jsonschema.Draft202012Validator(schema, registry=registry, format_checker=_FORMAT_CHECKER).validate(instance)
            print(f"FAIL: Invalid fixture unexpectedly passed: {fpath.name}", file=sys.stderr)
            return 1
        except jsonschema.ValidationError:
            invalid_count += 1

    adv_count = len(list(sorted(adversarial_dir.glob("*.json")))) if adversarial_dir.exists() else 0
    print(f"PASS: {valid_count} valid fixture(s) accepted, {invalid_count} invalid fixture(s) rejected, {adv_count} adversarial fixture(s) registered.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
