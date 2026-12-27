"""UF-MA-05: Progressive Context Contract & Deterministic Token-Budget Engine.

Unifies task-scoped skill routing (UniSkill) and hybrid memory retrieval (UniMemory)
with cache-stable prefixes, 5-stage progressive loading, explicit token budgets,
retrieval provenance, secret redaction, workspace confinement, and explainable
excluded-context dispositions.

Authority Boundary:
    Context selection informs execution; it NEVER grants governance permission,
    overrides AUTHORIZATION_PENDING, or promotes skills.
"""

from __future__ import annotations

import hashlib
import importlib
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from unimemory.context_contracts import (
    PROGRESSIVE_CONTEXT_VERSION,
    ContextCandidate,
    ContextCategory,
    ContextProvenance,
    EpistemicKind as EpistemicKind,
    LoadingStage,
)
from unigov.turn_ledger import redact_secrets

TOKEN_ESTIMATOR_NAME = "approx_chars_div_4"


class ProgressiveContextError(ValueError):
    """Raised when contract validation, schema version, or security invariants fail."""


class ExclusionReason(str, Enum):
    NOT_RELEVANT = "NOT_RELEVANT"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    DUPLICATE = "DUPLICATE"
    LOW_PRIORITY = "LOW_PRIORITY"
    EXPIRED = "EXPIRED"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    SECURITY_REJECTED = "SECURITY_REJECTED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


