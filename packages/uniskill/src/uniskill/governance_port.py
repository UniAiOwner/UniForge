"""Dependency-inversion port for UniGov decision verification inside UniSkill.

`uniskill` must never import `unigov` (because `unigov` depends on `uniskill`).
Callers inject a `GovernanceVerifier` implementation explicitly.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Protocol, runtime_checkable


@runtime_checkable
class GovernanceVerifier(Protocol):
    """Protocol implemented by `unigov.governance_approvals.verify_governance_decision_in_db`."""

    def __call__(
        self,
        state_db_path: Path,
        *,
        decision_id: str,
        operation_id: str,
        expected_scope: dict[str, Any],
        require_human_approval: bool = True,
        **kwargs: Any,
    ) -> tuple[bool, str, dict[str, Any]]: ...


def find_local_gov_dir(project_root: Path = Path(".")) -> Path:
    """Pure filesystem lookup for `.unigov` / `.antigravity` without importing `unigov`."""
    abs_root = Path(project_root).resolve()
    curr = abs_root
    while curr != curr.parent:
        if curr != Path.home():
            unigov_dir = curr / ".unigov"
            ag_dir = curr / ".antigravity"
            if (unigov_dir / "state.db").exists():
                return unigov_dir
            if (ag_dir / "state.db").exists():
                return ag_dir
        curr = curr.parent
    local_ag = abs_root / ".antigravity"
    if local_ag.exists():
        return local_ag
    return abs_root / ".unigov"


def verify_governance_decision(
    state_db_path: Path,
    decision_id: str,
    *,
    verifier: Optional[GovernanceVerifier] = None,
    **kwargs: Any,
) -> tuple[bool, str, dict[str, Any]]:
    """Fail-closed governance decision verification via explicitly injected verifier."""
    if verifier is None:
        return (
            False,
            "GOVERNANCE_VERIFIER_NOT_WIRED: Pass an explicit GovernanceVerifier implementation.",
            {"decision_id": decision_id},
        )
    return verifier(state_db_path, decision_id=decision_id, **kwargs)


__all__ = ["GovernanceVerifier", "find_local_gov_dir", "verify_governance_decision"]
