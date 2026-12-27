"""UF-OG-ADAPT-01: UniGov 3-Pass Progressive Context Adapter for ObjectGraph (.og).

Implements deterministic 3-pass progressive retrieval over `.og` documents:
    Pass 1 (::index) -> Pass 2 (::dense) -> Pass 3 (::full + bounded dependency closure)

Converts `.og` nodes into `unibus.contracts.ContextCandidate` items and enforces
`TokenBudgetConfig`, `redact_secrets`, workspace confinement, and explicit
`ExclusionReason` via `unigov.progressive_context.ProgressiveContextBuilder`.

Security Invariant:
    `.og` role scopes, `::traverse` hints, `::warning`, and `::assertion` blocks
    are advisory metadata ONLY. They NEVER grant UniGov governance authority or
    bypass `AUTHORIZATION_PENDING`.
"""

from __future__ import annotations

import hashlib
import importlib
import re
import threading
from collections import OrderedDict, deque
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from pydantic import BaseModel, Field

from unimemory.context_contracts import (
    ContextCandidate,
    ContextCategory,
    ContextProvenance,
    EpistemicKind,
    LoadingStage,
)
from univerify.redaction import redact_secrets
from unigov.progressive_context import (
    ExcludedContextItem,
    ExclusionReason,
    ProgressiveContextBuilder,
    ProgressiveContextContract,
    ProgressiveContextError,
    ProgressiveContextPackage,
    _default_trusted_skill_roots,
    _validate_workspace_path,
    estimate_tokens,
)
_og_mod = importlib.import_module("unimemory.objectgraph")
OGDocument = _og_mod.OGDocument
OGIndexEntry = _og_mod.OGIndexEntry
OGNode = _og_mod.OGNode
OGParseError = _og_mod.OGParseError
ValidationResult = _og_mod.ValidationResult
parse_og = _og_mod.parse_og
validate_og = _og_mod.validate_og

_STOP_WORDS = frozenset(
    {
        "a", "an", "the", "and", "or", "in", "on", "at", "to", "for", "with",
        "by", "is", "are", "was", "were", "be", "been", "have", "has", "had",
        "do", "does", "did", "can", "could", "should", "would", "will", "of",
        "from", "this", "that", "these", "those", "it", "as",
    }
)


def _tokenize(text: str) -> Set[str]:
    """Extract lowercase alphanumeric/hyphenated tokens excluding stop words."""
    tokens: Set[str] = set()
    for word in re.findall(r"[a-z0-9_\-]+", text.lower()):
        if len(word) > 1 and word not in _STOP_WORDS:
            tokens.add(word)
        if "-" in word:
            for sub in word.split("-"):
                if len(sub) > 1 and sub not in _STOP_WORDS:
                    tokens.add(sub)
    return tokens


def _score_relevance(query_tokens: Set[str], candidate_text: str, *, title: str = "") -> float:
    """Compute deterministic normalized relevance score in (0.0, 1.0]."""
    if not query_tokens:
        return 0.5
    text_tokens = _tokenize(candidate_text)
    title_tokens = _tokenize(title)
    overlap = query_tokens.intersection(text_tokens)
    title_overlap = query_tokens.intersection(title_tokens)
    if not overlap and not title_overlap:
        return 0.05
    base = len(overlap) / max(1, len(query_tokens))
    title_bonus = 0.25 * (len(title_overlap) / max(1, len(query_tokens)))
    return round(min(1.0, max(0.05, base + title_bonus)), 4)


def _format_node_full(node: OGNode) -> str:
    """Render an OGNode's full content, steps, code blocks, warnings, and assertions."""
    parts: List[str] = []
    header = f"[{node.node_id}] {node.title}".strip()
    parts.append(header)
    if node.full.strip():
        parts.append(node.full.strip())
    elif node.dense.strip():
        parts.append(node.dense.strip())
    if node.steps:
        parts.append("Steps:\n" + "\n".join(f"- {s}" for s in node.steps))
    for cb in node.code_blocks:
        lang = cb.language.strip()
        parts.append(f"```{lang}\n{cb.content}\n```")
    if node.warnings:
        parts.append("Warnings (advisory):\n" + "\n".join(f"- {w}" for w in node.warnings))
    if node.assertions:
        parts.append("Assertions (declarative):\n" + "\n".join(f"- {a}" for a in node.assertions))
    return "\n\n".join(parts)


