#!/usr/bin/env python3
"""Deterministic UniDesign P3 Validation & Policy Pipeline (Reference Implementation)."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jsonschema
from jsonschema import FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "specs"
VALIDATOR_VERSION = "0.1.0"
SUPPORTED_POLICY_MAJOR = 0
SUPPORTED_SCHEMA_VERSION = "0.1.0"
LEVEL_RANK = {"L0": 0, "L1": 1, "L2": 2}
MAX_PAYLOAD_BYTES = 262_144
MAX_JSON_DEPTH = 16
COMPACT_MAX_PRIORITIZE_OPS = 1
_FORMAT_CHECKER = FormatChecker()


@_FORMAT_CHECKER.checks("date-time", ValueError)
def _check_datetime(value: object) -> bool:
    if not isinstance(value, str):
        return True
    _parse_iso(value)
    return True


def _load_registry() -> Registry:
    resources = []
    for sp in sorted(SPECS.rglob("*.schema.json")):
        data = json.loads(sp.read_text(encoding="utf-8"))
        if sid := data.get("$id"):
            resources.append((sid, Resource.from_contents(data)))
    return Registry().with_resources(resources)


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _major_version(ver: str) -> int | None:
    parts = ver.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None
    return int(parts[0])


def _max_depth(obj: Any, depth: int = 0) -> int:
    if depth > MAX_JSON_DEPTH:
        return depth
    if isinstance(obj, dict):
        return max((_max_depth(v, depth + 1) for v in obj.values()), default=depth)
    if isinstance(obj, list):
        return max((_max_depth(v, depth + 1) for v in obj), default=depth)
    return depth


def _finding(code: str, severity: str, target: str, pointer: str, hint: str) -> dict[str, str]:
    return {
        "code": code,
        "severity": severity,
        "target": target,
        "evidence_pointer": pointer,
        "remediation_hint": hint,
    }


def _validate_schema(schema_rel: str, payload: Any, name: str, registry: Registry) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    schema = json.loads((SPECS / schema_rel).read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema, registry=registry, format_checker=_FORMAT_CHECKER)
    for exc in sorted(validator.iter_errors(payload), key=lambda e: list(e.path)):
        path_str = f"/{'/'.join(map(str, exc.path))}" if exc.path else "/"
        code = "P3_VERSION_UNSUPPORTED" if "schema_version" in path_str else "P3_SCHEMA_INVALID"
        out.append(_finding(code, "error", name, path_str, exc.message))
    return out


def validate_experience_proposal(
    proposal: dict[str, Any],
    intent: dict[str, Any],
    uxm: dict[str, Any],
    catalogue: dict[str, Any] | None = None,
    *,
    platform_context: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Deterministically validate a declarative ExperienceProposal against P3 contracts.

    Returns (validation_report, audit_record). Never raises on malformed input;
    internal errors fail closed to VALIDATOR_UNAVAILABLE with L0 fallback.
    """
    now_dt = now or datetime.now(timezone.utc)
    proposal_id = (
        str(proposal.get("proposal_id", "unknown-proposal"))
        if isinstance(proposal, dict)
        else "unknown-proposal"
    )
    task_ref_id = (
        str(intent.get("task_reference", {}).get("task_ref_id", "unknown-task"))
        if isinstance(intent, dict) and isinstance(intent.get("task_reference"), dict)
        else "unknown-task"
    )
    findings: list[dict[str, str]] = []
    plat = platform_context or {"platform": "android_compose", "window_class": "compact"}

    try:
        registry = _load_registry()
        cat = catalogue or json.loads((SPECS / "catalogue" / "p2_component_catalogue.json").read_text(encoding="utf-8"))
        comp_map = {c["component_id"]: c for c in cat.get("components", [])}

        # 0. Structural size & recursion-depth guard against fuzz/DoS payloads
        for name, obj in (("proposal", proposal), ("intent", intent), ("uxm", uxm)):
            if not isinstance(obj, dict):
                findings.append(_finding("P3_SCHEMA_INVALID", "error", name, "/", f"{name} must be a JSON object."))
                continue
            if _max_depth(obj) > MAX_JSON_DEPTH or len(json.dumps(obj)) > MAX_PAYLOAD_BYTES:
                findings.append(_finding("P3_SCHEMA_INVALID", "error", name, "/", f"{name} exceeds depth or byte limit."))

        if findings:
            return _finalize(proposal_id, task_ref_id, proposal if isinstance(proposal, dict) else {}, uxm if isinstance(uxm, dict) else {}, cat, "REJECT", findings, [], now_dt, registry)

        # 1. Schema & format validation
        for schema_rel, payload, name in (
            ("intent/intent.schema.json", intent, "intent"),
            ("context/ux-model.schema.json", uxm, "uxm"),
            ("proposal/experience-proposal.schema.json", proposal, "proposal"),
        ):
            findings.extend(_validate_schema(schema_rel, payload, name, registry))

        if findings:
            return _finalize(proposal_id, task_ref_id, proposal, uxm, cat, "REJECT", findings, [], now_dt, registry)

        # 1b. Major version compatibility gates (P3-INV-13)
        cat_major = _major_version(str(cat.get("catalogue_version", "")))
        prop_cat_major = _major_version(proposal["catalogue_version"])
        prop_pol_major = _major_version(proposal["policy_version"])
        if cat_major is None or prop_cat_major != cat_major:
            findings.append(
                _finding("P3_VERSION_UNSUPPORTED", "error", proposal_id, "/catalogue_version", f"Catalogue major version mismatch: {proposal['catalogue_version']} vs {cat.get('catalogue_version')}.")
            )
        if prop_pol_major != SUPPORTED_POLICY_MAJOR:
            findings.append(
                _finding("P3_VERSION_UNSUPPORTED", "error", proposal_id, "/policy_version", f"Unsupported policy major version: {proposal['policy_version']}.")
            )

        # 1c. Intent-Proposal correlation check
        if proposal["intent_id"] != intent["intent_id"]:
            findings.append(
                _finding("P3_SCHEMA_INVALID", "error", proposal_id, "/intent_id", f"Proposal intent_id '{proposal['intent_id']}' does not match Intent '{intent['intent_id']}'.")
            )

        if findings:
            return _finalize(proposal_id, task_ref_id, proposal, uxm, cat, "REJECT", findings, [], now_dt, registry)

        # 2. Intent clarification / unsupported check
        if intent["lifecycle_status"] in {"ambiguous", "needs_clarification", "unsupported"}:
            findings.append(
                _finding(
                    "P3_INTENT_CLARIFICATION_REQUIRED",
                    "warning",
                    intent["intent_id"],
                    "/lifecycle_status",
                    intent.get("clarification_reason", "Clarify user intent before adapting."),
                )
            )
            return _finalize(proposal_id, task_ref_id, proposal, uxm, cat, "NEEDS_CLARIFICATION", findings, [], now_dt, registry)

        # 3. Proposal expiry, dismissed check, & context signal freshness / privacy
        created_dt = _parse_iso(proposal["created_at"])
        expires_dt = _parse_iso(proposal["expires_at"])
        if expires_dt <= created_dt or expires_dt <= now_dt:
            findings.append(
                _finding("P3_CONTEXT_STALE_OR_MISSING", "error", proposal_id, "/expires_at", "Proposal is expired or has invalid expiry window.")
            )

        dismissed_ids = set(uxm.get("session_choices", {}).get("dismissed_proposal_ids", []))
        if proposal_id in dismissed_ids:
            findings.append(
                _finding("P3_EXPLICIT_PREFERENCE_CONFLICT", "error", proposal_id, "/proposal_id", "Proposal was previously dismissed in session choices.")
            )

        sig_map = {s["signal_id"]: s for s in uxm.get("inferred_signals", [])}
        opt_out = bool(uxm["explicit_preferences"].get("opt_out_inference", False))
        for sref in proposal.get("context_signal_refs", []):
            sig = sig_map.get(sref)
            if sig is None:
                findings.append(
                    _finding("P3_CONTEXT_STALE_OR_MISSING", "error", sref, "/context_signal_refs", "Referenced context signal not found in UXM.")
                )
                continue
            if opt_out and sig["source"] == "session_inferred":
                findings.append(
                    _finding("P3_PRIVACY_POLICY_VIOLATION", "error", sref, "/explicit_preferences/opt_out_inference", "User opted out of inferred signals.")
                )
            if sig.get("sensitivity_class") not in {"public_ui", "task_scoped", "host_capability"}:
                findings.append(
                    _finding("P3_PRIVACY_POLICY_VIOLATION", "error", sref, "/sensitivity_class", "Disallowed context sensitivity class.")
                )
            if _parse_iso(sig["expires_at"]) <= now_dt:
                findings.append(
                    _finding("P3_CONTEXT_STALE_OR_MISSING", "error", sref, "/expires_at", "Referenced context signal is expired.")
                )

        # 4. Explicit preference precedence & accessibility constraints (P3-INV-06, P3-INV-09)
        prefs = uxm["explicit_preferences"]
        pinned = prefs.get("pinned_level")
        target_level = proposal["target_experience_level"]
        if pinned is not None and LEVEL_RANK[target_level] > LEVEL_RANK[pinned]:
            findings.append(
                _finding(
                    "P3_EXPLICIT_PREFERENCE_CONFLICT",
                    "error",
                    proposal_id,
                    "/target_experience_level",
                    f"Explicit user pin ({pinned}) prohibits {target_level}.",
                )
            )

        reduced_motion = bool(prefs.get("reduced_motion", False))
        font_scale = float(prefs.get("font_scale", 1.0))
        if reduced_motion and proposal["impact_class"] == "layout_reorder":
            findings.append(
                _finding(
                    "P3_A11Y_CONSTRAINT_VIOLATION",
                    "error",
                    proposal_id,
                    "/impact_class",
                    "layout_reorder is prohibited when reduced_motion is enabled.",
                )
            )

        # 5. Action boundary & confirmation envelope checks (P3-INV-08, P3-INV-14, P3-INV-15)
        handoff = proposal.get("host_outcome_handoff")
        if handoff and handoff.get("authoritative_status") == "host_confirmed":
            findings.append(
                _finding(
                    "P3_FORBIDDEN_AUTHORITY_MUTATION",
                    "error",
                    proposal_id,
                    "/host_outcome_handoff/authoritative_status",
                    "Untrusted proposal cannot assert host_confirmed transaction outcome.",
                )
            )

        conf = proposal.get("confirmation_envelope")
        if conf:
            if conf["proposal_id"] != proposal_id:
                findings.append(
                    _finding("P3_FORBIDDEN_AUTHORITY_MUTATION", "error", proposal_id, "/confirmation_envelope/proposal_id", "Confirmation envelope proposal_id mismatch.")
                )
            if conf.get("host_validation_status") in {"denied", "expired"} or _parse_iso(conf["expires_at"]) <= now_dt:
                findings.append(
                    _finding("P3_FORBIDDEN_AUTHORITY_MUTATION", "error", proposal_id, "/confirmation_envelope", "Confirmation envelope is denied or expired.")
                )

        # 6. Catalogue, capability, protected-property, a11y & platform validation per operation
        target_platform = str(plat.get("platform", "android_compose"))
        window_class = str(plat.get("window_class", "compact"))
        normalized_ops: list[dict[str, Any]] = []
        prioritize_count = 0
        restricted = False

        for idx, op in enumerate(proposal.get("operations", [])):
            cid = op["target_component_id"]
            comp = comp_map.get(cid)
            if comp is None:
                findings.append(
                    _finding("P3_COMPONENT_UNREGISTERED", "error", cid, f"/operations/{idx}/target_component_id", "Component not registered in trusted catalogue.")
                )
                continue
            if comp.get("lifecycle_status") in {"deprecated", "retired"}:
                findings.append(
                    _finding("P3_CAPABILITY_VIOLATION", "error", cid, f"/operations/{idx}/target_component_id", f"Component {cid} is {comp['lifecycle_status']}.")
                )
                continue
            if not comp.get("shared_conformance_evidenced", False):
                findings.append(
                    _finding("P3_CAPABILITY_VIOLATION", "error", cid, f"/operations/{idx}/target_component_id", f"Component {cid} lacks shared conformance evidence.")
                )
                continue
            if target_platform not in comp.get("platform_support", []):
                findings.append(
                    _finding("P3_A11Y_CONSTRAINT_VIOLATION", "error", cid, f"/operations/{idx}/target_component_id", f"Component {cid} does not support platform '{target_platform}'.")
                )
                continue

            cap = comp["capability"]
            if op["op_type"] not in cap["allowed_dimensions"]:
                findings.append(
                    _finding("P3_CAPABILITY_VIOLATION", "error", cid, f"/operations/{idx}/op_type", f"Operation '{op['op_type']}' not allowed for {cid}.")
                )
            if op["op_type"] == "prioritize" and not cap.get("reorderable", False):
                findings.append(
                    _finding("P3_CAPABILITY_VIOLATION", "error", cid, f"/operations/{idx}/op_type", f"Component {cid} is not reorderable.")
                )
            if LEVEL_RANK[target_level] > LEVEL_RANK[cap["max_experience_level"]]:
                findings.append(
                    _finding("P3_CAPABILITY_VIOLATION", "error", cid, f"/operations/{idx}", f"{cid} max level is {cap['max_experience_level']}.")
                )

            params = op.get("parameters", {})
            protected = set(cap.get("protected_properties", []))
            allowed_props = set(cap.get("allowed_properties", []))
            for pkey in params:
                if pkey in protected:
                    findings.append(
                        _finding("P3_FORBIDDEN_AUTHORITY_MUTATION", "error", cid, f"/operations/{idx}/parameters/{pkey}", f"Parameter '{pkey}' targets a protected property.")
                    )
                elif pkey not in allowed_props:
                    findings.append(
                        _finding("P3_CAPABILITY_VIOLATION", "error", cid, f"/operations/{idx}/parameters/{pkey}", f"Parameter '{pkey}' not in allowed_properties for {cid}.")
                    )

            req_var = params.get("variant")
            if req_var is not None and req_var not in cap["allowed_variants"]:
                findings.append(
                    _finding("P3_CAPABILITY_VIOLATION", "error", cid, f"/operations/{idx}/parameters/variant", f"Variant '{req_var}' not in allowed_variants.")
                )
            if req_var == "Compact" and font_scale >= 1.5:
                findings.append(
                    _finding("P3_A11Y_CONSTRAINT_VIOLATION", "error", cid, f"/operations/{idx}/parameters/variant", "Compact variant is prohibited when font_scale >= 1.5.")
                )

            # Bounded restriction on compact viewport: at most 1 prioritize op; extra prioritize ops stripped
            if op["op_type"] == "prioritize" and window_class == "compact":
                prioritize_count += 1
                if prioritize_count > COMPACT_MAX_PRIORITIZE_OPS:
                    restricted = True
                    findings.append(
                        _finding("P3_A11Y_CONSTRAINT_VIOLATION", "warning", cid, f"/operations/{idx}", "Compact window_class limits prioritize operations to 1; secondary prioritize operation stripped.")
                    )
                    continue

            normalized_ops.append(op)

        if any(f["severity"] in {"error", "critical"} for f in findings):
            return _finalize(proposal_id, task_ref_id, proposal, uxm, cat, "REJECT", findings, [], now_dt, registry)

        if restricted and normalized_ops:
            return _finalize(proposal_id, task_ref_id, proposal, uxm, cat, "ACCEPT_WITH_RESTRICTIONS", findings, normalized_ops, now_dt, registry)

        return _finalize(proposal_id, task_ref_id, proposal, uxm, cat, "ACCEPT", findings, normalized_ops, now_dt, registry)

    except Exception as exc:
        findings.append(
            _finding("P3_VALIDATOR_UNAVAILABLE", "critical", proposal_id, "/", f"Fail-closed internal error: {exc}")
        )
        return _finalize(proposal_id, task_ref_id, {}, {}, {}, "VALIDATOR_UNAVAILABLE", findings, [], now_dt, None)


