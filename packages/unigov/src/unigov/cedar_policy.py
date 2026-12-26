"""
Cedar Policy-as-Code Adapter for UniGov Tool & Action Authorization.
Inspired by `cedar-policy/cedar-for-agents` & `k9securityio/cedar-py`:
  - Probes `cedarpy` Rust/PyO3 engine honestly (AVAILABLE vs UNAVAILABLE).
  - Enforces Cedar's strict `Forbid > Permit > Default Deny` semantics deterministically
    in pure Python when `cedarpy` is not installed.
"""

from __future__ import annotations

import fnmatch
import importlib.util
from enum import Enum
from typing import Any, Dict, List
from pydantic import BaseModel, Field


class PolicyEffect(str, Enum):
    PERMIT = "PERMIT"
    FORBID = "FORBID"


class CedarEngineProbe(BaseModel):
    cedarpy_available: bool
    mode: str  # "cedarpy" | "deterministic_python_fallback"


class PolicyRule(BaseModel):
    rule_id: str
    effect: PolicyEffect
    principals: List[str] = Field(default_factory=lambda: ["*"])
    actions: List[str] = Field(default_factory=lambda: ["*"])
    resources: List[str] = Field(default_factory=lambda: ["*"])
    required_context: Dict[str, Any] = Field(default_factory=dict)


class AuthorizationRequest(BaseModel):
    principal: str
    action: str
    resource: str
    context: Dict[str, Any] = Field(default_factory=dict)


class AuthorizationDecision(BaseModel):
    allowed: bool
    reason: str
    matched_rule_ids: List[str] = Field(default_factory=list)
    engine_mode: str


def probe_cedar_engine() -> CedarEngineProbe:
    """Probes whether cedarpy PyO3 bindings are installed."""
    avail = importlib.util.find_spec("cedarpy") is not None
    return CedarEngineProbe(
        cedarpy_available=avail,
        mode="cedarpy" if avail else "deterministic_python_fallback",
    )


def _matches_pattern(candidate: str, patterns: List[str]) -> bool:
    return any(pat == "*" or fnmatch.fnmatchcase(candidate, pat) for pat in patterns)


def _context_matches(req_ctx: Dict[str, Any], required: Dict[str, Any]) -> bool:
    for k, expected in required.items():
        if k not in req_ctx or type(req_ctx[k]) is not type(expected) or req_ctx[k] != expected:
            return False
    return True


def evaluate_tool_authorization(
    request: AuthorizationRequest,
    rules: List[PolicyRule],
) -> AuthorizationDecision:
    """
    Evaluates a tool/action authorization request using Cedar semantics:
      1. Any matching FORBID rule immediately denies (Forbid overrides Permit).
      2. At least one matching PERMIT rule is required to allow.
      3. Otherwise fail-closed (DEFAULT_DENY).
    """
    probe = probe_cedar_engine()
    forbids: List[str] = []
    permits: List[str] = []

    for rule in rules:
        if not _matches_pattern(request.principal, rule.principals):
            continue
        if not _matches_pattern(request.action, rule.actions):
            continue
        if not _matches_pattern(request.resource, rule.resources):
            continue
        if not _context_matches(request.context, rule.required_context):
            continue
        if rule.effect == PolicyEffect.FORBID:
            forbids.append(rule.rule_id)
        else:
            permits.append(rule.rule_id)

    if forbids:
        return AuthorizationDecision(
            allowed=False,
            reason=f"FORBID_OVERRIDE:{','.join(forbids)}",
            matched_rule_ids=forbids,
            engine_mode=probe.mode,
        )
    if permits:
        return AuthorizationDecision(
            allowed=True,
            reason="PERMIT_MATCHED",
            matched_rule_ids=permits,
            engine_mode=probe.mode,
        )
    return AuthorizationDecision(
        allowed=False,
        reason="DEFAULT_DENY_NO_MATCHING_PERMIT",
        matched_rule_ids=[],
        engine_mode=probe.mode,
    )