def _format_node_passthrough(node: OGNode) -> str:
    """Render a small-doc node without Pass-1/2 header framing so tokens <= full MD."""
    parts: List[str] = []
    full_body = node.full.strip()
    dense_body = node.dense.strip()
    if full_body:
        parts.append(full_body)
    elif dense_body:
        parts.append(dense_body)
    if node.steps:
        parts.append("\n".join(f"- {s}" for s in node.steps))
    for cb in node.code_blocks:
        lang = cb.language.strip()
        parts.append(f"```{lang}\n{cb.content}\n```")
    return "\n\n".join(parts).strip()


def _should_bypass_og(node_count: int, total_tokens: int) -> bool:
    """Small-doc passthrough threshold: <= 3 nodes (or 0/1 node) skips Pass-1/2 overhead."""
    return node_count <= 3


def _make_out_of_scope_exclusion(
    doc_id: str,
    node_id: str,
    roles: Sequence[str],
    active_role: str,
    estimated_tokens: int,
    *,
    suffix: str = "",
    redact_excluded_metadata: bool = True,
) -> ExcludedContextItem:
    """Build an OUT_OF_SCOPE exclusion, masking hidden node IDs/roles when configured."""
    if redact_excluded_metadata:
        masked = hashlib.sha256(f"{doc_id}:{node_id}".encode("utf-8")).hexdigest()[:10]
        return ExcludedContextItem(
            item_id=f"og:{doc_id}:redacted:{masked}{suffix}",
            category=ContextCategory.RETRIEVED_EVIDENCE,
            reason=ExclusionReason.OUT_OF_SCOPE,
            detail=f"Advisory role scope excludes '{active_role}'.",
            estimated_tokens=0,
        )
    return ExcludedContextItem(
        item_id=f"og:{doc_id}:{node_id}{suffix}",
        category=ContextCategory.RETRIEVED_EVIDENCE,
        reason=ExclusionReason.OUT_OF_SCOPE,
        detail=f"Advisory role scope {list(roles)} excludes '{active_role}'.",
        estimated_tokens=estimated_tokens,
    )


class OGSessionCache:
    """Thread-safe bounded LRU cache for parsed .og documents and Pass-1 index scores."""

    def __init__(self, max_entries: int = 128) -> None:
        self._max_entries = max(1, int(max_entries))
        self._lock = threading.RLock()
        self._doc_cache: OrderedDict[
            Tuple[str, int, int, bool],
            Tuple[str, OGDocument, ValidationResult, int],
        ] = OrderedDict()
        self._pass1_cache: OrderedDict[
            Tuple[str, str, str, bool],
            Tuple[List[Tuple[float, OGIndexEntry]], int, List[ExcludedContextItem], int, int],
        ] = OrderedDict()
        self._doc_hits = 0
        self._pass1_hits = 0

    def clear(self) -> None:
        with self._lock:
            self._doc_cache.clear()
            self._pass1_cache.clear()
            self._doc_hits = 0
            self._pass1_hits = 0

    def stats(self) -> Dict[str, int]:
        with self._lock:
            return {
                "doc_entries": len(self._doc_cache),
                "pass1_entries": len(self._pass1_cache),
                "doc_hits": self._doc_hits,
                "pass1_hits": self._pass1_hits,
            }

    def get_document(
        self,
        resolved_path: str,
        st_mtime_ns: int,
        st_size: int,
        verify_hashes: bool,
    ) -> Optional[Tuple[str, OGDocument, ValidationResult, int]]:
        key = (resolved_path, st_mtime_ns, st_size, verify_hashes)
        with self._lock:
            entry = self._doc_cache.get(key)
            if entry is not None:
                self._doc_cache.move_to_end(key)
                self._doc_hits += 1
            return entry

    def put_document(
        self,
        resolved_path: str,
        st_mtime_ns: int,
        st_size: int,
        verify_hashes: bool,
        value: Tuple[str, OGDocument, ValidationResult, int],
    ) -> None:
        key = (resolved_path, st_mtime_ns, st_size, verify_hashes)
        with self._lock:
            self._doc_cache[key] = value
            self._doc_cache.move_to_end(key)
            while len(self._doc_cache) > self._max_entries:
                self._doc_cache.popitem(last=False)

    def get_pass1(
        self,
        content_sha256: str,
        active_role: Optional[str],
        query_digest: str,
        redact_excluded_metadata: bool,
    ) -> Optional[Tuple[List[Tuple[float, OGIndexEntry]], int, List[ExcludedContextItem], int, int]]:
        key = (content_sha256, active_role or "", query_digest, redact_excluded_metadata)
        with self._lock:
            entry = self._pass1_cache.get(key)
            if entry is not None:
                self._pass1_cache.move_to_end(key)
                self._pass1_hits += 1
            return entry

    def put_pass1(
        self,
        content_sha256: str,
        active_role: Optional[str],
        query_digest: str,
        redact_excluded_metadata: bool,
        value: Tuple[List[Tuple[float, OGIndexEntry]], int, List[ExcludedContextItem], int, int],
    ) -> None:
        key = (content_sha256, active_role or "", query_digest, redact_excluded_metadata)
        with self._lock:
            self._pass1_cache[key] = value
            self._pass1_cache.move_to_end(key)
            while len(self._pass1_cache) > self._max_entries:
                self._pass1_cache.popitem(last=False)