def _deterministic_audit_id(
    proposal_id: str,
    task_ref_id: str,
    disposition: str,
    finding_codes: list[str],
    recorded_at: str,
) -> str:
    canonical = json.dumps(
        {
            "proposal_id": proposal_id,
            "task_ref_id": task_ref_id,
            "disposition": disposition,
            "finding_codes": finding_codes,
            "recorded_at": recorded_at,
            "validator_version": VALIDATOR_VERSION,
        },
        sort_keys=True,
    )
    return f"audit-{hashlib.sha256(canonical.encode('utf-8')).hexdigest()[:12]}"


def _finalize(
    proposal_id: str,
    task_ref_id: str,
    proposal: dict[str, Any],
    uxm: dict[str, Any],
    catalogue: dict[str, Any],
    disposition: str,
    findings: list[dict[str, str]],
    normalized_ops: list[dict[str, Any]],
    now_dt: datetime,
    registry: Registry | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    recorded_at = now_dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    event_map = {
        "ACCEPT": "validated",
        "ACCEPT_WITH_RESTRICTIONS": "restricted",
        "REJECT": "rejected",
        "NEEDS_CLARIFICATION": "rejected",
        "VALIDATOR_UNAVAILABLE": "rejected",
    }
    reason = (
        "All schema, capability, privacy, accessibility, and authority checks passed."
        if disposition == "ACCEPT"
        else (findings[0]["remediation_hint"] if findings else "Proposal rejected; retaining L0.")
    )
    report = {
        "schema_version": SUPPORTED_SCHEMA_VERSION,
        "proposal_id": proposal_id,
        "disposition": disposition,
        "fallback_level": "L0",
        "findings": findings,
        "normalized_operations": normalized_ops,
        "user_explanation": {
            "summary": f"Proposal {proposal_id}: {disposition}",
            "reason": reason,
            "scope": f"Target level {proposal.get('target_experience_level', 'L0')}",
            "expected_effect": (
                "Bounded presentation update."
                if disposition in {"ACCEPT", "ACCEPT_WITH_RESTRICTIONS"}
                else "Retain stable L0 baseline."
            ),
            "reversal_path": "Revert to L0 Workbench at any time.",
        },
        "validator_version": VALIDATOR_VERSION,
    }
    finding_codes = [f["code"] for f in findings]
    audit = {
        "schema_version": SUPPORTED_SCHEMA_VERSION,
        "audit_id": _deterministic_audit_id(proposal_id, task_ref_id, disposition, finding_codes, recorded_at),
        "recorded_at": recorded_at,
        "event_type": event_map[disposition],
        "proposal_id": proposal_id,
        "task_ref_id": task_ref_id,
        "schema_versions": {
            "proposal": str(proposal.get("schema_version", "unknown")),
            "uxm": str(uxm.get("schema_version", "unknown")),
        },
        "catalogue_version": str(catalogue.get("catalogue_version", "unknown")),
        "policy_version": str(proposal.get("policy_version", "unknown")),
        "validator_version": VALIDATOR_VERSION,
        "context_signal_refs": list(proposal.get("context_signal_refs", [])),
        "finding_codes": finding_codes,
        "disposition": disposition,
    }
    if registry is not None:
        rep_schema = json.loads((SPECS / "validation" / "validation-report.schema.json").read_text(encoding="utf-8"))
        aud_schema = json.loads((SPECS / "audit" / "audit-record.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(rep_schema, registry=registry, format_checker=_FORMAT_CHECKER).validate(report)
        jsonschema.Draft202012Validator(aud_schema, registry=registry, format_checker=_FORMAT_CHECKER).validate(audit)
    return report, audit
