"""UniSkill ObjectGraph (.og) Skill Adapter.

Loads structured `.og` skill procedures (`::steps`, `::warning`, `::assertion`)
as declarative metadata ONLY. Never evaluates assertions/warnings as code,
never executes steps automatically, and NEVER grants execution or governance
authority (`governance_authority_granted=False`, `execution_authority_granted=False`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from unimemory.context_contracts import (
    ContextCandidate,
    ContextCategory,
    ContextProvenance,
    EpistemicKind,
    LoadingStage,
)
from univerify.redaction import redact_secrets
from unimemory.objectgraph import (
    OGDocument,
    OGNode,
    OGParseError,
    parse_og,
    validate_og,
)


class OGSkillSecurityError(ValueError):
    """Raised when an .og skill violates workspace confinement or integrity checks."""


def _default_trusted_skill_roots() -> Tuple[Path, ...]:
    home = Path.home()
    return (home / ".agents" / "skills", home / ".gemini" / "skills")


def _check_skill_path(
    og_path: Path,
    workspace_root: Optional[Path],
    trusted_skill_roots: Tuple[Path, ...],
) -> None:
    if ".." in og_path.parts:
        raise OGSkillSecurityError(f"Path traversal rejected: {og_path}")
    resolved = (workspace_root / og_path).resolve() if (workspace_root and not og_path.is_absolute()) else og_path.resolve()
    if workspace_root is not None:
        try:
            resolved.relative_to(workspace_root.resolve())
            return
        except ValueError:
            for root in trusted_skill_roots:
                try:
                    resolved.relative_to(root.resolve())
                    return
                except ValueError:
                    continue
            raise OGSkillSecurityError(f"Skill path escapes workspace_root and trusted roots: {og_path}")
    elif og_path.is_absolute():
        for root in trusted_skill_roots:
            try:
                resolved.relative_to(root.resolve())
                return
            except ValueError:
                continue
        raise OGSkillSecurityError(f"Absolute skill path rejected without workspace_root: {og_path}")


class OGSkillProcedure(BaseModel):
    """Declarative-only representation of a structured .og skill node."""

    skill_id: str
    node_id: str
    title: str
    roles: List[str] = Field(default_factory=list)
    dense: str = ""
    steps: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    assertions: List[str] = Field(default_factory=list)
    code_blocks: List[Dict[str, str]] = Field(default_factory=list)
    sha256: str = ""
    advisory_only: bool = True
    governance_authority_granted: bool = False
    execution_authority_granted: bool = False


class OGSkillPackage(BaseModel):
    """Collection of declarative .og skill procedures."""

    doc_id: str
    source_path: str
    procedures: List[OGSkillProcedure] = Field(default_factory=list)
    excluded_procedures: List[Dict[str, str]] = Field(default_factory=list)
    advisory_only: bool = True
    governance_authority_granted: bool = False
    execution_authority_granted: bool = False


def _node_to_skill_procedure(doc_id: str, node: OGNode) -> OGSkillProcedure:
    return OGSkillProcedure(
        skill_id=f"{doc_id}:{node.node_id}",
        node_id=node.node_id,
        title=redact_secrets(node.title),
        roles=list(node.roles),
        dense=redact_secrets(node.dense),
        steps=[redact_secrets(s) for s in node.steps],
        warnings=[redact_secrets(w) for w in node.warnings],
        assertions=[redact_secrets(a) for a in node.assertions],
        code_blocks=[
            {"language": cb.language, "content": redact_secrets(cb.content)}
            for cb in node.code_blocks
        ],
        sha256=node.sha256,
        advisory_only=True,
        governance_authority_granted=False,
        execution_authority_granted=False,
    )


def load_og_skill_document(
    doc: OGDocument,
    *,
    source_ref: str = "inline.og",
    active_role: Optional[str] = None,
    verify_hashes: bool = True,
) -> OGSkillPackage:
    """Extract declarative skill procedures from a validated OGDocument."""
    validation = validate_og(
        doc,
        verify_hashes_flag=verify_hashes,
        check_cycles=True,
        check_references=True,
    )
    if not validation.is_valid:
        err_msg = "; ".join(e.message for e in validation.errors[:3])
        raise OGSkillSecurityError(f"ObjectGraph skill validation failed: {err_msg}")

    doc_id = doc.meta.doc_id or Path(source_ref).stem or "og_skill"
    procedures: List[OGSkillProcedure] = []
    excluded: List[Dict[str, str]] = []

    for nid in doc.node_order:
        node = doc.nodes[nid]
        if active_role and node.roles and active_role not in node.roles:
            excluded.append(
                {
                    "node_id": node.node_id,
                    "reason": "OUT_OF_SCOPE",
                    "detail": f"Advisory role scope {node.roles} excludes '{active_role}'.",
                }
            )
            continue
        procedures.append(_node_to_skill_procedure(doc_id, node))

    return OGSkillPackage(
        doc_id=doc_id,
        source_path=source_ref,
        procedures=procedures,
        excluded_procedures=excluded,
        advisory_only=True,
        governance_authority_granted=False,
        execution_authority_granted=False,
    )


def load_og_skill_text(
    og_text: str,
    *,
    source_ref: str = "inline.og",
    active_role: Optional[str] = None,
    verify_hashes: bool = True,
) -> OGSkillPackage:
    """Parse and load declarative skill procedures from raw `.og` text."""
    try:
        doc = parse_og(og_text, strict=False, verify_hashes=False)
    except OGParseError as exc:
        raise OGSkillSecurityError(f"Invalid .og skill syntax: {exc}") from exc
    return load_og_skill_document(
        doc,
        source_ref=source_ref,
        active_role=active_role,
        verify_hashes=verify_hashes,
    )


def load_og_skill_file(
    og_path: Path,
    *,
    workspace_root: Optional[Path] = None,
    trusted_skill_roots: Optional[Tuple[Path, ...]] = None,
    active_role: Optional[str] = None,
    verify_hashes: bool = True,
) -> OGSkillPackage:
    """Load declarative `.og` skill procedures from disk with path confinement."""
    roots = trusted_skill_roots if trusted_skill_roots is not None else _default_trusted_skill_roots()
    _check_skill_path(og_path, workspace_root, roots)
    resolved = (workspace_root / og_path).resolve() if (workspace_root and not og_path.is_absolute()) else og_path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"ObjectGraph skill file not found: {og_path}")
    text = resolved.read_text(encoding="utf-8")
    return load_og_skill_text(
        text,
        source_ref=str(og_path),
        active_role=active_role,
        verify_hashes=verify_hashes,
    )


def build_og_skill_candidates(
    og_path: Path,
    *,
    workspace_root: Optional[Path] = None,
    trusted_skill_roots: Optional[Tuple[Path, ...]] = None,
    active_role: Optional[str] = None,
    lazy_load: bool = True,
    verify_hashes: bool = True,
) -> List[ContextCandidate]:
    """Convert declarative `.og` skill procedures into ContextCandidate items."""
    pkg = load_og_skill_file(
        og_path,
        workspace_root=workspace_root,
        trusted_skill_roots=trusted_skill_roots,
        active_role=active_role,
        verify_hashes=verify_hashes,
    )
    candidates: List[ContextCandidate] = []
    for proc in pkg.procedures:
        if lazy_load:
            content = (
                f"Skill Procedure: {proc.skill_id} ({proc.title}) | "
                f"steps={len(proc.steps)} warnings={len(proc.warnings)} assertions={len(proc.assertions)} | "
                f"advisory_only=True"
            )
            if proc.dense:
                content = f"{content}\n{proc.dense}"
        else:
            sections = [f"Skill Procedure (Declarative Only): {proc.title}"]
            if proc.dense:
                sections.append(proc.dense)
            if proc.steps:
                sections.append("Steps:\n" + "\n".join(f"- {s}" for s in proc.steps))
            if proc.warnings:
                sections.append("Warnings:\n" + "\n".join(f"- {w}" for w in proc.warnings))
            if proc.assertions:
                sections.append("Assertions (metadata only):\n" + "\n".join(f"- {a}" for a in proc.assertions))
            content = "\n\n".join(sections)

        candidates.append(
            ContextCandidate(
                item_id=f"skill:og:{proc.skill_id}",
                category=ContextCategory.LAZY_SCHEMA if lazy_load else ContextCategory.TASK_CONTEXT,
                stage=LoadingStage.STAGE_4_LAZY_SCHEMA if lazy_load else LoadingStage.STAGE_3_RETRIEVED_EVIDENCE,
                content=content,
                priority=40,
                relevance_score=0.8,
                file_path=str(og_path),
                lazy_loader_ref=str(og_path) if lazy_load else None,
                provenance=ContextProvenance(
                    source_type="skill",
                    source_id=proc.skill_id,
                    source_ref=f"{og_path}#{proc.node_id}",
                    retrieval_method="uniskill_objectgraph_adapter",
                    selection_reason="Declarative .og skill procedure (no execution/governance authority)",
                    epistemic_kind=EpistemicKind.OBSERVATION,
                ),
            )
        )
    return candidates