def estimate_tokens(text: str) -> int:
    """Deterministic local approximate token estimator (~4 chars/token, zero network deps)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class SelectedContextItem(BaseModel):
    item_id: str
    category: ContextCategory
    stage: LoadingStage
    content: str
    tokens: int
    truncated: bool = False
    provenance: ContextProvenance


class ExcludedContextItem(BaseModel):
    item_id: str
    category: ContextCategory
    reason: ExclusionReason
    detail: str
    estimated_tokens: int


class TokenBudgetConfig(BaseModel):
    total_budget: int = 4096
    reserved_prefix_budget: int = 512
    category_budgets: Dict[ContextCategory, int] = Field(
        default_factory=lambda: {
            ContextCategory.ESSENTIAL_PREFIX: 512,
            ContextCategory.TASK_CONTEXT: 1024,
            ContextCategory.RETRIEVED_EVIDENCE: 1536,
            ContextCategory.LAZY_SCHEMA: 768,
            ContextCategory.OPTIONAL_CONTEXT: 256,
        }
    )
    allow_truncation: bool = False


class ProgressiveContextContract(BaseModel):
    contract_version: str = PROGRESSIVE_CONTEXT_VERSION
    task_id: str
    task_description: str
    project_scope: Optional[str] = None
    stable_prefix: str = ""
    budget: TokenBudgetConfig = Field(default_factory=TokenBudgetConfig)
    authorization_pending_preserved: bool = True


class ProgressiveContextPackage(BaseModel):
    contract_version: str
    task_id: str
    stable_prefix: str
    prefix_digest: str
    prefix_tokens: int
    selected_items: List[SelectedContextItem]
    excluded_items: List[ExcludedContextItem]
    budget_usage: Dict[str, Any]
    diagnostics: Dict[str, Any]
    governance_authority_granted: bool = False
    authorization_pending_preserved: bool = True


def _default_trusted_skill_roots() -> Tuple[Path, ...]:
    home = Path.home()
    return (home / ".agents" / "skills", home / ".gemini" / "skills")


def _validate_workspace_path(
    raw_path: str,
    workspace_root: Optional[Path],
    *,
    is_skill: bool = False,
    trusted_skill_roots: Tuple[Path, ...] = (),
) -> Optional[str]:
    p = Path(raw_path)
    if ".." in p.parts:
        return f"Path traversal rejected: {raw_path}"
    if workspace_root is not None:
        resolved = (workspace_root / p).resolve() if not p.is_absolute() else p.resolve()
        try:
            resolved.relative_to(workspace_root.resolve())
            return None
        except ValueError:
            if is_skill and resolved.suffix.lower() in (".md", ".txt", ".json", ".yaml", ".yml", ".og"):
                for root in trusted_skill_roots:
                    try:
                        resolved.relative_to(root.resolve())
                        return None
                    except ValueError:
                        continue
            return f"Path escapes workspace_root: {raw_path}"
    elif p.is_absolute():
        return f"Absolute path rejected without workspace_root: {raw_path}"
    return None


class ProgressiveContextBuilder:
    """Deterministic, budget-enforcing, provenance-preserving context selector."""

    def __init__(
        self,
        *,
        workspace_root: Optional[Path] = None,
        trusted_skill_roots: Optional[Tuple[Path, ...]] = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve() if workspace_root else None
        self.trusted_skill_roots = (
            trusted_skill_roots if trusted_skill_roots is not None else _default_trusted_skill_roots()
        )

    def build(
        self,
        contract: ProgressiveContextContract,
        candidates: List[ContextCandidate],
        *,
        now: Optional[datetime] = None,
    ) -> ProgressiveContextPackage:
        if contract.contract_version != PROGRESSIVE_CONTEXT_VERSION:
            raise ProgressiveContextError(
                f"Incompatible contract_version '{contract.contract_version}'; expected '{PROGRESSIVE_CONTEXT_VERSION}'."
            )
        if contract.budget.total_budget <= 0 or contract.budget.reserved_prefix_budget < 0:
            raise ProgressiveContextError("Token budgets must be positive.")

        ref_now = now or datetime.now(timezone.utc)
        redacted_prefix = str(redact_secrets(contract.stable_prefix))
        prefix_tokens = estimate_tokens(redacted_prefix)
        if prefix_tokens > contract.budget.reserved_prefix_budget or prefix_tokens > contract.budget.total_budget:
            raise ProgressiveContextError(
                f"Stable prefix ({prefix_tokens} tokens) exceeds reserved_prefix_budget ({contract.budget.reserved_prefix_budget})."
            )

        selected: List[SelectedContextItem] = []
        excluded: List[ExcludedContextItem] = []
        seen_digests: set[str] = set()
        used_total = prefix_tokens
        used_by_cat: Dict[ContextCategory, int] = {c: 0 for c in ContextCategory}

        # Deterministic ordering: stage ASC, priority DESC, relevance DESC, item_id ASC
        ordered = sorted(
            candidates,
            key=lambda c: (int(c.stage), -int(c.priority), -float(c.relevance_score), c.item_id),
        )

        for cand in ordered:
            redacted_content = str(redact_secrets(cand.content))
            tok = estimate_tokens(redacted_content)

            # 1. Provenance check
            prov = cand.provenance
            if (
                not prov.source_type.strip()
                or not prov.source_id.strip()
                or not prov.retrieval_method.strip()
            ):
                excluded.append(
                    ExcludedContextItem(
                        item_id=cand.item_id,
                        category=cand.category,
                        reason=ExclusionReason.SECURITY_REJECTED,
                        detail="Missing mandatory provenance fields.",
                        estimated_tokens=tok,
                    )
                )
                continue

            # 2. Workspace path confinement check (skills allowlisted to trusted read-only skill roots)
            if cand.file_path:
                is_skill_cand = (
                    str(cand.provenance.source_type).lower() == "skill"
                    or str(cand.item_id).startswith("skill:")
                )
                err = _validate_workspace_path(
                    cand.file_path,
                    self.workspace_root,
                    is_skill=is_skill_cand,
                    trusted_skill_roots=self.trusted_skill_roots,
                )
                if err is not None:
                    excluded.append(
                        ExcludedContextItem(
                            item_id=cand.item_id,
                            category=cand.category,
                            reason=ExclusionReason.SECURITY_REJECTED,
                            detail=err,
                            estimated_tokens=tok,
                        )
                    )
                    continue

            # 3. Scope check
            if (
                contract.project_scope
                and cand.project_scope
                and cand.project_scope != contract.project_scope
            ):
                excluded.append(
                    ExcludedContextItem(
                        item_id=cand.item_id,
                        category=cand.category,
                        reason=ExclusionReason.OUT_OF_SCOPE,
                        detail=f"Scope '{cand.project_scope}' != '{contract.project_scope}'.",
                        estimated_tokens=tok,
                    )
                )
                continue

            # 4. Expiry check
            if cand.expires_at:
                exp_dt = datetime.fromisoformat(cand.expires_at)
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                if ref_now >= exp_dt:
                    excluded.append(
                        ExcludedContextItem(
                            item_id=cand.item_id,
                            category=cand.category,
                            reason=ExclusionReason.EXPIRED,
                            detail="Context item expired.",
                            estimated_tokens=tok,
                        )
                    )
                    continue

            # 5. Relevance check
            if cand.relevance_score < cand.min_relevance or cand.relevance_score <= 0.0:
                excluded.append(
                    ExcludedContextItem(
                        item_id=cand.item_id,
                        category=cand.category,
                        reason=ExclusionReason.NOT_RELEVANT,
                        detail=f"Relevance {cand.relevance_score} below threshold.",
                        estimated_tokens=tok,
                    )
                )
                continue

            # 6. Duplicate check
            digest = _sha256_text(redacted_content)
            if digest in seen_digests:
                excluded.append(
                    ExcludedContextItem(
                        item_id=cand.item_id,
                        category=cand.category,
                        reason=ExclusionReason.DUPLICATE,
                        detail="Duplicate content digest.",
                        estimated_tokens=tok,
                    )
                )
                continue

            # 7. Budget checks (total & category)
            cat_limit = contract.budget.category_budgets.get(
                cand.category, contract.budget.total_budget
            )
            rem_total = contract.budget.total_budget - used_total
            rem_cat = cat_limit - used_by_cat[cand.category]
            allowed_tok = min(rem_total, rem_cat)

            if allowed_tok <= 0 or (tok > allowed_tok and not contract.budget.allow_truncation):
                excluded.append(
                    ExcludedContextItem(
                        item_id=cand.item_id,
                        category=cand.category,
                        reason=ExclusionReason.BUDGET_EXCEEDED,
                        detail=f"Needed {tok} tokens; remaining={max(0, allowed_tok)}.",
                        estimated_tokens=tok,
                    )
                )
                continue

            final_content = redacted_content
            truncated = False
            final_tok = tok
            if tok > allowed_tok and contract.budget.allow_truncation:
                max_chars = max(4, allowed_tok * 4 - 3)
                final_content = redacted_content[:max_chars] + "..."
                final_tok = estimate_tokens(final_content)
                truncated = True
                if final_tok > allowed_tok:
                    excluded.append(
                        ExcludedContextItem(
                            item_id=cand.item_id,
                            category=cand.category,
                            reason=ExclusionReason.BUDGET_EXCEEDED,
                            detail="Cannot fit truncated item within remaining budget.",
                            estimated_tokens=tok,
                        )
                    )
                    continue

            seen_digests.add(digest)
            used_total += final_tok
            used_by_cat[cand.category] += final_tok
            prov_copy = prov.model_copy(update={"content_digest": _sha256_text(final_content)})
            selected.append(
                SelectedContextItem(
                    item_id=cand.item_id,
                    category=cand.category,
                    stage=cand.stage,
                    content=final_content,
                    tokens=final_tok,
                    truncated=truncated,
                    provenance=prov_copy,
                )
            )

        return ProgressiveContextPackage(
            contract_version=PROGRESSIVE_CONTEXT_VERSION,
            task_id=contract.task_id,
            stable_prefix=redacted_prefix,
            prefix_digest=_sha256_text(redacted_prefix),
            prefix_tokens=prefix_tokens,
            selected_items=selected,
            excluded_items=excluded,
            budget_usage={
                "estimator": TOKEN_ESTIMATOR_NAME,
                "total_budget": contract.budget.total_budget,
                "used_total": used_total,
                "remaining_total": contract.budget.total_budget - used_total,
                "used_by_category": {k.value: v for k, v in used_by_cat.items()},
            },
            diagnostics={
                "candidates_evaluated": len(candidates),
                "selected_count": len(selected),
                "excluded_count": len(excluded),
                "stages_present": sorted({int(i.stage) for i in selected}),
            },
            governance_authority_granted=False,
            authorization_pending_preserved=contract.authorization_pending_preserved,
        )


def assemble_progressive_context(
    contract: ProgressiveContextContract,
    *,
    skill_db_path: Optional[Path] = None,
    retriever: Any = None,
    og_paths: Optional[List[Path]] = None,
    active_role: Optional[str] = None,
    extra_candidates: Optional[List[ContextCandidate]] = None,
    workspace_root: Optional[Path] = None,
    trusted_skill_roots: Optional[Tuple[Path, ...]] = None,
    top_k_skills: int = 3,
    top_k_memory: int = 5,
    lazy_skills: bool = True,
) -> ProgressiveContextPackage:
    """End-to-end runtime pipeline: Router -> Retriever -> ObjectGraph -> ProgressiveContextBuilder."""
    candidates: List[ContextCandidate] = list(extra_candidates or [])

    if skill_db_path is not None:
        from uniskill.router import build_progressive_skill_candidates

        candidates.extend(
            build_progressive_skill_candidates(
                contract.task_description,
                top_k=top_k_skills,
                db_path=skill_db_path,
                lazy_load=lazy_skills,
            )
        )

    if retriever is not None:
        candidates.extend(
            retriever.recall_progressive_candidates(
                contract.task_description,
                project_scope=contract.project_scope,
                top_k=top_k_memory,
            )
        )

    og_cache_hits = 0
    og_tokens_saved = 0
    og_stale_fallback_count = 0
    og_docs_evaluated = 0

    if og_paths:
        _og_mod = importlib.import_module("unimemory.objectgraph")
        OGParseError = _og_mod.OGParseError
        compute_sha256 = _og_mod.compute_sha256
        parse_og_file = _og_mod.parse_og_file
        from unigov.objectgraph_adapter import ObjectGraphProgressiveRetriever

        og_retriever = ObjectGraphProgressiveRetriever(
            workspace_root=workspace_root,
            trusted_skill_roots=trusted_skill_roots,
        )
        for og_p in og_paths:
            p = Path(og_p)
            stale_fallback_cand: Optional[ContextCandidate] = None
            if p.exists():
                try:
                    og_doc = parse_og_file(p, strict=False, verify_hashes=False)
                    if og_doc.meta.source_path and og_doc.meta.source_sha256:
                        src_md = Path(og_doc.meta.source_path)
                        if not src_md.is_absolute():
                            src_md = (workspace_root / src_md) if workspace_root else (p.parent / src_md)
                        if src_md.exists():
                            current_sha = compute_sha256(src_md.read_text(encoding="utf-8"))
                            if current_sha != og_doc.meta.source_sha256:
                                stale_fallback_cand = ContextCandidate(
                                    item_id=f"md_fallback:{src_md.name}",
                                    category=ContextCategory.RETRIEVED_EVIDENCE,
                                    stage=LoadingStage.STAGE_3_RETRIEVED_EVIDENCE,
                                    content=src_md.read_text(encoding="utf-8"),
                                    priority=60,
                                    relevance_score=0.75,
                                    file_path=str(src_md),
                                    project_scope=contract.project_scope,
                                    provenance=ContextProvenance(
                                        source_type="markdown",
                                        source_id=src_md.stem,
                                        source_ref=str(src_md),
                                        retrieval_method="markdown_stale_og_fallback",
                                        selection_reason="Derived .og source_sha256 stale; fell back to canonical .md",
                                        epistemic_kind=EpistemicKind.OBSERVATION,
                                    ),
                                )
                except OGParseError:
                    pass

            if stale_fallback_cand is not None:
                og_stale_fallback_count += 1
                candidates.append(stale_fallback_cand)
            else:
                og_res = og_retriever.load_and_select(
                    contract,
                    og_path=p,
                    active_role=active_role,
                    verify_hashes=True,
                )
                og_docs_evaluated += 1
                telem = og_res.package.diagnostics.get("objectgraph_telemetry", {})
                if telem.get("cache_hit"):
                    og_cache_hits += 1
                og_tokens_saved += int(telem.get("tokens_saved", 0))
                candidates.extend(og_res.candidates)

    builder = ProgressiveContextBuilder(
        workspace_root=workspace_root,
        trusted_skill_roots=trusted_skill_roots,
    )
    pkg = builder.build(contract, candidates)
    return pkg.model_copy(
        update={
            "diagnostics": {
                **pkg.diagnostics,
                "objectgraph_telemetry": {
                    "cache_hit": og_cache_hits > 0,
                    "cache_hits": og_cache_hits,
                    "og_docs_evaluated": og_docs_evaluated,
                    "tokens_saved": og_tokens_saved,
                    "stale_fallback_count": og_stale_fallback_count,
                },
            }
        }
    )
