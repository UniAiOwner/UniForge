"""Canonical progressive-context contracts owned by UniMemory.

Zero cross-package imports so `unigov` and `uniskill` can share context schemas
without introducing dependency cycles or a shared-kernel god-module.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum, IntEnum
from typing import Optional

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


__all__ = [
    "PROGRESSIVE_CONTEXT_VERSION",
    "ContextCategory",
    "LoadingStage",
    "EpistemicKind",
    "ContextProvenance",
    "ContextCandidate",
]