_DEFAULT_SESSION_CACHE = OGSessionCache()


class ObjectGraphPassStats(BaseModel):
    """Telemetry for 3-pass ObjectGraph progressive retrieval."""

    doc_id: str = ""
    pass1_index_count: int = 0
    pass1_selected_count: int = 0
    pass2_dense_count: int = 0
    pass2_selected_count: int = 0
    pass3_full_count: int = 0
    closure_nodes_added: int = 0
    role_filtered_count: int = 0
    validation_errors: int = 0
    pass1_tokens_scanned: int = 0
    pass2_tokens_loaded: int = 0
    pass3_tokens_loaded: int = 0
    total_full_doc_tokens: int = 0
    passthrough_bypassed: bool = False
    cache_hit: bool = False
    tokens_saved: int = 0


class ObjectGraphLoadResult(BaseModel):
    """Result of 3-pass ObjectGraph progressive loading and budget enforcement."""

    package: ProgressiveContextPackage
    candidates: List[ContextCandidate] = Field(default_factory=list)
    excluded_pre_build: List[ExcludedContextItem] = Field(default_factory=list)
    pass_stats: ObjectGraphPassStats = Field(default_factory=ObjectGraphPassStats)
    validation: ValidationResult = Field(default_factory=ValidationResult)
    selected_node_ids: List[str] = Field(default_factory=list)
    closure_node_ids: List[str] = Field(default_factory=list)
    advisory_only: bool = True
    governance_authority_granted: bool = False
    authorization_pending_preserved: bool = True


