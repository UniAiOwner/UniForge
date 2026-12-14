"""Shared Layer-0 contracts for UniForge monorepo packages.

Zero cross-package imports: sits at the bottom of the dependency DAG so
`unimemory`, `uniexec`, `univerify`, `uniwatch`, `uniskill`, and `unigov`
can share schemas and dependency-inversion hooks without circular imports.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum, IntEnum
from pathlib import Path
from typing import Any, Callable, Optional

from pydantic import BaseModel, Field

PROGRESSIVE_CONTEXT_VERSION = "1.0"


class ContextCategory(str, Enum):
    ESSENTIAL_PREFIX = "ESSENTIAL_PREFIX"
    TASK_CONTEXT = "TASK_CONTEXT"
    RETRIEVED_EVIDENCE = "RETRIEVED_EVIDENCE"
    LAZY_SCHEMA = "LAZY_SCHEMA"
    OPTIONAL_CONTEXT = "OPTIONAL_CONTEXT"


class LoadingStage(IntEnum):
    STAGE_1_ESSENTIAL_PREFIX = 1
    STAGE_2_TASK_CONTEXT = 2
    STAGE_3_RETRIEVED_EVIDENCE = 3
    STAGE_4_LAZY_SCHEMA = 4
    STAGE_5_OPTIONAL_CONTEXT = 5


class EpistemicKind(str, Enum):
    FACT = "FACT"
    OBSERVATION = "OBSERVATION"
    CONFIRMED_DECISION = "CONFIRMED_DECISION"
    HYPOTHESIS = "HYPOTHESIS"
    AGENT_PROPOSAL = "AGENT_PROPOSAL"
    UNVERIFIED_CONTENT = "UNVERIFIED_CONTENT"


class ContextProvenance(BaseModel):
    source_type: str
    source_id: str
    source_ref: str
    retrieval_method: str
    retrieved_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    selection_reason: str
    epistemic_kind: EpistemicKind = EpistemicKind.OBSERVATION
    content_digest: str = ""
    contract_version: str = PROGRESSIVE_CONTEXT_VERSION


class ContextCandidate(BaseModel):
    item_id: str
    category: ContextCategory
    stage: LoadingStage
    content: str
    provenance: ContextProvenance
    priority: int = 50
    relevance_score: float = 1.0
    min_relevance: float = 0.0
    expires_at: Optional[str] = None
    file_path: Optional[str] = None
    project_scope: Optional[str] = None
    lazy_loader_ref: Optional[str] = None


_GOV_DIR_HOOK: Callable[[Path, Path], None] | None = None
_GOV_VERIFIER: Callable[..., tuple[bool, str, dict[str, Any]]] | None = None


def register_gov_dir_hook(hook: Callable[[Path, Path], None] | None) -> None:
    """Register optional project auto-registration callback for `resolve_gov_dir`."""
    global _GOV_DIR_HOOK
    _GOV_DIR_HOOK = hook


def resolve_gov_dir(project_root: Path = Path(".")) -> Path:
    """Resolve sovereign governance directory, checking `.unigov` then legacy `.antigravity`."""
    abs_root = project_root.resolve()
    curr = abs_root
    while curr != curr.parent:
        if curr != Path.home():
            unigov_dir = curr / ".unigov"
            ag_dir = curr / ".antigravity"
            if (unigov_dir / "state.db").exists():
                if _GOV_DIR_HOOK is not None:
                    _GOV_DIR_HOOK(curr, unigov_dir)
                return unigov_dir
            if (ag_dir / "state.db").exists():
                if _GOV_DIR_HOOK is not None:
                    _GOV_DIR_HOOK(curr, ag_dir)
                return ag_dir
        curr = curr.parent

    local_unigov = abs_root / ".unigov"
    if local_unigov.exists() and (local_unigov / "docs").exists():
        return local_unigov

    local_ag = abs_root / ".antigravity"
    if local_ag.exists():
        return local_ag

    return local_unigov


def register_governance_verifier(
    verifier: Callable[..., tuple[bool, str, dict[str, Any]]] | None,
) -> None:
    """Bind UniGov's `verify_governance_decision_in_db` without `uniskill -> unigov` imports."""
    global _GOV_VERIFIER
    _GOV_VERIFIER = verifier


def verify_governance_decision(
    state_db_path: Path,
    decision_id: str,
    **kwargs: Any,
) -> tuple[bool, str, dict[str, Any]]:
    """Fail-closed governance decision verifier delegated to registered UniGov authority."""
    if _GOV_VERIFIER is None:
        return (
            False,
            "GOVERNANCE_VERIFIER_NOT_WIRED: UniGov governance_approvals verifier is not registered.",
            {"decision_id": decision_id},
        )
    return _GOV_VERIFIER(state_db_path, decision_id=decision_id, **kwargs)