class ObjectGraphProgressiveRetriever:
    """3-Pass Progressive Context Loader for `.og` documents."""

    def __init__(
        self,
        *,
        workspace_root: Optional[Path] = None,
        trusted_skill_roots: Optional[Tuple[Path, ...]] = None,
        session_cache: Optional[OGSessionCache] = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve() if workspace_root else None
        self.trusted_skill_roots = (
            trusted_skill_roots if trusted_skill_roots is not None else _default_trusted_skill_roots()
        )
        self.session_cache = session_cache if session_cache is not None else _DEFAULT_SESSION_CACHE

    def _empty_result(
        self,
        contract: ProgressiveContextContract,
        excluded_pre: List[ExcludedContextItem],
        validation: ValidationResult,
        stats: ObjectGraphPassStats,
    ) -> ObjectGraphLoadResult:
        builder = ProgressiveContextBuilder(
            workspace_root=self.workspace_root,
            trusted_skill_roots=self.trusted_skill_roots,
        )
        package = builder.build(contract, [])
        merged_excluded = list(excluded_pre) + list(package.excluded_items)
        package = package.model_copy(
            update={
                "excluded_items": merged_excluded,
                "diagnostics": {
                    **package.diagnostics,
                    "excluded_count": len(merged_excluded),
                    "pre_build_excluded_count": len(excluded_pre),
                },
                "governance_authority_granted": False,
                "authorization_pending_preserved": contract.authorization_pending_preserved,
            }
        )
        return ObjectGraphLoadResult(
            package=package,
            candidates=[],
            excluded_pre_build=excluded_pre,
            pass_stats=stats,
            validation=validation,
            advisory_only=True,
            governance_authority_granted=False,
            authorization_pending_preserved=contract.authorization_pending_preserved,
        )

    def load_and_select(
        self,
        contract: ProgressiveContextContract,
        *,
        og_path: Optional[Path] = None,
        og_text: Optional[str] = None,
        document: Optional[OGDocument] = None,
        active_role: Optional[str] = None,
        top_k_dense: int = 5,
        top_k_full: int = 2,
        max_depth: Optional[int] = None,
        max_nodes: Optional[int] = None,
        follow_relations: Optional[Sequence[str]] = None,
        verify_hashes: bool = True,
        fail_on_invalid: bool = False,
        include_pass2_dense: bool = True,
        redact_excluded_metadata: bool = True,
        adaptive_budget_packing: bool = True,
        passthrough_small_docs: bool = True,
    ) -> ObjectGraphLoadResult:
        """Execute Pass 1 (::index) -> Pass 2 (::dense) -> Pass 3 (::full + closure)."""
        excluded_pre: List[ExcludedContextItem] = []
        stats = ObjectGraphPassStats()
        doc_cache_hit = False
        pass1_cache_hit = False
        content_sha256 = ""

        # 1. Workspace confinement check BEFORE reading any file
        raw_path_str = str(og_path) if og_path is not None else None
        if raw_path_str is not None:
            path_err = _validate_workspace_path(
                raw_path_str,
                self.workspace_root,
                is_skill=False,
                trusted_skill_roots=self.trusted_skill_roots,
            )
            if path_err is not None:
                if fail_on_invalid:
                    raise ProgressiveContextError(path_err)
                excluded_pre.append(
                    ExcludedContextItem(
                        item_id=f"og_file:{raw_path_str}",
                        category=ContextCategory.RETRIEVED_EVIDENCE,
                        reason=ExclusionReason.SECURITY_REJECTED,
                        detail=path_err,
                        estimated_tokens=0,
                    )
                )
                return self._empty_result(contract, excluded_pre, ValidationResult(is_valid=False), stats)

        # 2. Load, parse & validate OGDocument (with OGSessionCache for file inputs)
        doc: Optional[OGDocument] = document
        validation: Optional[ValidationResult] = None
        if doc is None:
            text_to_parse = og_text
            if text_to_parse is None and og_path is not None:
                p = Path(og_path)
                if not p.exists():
                    err_msg = f"ObjectGraph file not found: {og_path}"
                    if fail_on_invalid:
                        raise ProgressiveContextError(err_msg)
                    excluded_pre.append(
                        ExcludedContextItem(
                            item_id=f"og_file:{og_path}",
                            category=ContextCategory.RETRIEVED_EVIDENCE,
                            reason=ExclusionReason.SOURCE_UNAVAILABLE,
                            detail=err_msg,
                            estimated_tokens=0,
                        )
                    )
                    return self._empty_result(contract, excluded_pre, ValidationResult(is_valid=False), stats)
                st = p.stat()
                resolved_str = str(p.resolve())
                cached_doc = self.session_cache.get_document(
                    resolved_str, st.st_mtime_ns, st.st_size, verify_hashes
                )
                if cached_doc is not None:
                    content_sha256, doc, validation, cached_full_tokens = cached_doc
                    stats.total_full_doc_tokens = cached_full_tokens
                    doc_cache_hit = True
                else:
                    text_to_parse = p.read_text(encoding="utf-8")
                    content_sha256 = hashlib.sha256(text_to_parse.encode("utf-8")).hexdigest()
            elif text_to_parse is not None:
                content_sha256 = hashlib.sha256(text_to_parse.encode("utf-8")).hexdigest()

            if doc is None:
                if text_to_parse is None:
                    raise ProgressiveContextError("One of og_path, og_text, or document must be provided.")
                try:
                    doc = parse_og(text_to_parse, strict=False, verify_hashes=False)
                except OGParseError as exc:
                    if fail_on_invalid:
                        raise ProgressiveContextError(str(exc)) from exc
                    excluded_pre.append(
                        ExcludedContextItem(
                            item_id=f"og_parse:{raw_path_str or 'inline'}",
                            category=ContextCategory.RETRIEVED_EVIDENCE,
                            reason=ExclusionReason.SECURITY_REJECTED,
                            detail=f"ObjectGraph parse error: {exc}",
                            estimated_tokens=0,
                        )
                    )
                    return self._empty_result(contract, excluded_pre, ValidationResult(is_valid=False), stats)
        else:
            content_sha256 = doc.meta.content_sha256 or hashlib.sha256(
                "|".join(doc.node_order).encode("utf-8")
            ).hexdigest()

        doc_id = doc.meta.doc_id or (og_path.stem if og_path else "objectgraph")
        source_ref = str(og_path) if og_path is not None else (doc.meta.source_path or doc_id)
        stats.doc_id = doc_id
        if not doc_cache_hit:
            stats.total_full_doc_tokens = sum(
                estimate_tokens(_format_node_full(n)) for n in doc.nodes.values()
            )

        # 3. Structural & integrity validation
        if validation is None:
            validation = validate_og(
                doc,
                verify_hashes_flag=verify_hashes,
                check_cycles=True,
                check_references=True,
            )
            if validation.is_valid and og_path is not None and og_text is None:
                p = Path(og_path)
                if p.exists():
                    st = p.stat()
                    self.session_cache.put_document(
                        str(p.resolve()),
                        st.st_mtime_ns,
                        st.st_size,
                        verify_hashes,
                        (content_sha256, doc, validation, stats.total_full_doc_tokens),
                    )

        stats.validation_errors = len(validation.errors)
        if not validation.is_valid:
            err_summary = "; ".join(e.message for e in validation.errors[:3])
            if fail_on_invalid:
                raise ProgressiveContextError(f"ObjectGraph validation failed: {err_summary}")
            excluded_pre.append(
                ExcludedContextItem(
                    item_id=f"og:{doc_id}",
                    category=ContextCategory.RETRIEVED_EVIDENCE,
                    reason=ExclusionReason.SECURITY_REJECTED,
                    detail=f"ObjectGraph integrity check failed: {err_summary}",
                    estimated_tokens=stats.total_full_doc_tokens,
                )
            )
            return self._empty_result(contract, excluded_pre, validation, stats)

        # 3b. Small-doc passthrough check (<= 3 nodes or <= 250 tokens): skip Pass-1/2 header framing
        if passthrough_small_docs and _should_bypass_og(len(doc.nodes), stats.total_full_doc_tokens):
            stats.passthrough_bypassed = True
            stats.pass1_index_count = len(doc.index) or len(doc.nodes)
            stats.pass1_tokens_scanned = max(
                1, sum(estimate_tokens(n.title) for n in doc.nodes.values())
            )
            candidates: List[ContextCandidate] = []
            selected_ids: List[str] = []
            for nid in doc.node_order:
                node = doc.nodes[nid]
                if active_role and node.roles and active_role not in node.roles:
                    stats.role_filtered_count += 1
                    excluded_pre.append(
                        _make_out_of_scope_exclusion(
                            doc_id,
                            node.node_id,
                            node.roles,
                            active_role,
                            estimate_tokens(_format_node_passthrough(node)),
                            redact_excluded_metadata=redact_excluded_metadata,
                        )
                    )
                    continue
                body = str(redact_secrets(_format_node_passthrough(node)))
                if not body:
                    continue
                selected_ids.append(nid)
                stats.pass3_full_count += 1
                stats.pass3_tokens_loaded += estimate_tokens(body)
                candidates.append(
                    ContextCandidate(
                        item_id=f"og:{doc_id}:{node.node_id}:passthrough",
                        category=ContextCategory.RETRIEVED_EVIDENCE,
                        stage=LoadingStage.STAGE_3_RETRIEVED_EVIDENCE,
                        content=body,
                        priority=75,
                        relevance_score=1.0,
                        file_path=raw_path_str,
                        project_scope=contract.project_scope,
                        provenance=ContextProvenance(
                            source_type="objectgraph",
                            source_id=f"{doc_id}:{node.node_id}",
                            source_ref=f"{source_ref}#{node.node_id}",
                            retrieval_method="objectgraph_passthrough",
                            selection_reason="Small-doc passthrough (<=3 nodes)",
                            epistemic_kind=EpistemicKind.OBSERVATION,
                        ),
                    )
                )

            builder = ProgressiveContextBuilder(
                workspace_root=self.workspace_root,
                trusted_skill_roots=self.trusted_skill_roots,
            )
            package = builder.build(contract, candidates)
            merged_excluded = list(excluded_pre) + list(package.excluded_items)
            selected_tok = sum(item.tokens for item in package.selected_items)
            tokens_saved = max(0, stats.total_full_doc_tokens - selected_tok)
            stats.cache_hit = doc_cache_hit
            stats.tokens_saved = tokens_saved
            package = package.model_copy(
                update={
                    "excluded_items": merged_excluded,
                    "diagnostics": {
                        **package.diagnostics,
                        "excluded_count": len(merged_excluded),
                        "pre_build_excluded_count": len(excluded_pre),
                        "objectgraph_doc_id": doc_id,
                        "advisory_only": True,
                        "objectgraph_telemetry": {
                            "cache_hit": doc_cache_hit,
                            "doc_cache_hit": doc_cache_hit,
                            "pass1_cache_hit": False,
                            "tokens_saved": tokens_saved,
                            "stale_fallback_count": 0,
                            "passthrough_bypassed": True,
                        },
                    },
                    "governance_authority_granted": False,
                    "authorization_pending_preserved": contract.authorization_pending_preserved,
                }
            )
            return ObjectGraphLoadResult(
                package=package,
                candidates=candidates,
                excluded_pre_build=excluded_pre,
                pass_stats=stats,
                validation=validation,
                selected_node_ids=selected_ids,
                closure_node_ids=[],
                advisory_only=True,
                governance_authority_granted=False,
                authorization_pending_preserved=contract.authorization_pending_preserved,
            )

        # 4. Pass 1 (::index) — lightweight index scan + advisory role filtering (with Pass-1 cache)
        query_digest = hashlib.sha256(contract.task_description.encode("utf-8")).hexdigest()[:16]
        query_tokens = _tokenize(contract.task_description)
        index_entries: List[OGIndexEntry] = list(doc.index)
        if not index_entries:
            for nid in doc.node_order:
                node = doc.nodes[nid]
                index_entries.append(
                    OGIndexEntry(
                        node_id=node.node_id,
                        title=node.title,
                        roles=list(node.roles),
                        dense_tokens=estimate_tokens(node.dense),
                        full_tokens=estimate_tokens(_format_node_full(node)),
                        sha256=node.sha256,
                        summary=node.dense[:160],
                    )
                )
        index_by_id: Dict[str, OGIndexEntry] = {e.node_id: e for e in index_entries}

        cached_p1 = self.session_cache.get_pass1(
            content_sha256, active_role, query_digest, redact_excluded_metadata
        )
        if cached_p1 is not None:
            pass1_scored, p1_tokens_scanned, p1_excluded, p1_role_filtered, p1_idx_count = cached_p1
            stats.pass1_index_count = p1_idx_count
            stats.pass1_tokens_scanned = p1_tokens_scanned
            stats.role_filtered_count += p1_role_filtered
            excluded_pre.extend(p1_excluded)
            pass1_cache_hit = True
        else:
            stats.pass1_index_count = len(index_entries)
            pass1_scored = []
            p1_excluded_local: List[ExcludedContextItem] = []
            p1_role_filtered_local = 0
            for entry in index_entries:
                entry_line = f"{entry.node_id} {entry.title} {entry.summary}"
                stats.pass1_tokens_scanned += estimate_tokens(entry_line)
                if active_role and entry.roles and active_role not in entry.roles:
                    p1_role_filtered_local += 1
                    p1_excluded_local.append(
                        _make_out_of_scope_exclusion(
                            doc_id,
                            entry.node_id,
                            entry.roles,
                            active_role,
                            entry.dense_tokens or entry.full_tokens,
                            redact_excluded_metadata=redact_excluded_metadata,
                        )
                    )
                    continue
                sc = _score_relevance(query_tokens, f"{entry.node_id} {entry.title} {entry.summary}", title=entry.title)
                pass1_scored.append((sc, entry))

            pass1_scored.sort(key=lambda item: (-item[0], item[1].dense_tokens, item[1].node_id))
            stats.role_filtered_count += p1_role_filtered_local
            excluded_pre.extend(p1_excluded_local)
            self.session_cache.put_pass1(
                content_sha256,
                active_role,
                query_digest,
                redact_excluded_metadata,
                (
                    list(pass1_scored),
                    stats.pass1_tokens_scanned,
                    list(p1_excluded_local),
                    p1_role_filtered_local,
                    stats.pass1_index_count,
                ),
            )

        # Budget-aware adaptive Pass-1/Pass-2 selection
        remaining_after_prefix = max(0, contract.budget.total_budget - estimate_tokens(contract.stable_prefix))
        evidence_budget = min(
            contract.budget.category_budgets.get(ContextCategory.RETRIEVED_EVIDENCE, contract.budget.total_budget),
            remaining_after_prefix,
        )
        task_budget = min(
            contract.budget.category_budgets.get(ContextCategory.TASK_CONTEXT, evidence_budget),
            remaining_after_prefix,
        )
        closure_reserve = int(evidence_budget * 0.20)
        primary_full_budget = max(1, evidence_budget - closure_reserve)

        if adaptive_budget_packing and top_k_dense > 0:
            pass1_selected: List[Tuple[float, OGIndexEntry]] = []
            used_dense_tok = 0
            for sc, entry in pass1_scored[: max(0, top_k_dense)]:
                est_d = entry.dense_tokens or 1
                if pass1_selected and used_dense_tok + est_d > task_budget:
                    break
                pass1_selected.append((sc, entry))
                used_dense_tok += est_d
        else:
            pass1_selected = pass1_scored[: max(0, top_k_dense)]
        stats.pass1_selected_count = len(pass1_selected)

        # 5. Pass 2 (::dense) — load dense summaries and re-rank
        candidates = []
        pass2_scored: List[Tuple[float, OGNode]] = []
        for p1_score, entry in pass1_selected:
            node = doc.nodes.get(entry.node_id)
            if node is None:
                continue
            if active_role and node.roles and active_role not in node.roles:
                stats.role_filtered_count += 1
                excluded_pre.append(
                    _make_out_of_scope_exclusion(
                        doc_id,
                        node.node_id,
                        node.roles,
                        active_role,
                        estimate_tokens(node.dense),
                        suffix=":dense",
                        redact_excluded_metadata=redact_excluded_metadata,
                    )
                )
                continue

            redacted_dense = str(redact_secrets(node.dense.strip()))
            stats.pass2_dense_count += 1
            stats.pass2_tokens_loaded += estimate_tokens(redacted_dense)
            dense_score = _score_relevance(query_tokens, f"{node.title} {redacted_dense}", title=node.title)
            combined_score = round(max(p1_score, dense_score), 4)
            pass2_scored.append((combined_score, node))

            if include_pass2_dense and redacted_dense:
                candidates.append(
                    ContextCandidate(
                        item_id=f"og:{doc_id}:{node.node_id}:dense",
                        category=ContextCategory.RETRIEVED_EVIDENCE,
                        stage=LoadingStage.STAGE_2_TASK_CONTEXT,
                        content=f"[{node.node_id}] {node.title}\n{redacted_dense}".strip(),
                        priority=60,
                        relevance_score=combined_score,
                        file_path=raw_path_str,
                        project_scope=contract.project_scope,
                        provenance=ContextProvenance(
                            source_type="objectgraph",
                            source_id=f"{doc_id}:{node.node_id}",
                            source_ref=f"{source_ref}#{node.node_id}",
                            retrieval_method="objectgraph_pass2_dense",
                            selection_reason=f"Pass 2 dense summary (score={combined_score})",
                            epistemic_kind=EpistemicKind.OBSERVATION,
                        ),
                    )
                )

        pass2_scored.sort(key=lambda item: (-item[0], item[1].node_id))
        if adaptive_budget_packing and top_k_full > 0:
            primary_nodes: List[Tuple[float, OGNode]] = []
            used_full_tok = 0
            for sc, node in pass2_scored[: max(0, top_k_full)]:
                idx_entry = index_by_id.get(node.node_id)
                est_f = (
                    idx_entry.full_tokens
                    if (idx_entry is not None and idx_entry.full_tokens > 0)
                    else estimate_tokens(_format_node_full(node))
                )
                if primary_nodes and used_full_tok + est_f > primary_full_budget:
                    break
                primary_nodes.append((sc, node))
                used_full_tok += est_f
        else:
            primary_nodes = pass2_scored[: max(0, top_k_full)]
        stats.pass2_selected_count = len(primary_nodes)

        # 6. Pass 3 (::full + bounded dependency closure)
        eff_max_depth = max_depth if max_depth is not None else doc.traverse.max_depth
        eff_max_nodes = max_nodes if max_nodes is not None else doc.traverse.max_nodes
        eff_relations = set(follow_relations if follow_relations is not None else doc.traverse.follow_relations)

        primary_ids: List[str] = [n.node_id for _, n in primary_nodes]
        primary_score_map: Dict[str, float] = {n.node_id: sc for sc, n in primary_nodes}
        visited: Set[str] = set()
        ordered_full_ids: List[str] = []
        closure_ids: List[str] = []

        queue: deque[Tuple[str, int, bool]] = deque()
        for nid in primary_ids:
            if nid not in visited and len(visited) < eff_max_nodes:
                visited.add(nid)
                queue.append((nid, 0, True))

        while queue:
            curr_id, depth, is_primary = queue.popleft()
            ordered_full_ids.append(curr_id)
            if not is_primary:
                closure_ids.append(curr_id)

            if depth >= eff_max_depth or len(visited) >= eff_max_nodes:
                continue
            curr_node = doc.nodes.get(curr_id)
            if curr_node is None:
                continue

            for edge in curr_node.edges:
                if eff_relations and edge.relation not in eff_relations:
                    continue
                if active_role and edge.role_scope and active_role not in edge.role_scope:
                    stats.role_filtered_count += 1
                    continue
                target_id = edge.target
                if target_id in visited or target_id not in doc.nodes:
                    continue
                target_node = doc.nodes[target_id]
                if active_role and target_node.roles and active_role not in target_node.roles:
                    stats.role_filtered_count += 1
                    excluded_pre.append(
                        _make_out_of_scope_exclusion(
                            doc_id,
                            target_id,
                            target_node.roles,
                            active_role,
                            estimate_tokens(_format_node_full(target_node)),
                            suffix=":closure",
                            redact_excluded_metadata=redact_excluded_metadata,
                        )
                    )
                    continue
                if len(visited) >= eff_max_nodes:
                    break
                visited.add(target_id)
                queue.append((target_id, depth + 1, False))

        for nid in ordered_full_ids:
            node = doc.nodes[nid]
            is_primary = nid in primary_score_map
            full_text = str(redact_secrets(_format_node_full(node)))
            stats.pass3_full_count += 1
            stats.pass3_tokens_loaded += estimate_tokens(full_text)
            candidates.append(
                ContextCandidate(
                    item_id=f"og:{doc_id}:{node.node_id}:full",
                    category=ContextCategory.RETRIEVED_EVIDENCE,
                    stage=LoadingStage.STAGE_3_RETRIEVED_EVIDENCE if is_primary else LoadingStage.STAGE_4_LAZY_SCHEMA,
                    content=full_text,
                    priority=75 if is_primary else 45,
                    relevance_score=primary_score_map.get(nid, 0.5),
                    file_path=raw_path_str,
                    project_scope=contract.project_scope,
                    provenance=ContextProvenance(
                        source_type="objectgraph",
                        source_id=f"{doc_id}:{node.node_id}",
                        source_ref=f"{source_ref}#{node.node_id}",
                        retrieval_method="objectgraph_pass3_full" if is_primary else "objectgraph_pass3_closure",
                        selection_reason=(
                            "Pass 3 full node content"
                            if is_primary
                            else "Pass 3 bounded dependency closure"
                        ),
                        epistemic_kind=EpistemicKind.OBSERVATION,
                    ),
                )
            )

        stats.closure_nodes_added = len(closure_ids)

        # 7. Enforce TokenBudgetConfig, redact_secrets, and ExclusionReason via ProgressiveContextBuilder
        builder = ProgressiveContextBuilder(
            workspace_root=self.workspace_root,
            trusted_skill_roots=self.trusted_skill_roots,
        )
        package = builder.build(contract, candidates)
        merged_excluded = list(excluded_pre) + list(package.excluded_items)
        selected_tok = sum(item.tokens for item in package.selected_items)
        tokens_saved = max(0, stats.total_full_doc_tokens - selected_tok)
        any_cache_hit = doc_cache_hit or pass1_cache_hit
        stats.cache_hit = any_cache_hit
        stats.tokens_saved = tokens_saved
        package = package.model_copy(
            update={
                "excluded_items": merged_excluded,
                "diagnostics": {
                    **package.diagnostics,
                    "excluded_count": len(merged_excluded),
                    "pre_build_excluded_count": len(excluded_pre),
                    "objectgraph_doc_id": doc_id,
                    "advisory_only": True,
                    "objectgraph_telemetry": {
                        "cache_hit": any_cache_hit,
                        "doc_cache_hit": doc_cache_hit,
                        "pass1_cache_hit": pass1_cache_hit,
                        "tokens_saved": tokens_saved,
                        "stale_fallback_count": 0,
                        "passthrough_bypassed": False,
                    },
                },
                "governance_authority_granted": False,
                "authorization_pending_preserved": contract.authorization_pending_preserved,
            }
        )

        return ObjectGraphLoadResult(
            package=package,
            candidates=candidates,
            excluded_pre_build=excluded_pre,
            pass_stats=stats,
            validation=validation,
            selected_node_ids=ordered_full_ids,
            closure_node_ids=closure_ids,
            advisory_only=True,
            governance_authority_granted=False,
            authorization_pending_preserved=contract.authorization_pending_preserved,
        )


def load_objectgraph_context(
    contract: ProgressiveContextContract,
    *,
    og_path: Optional[Path] = None,
    og_text: Optional[str] = None,
    document: Optional[OGDocument] = None,
    workspace_root: Optional[Path] = None,
    active_role: Optional[str] = None,
    top_k_dense: int = 5,
    top_k_full: int = 2,
    max_depth: Optional[int] = None,
    max_nodes: Optional[int] = None,
    verify_hashes: bool = True,
    fail_on_invalid: bool = False,
    redact_excluded_metadata: bool = True,
    adaptive_budget_packing: bool = True,
    passthrough_small_docs: bool = True,
    session_cache: Optional[OGSessionCache] = None,
) -> ObjectGraphLoadResult:
    """Convenience entrypoint for 3-pass ObjectGraph progressive retrieval."""
    retriever = ObjectGraphProgressiveRetriever(
        workspace_root=workspace_root,
        session_cache=session_cache,
    )
    return retriever.load_and_select(
        contract,
        og_path=og_path,
        og_text=og_text,
        document=document,
        active_role=active_role,
        top_k_dense=top_k_dense,
        top_k_full=top_k_full,
        max_depth=max_depth,
        max_nodes=max_nodes,
        verify_hashes=verify_hashes,
        fail_on_invalid=fail_on_invalid,
        redact_excluded_metadata=redact_excluded_metadata,
        adaptive_budget_packing=adaptive_budget_packing,
        passthrough_small_docs=passthrough_small_docs,
    )
