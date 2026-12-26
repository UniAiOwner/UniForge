"""
Deterministic Project Knowledge & Relationship Extractor (`UM-PIE`).

Parses Markdown (+ YAML-like frontmatter), JSON reports, ADRs, and source files
without requiring any LLM, embeddings, or network access.
"""

from __future__ import annotations
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any
from unimemory.codebase_vfs import SYMBOL_PATTERNS, _extract_python_ast_symbols

logger = logging.getLogger(__name__)


@dataclass
class ExtractedKnowledge:
    entity_type: str
    canonical_name: str
    description: str
    source_section: str = ""
    extraction_method: str = "deterministic"
    confidence: float = 1.0
    supersedes: str = ""
    conflicts_with: str = ""
    deprecated_by: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExtractedRelation:
    subject: str
    predicate: str
    obj: str
    confidence: float = 1.0


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Parse simple YAML-style `---` frontmatter deterministically without external deps."""
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    end_idx = None
    for idx in range(1, min(len(lines), 80)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, text

    fm: dict[str, Any] = {}
    for raw in lines[1:end_idx]:
        if ":" not in raw or raw.strip().startswith("#"):
            continue
        k, v = raw.split(":", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if val.startswith("[") and val.endswith("]"):
            fm[key] = [x.strip().strip('"').strip("'") for x in val[1:-1].split(",") if x.strip()]
        else:
            fm[key] = val
    body = "\n".join(lines[end_idx + 1 :])
    return fm, body


def _section_to_entity_type(section_title: str) -> str:
    low = section_title.lower()
    if "module" in low:
        return "Module"
    if "component" in low:
        return "Component"
    if "feature" in low:
        return "Feature"
    if "requirement" in low:
        return "Requirement"
    if "decision" in low or "adr" in low:
        return "ArchitectureDecision"
    if "constraint" in low or "invariant" in low:
        return "Constraint"
    if "dependen" in low:
        return "Dependency"
    if "interface" in low or "api" in low:
        return "Interface"
    if "workflow" in low:
        return "Workflow"
    if "milestone" in low:
        return "Milestone"
    if "task" in low:
        return "Task"
    if "risk" in low:
        return "Risk"
    if "test" in low:
        return "Test"
    if "deprecat" in low:
        return "Deprecation"
    if "reject" in low:
        return "Rejection"
    return "Feature"


_AMBIGUITY_MARKERS = (
    "tbd",
    "todo",
    "etc.",
    "maybe",
    "might",
    "approximately",
    "as needed",
    "somehow",
    "various",
    "unclear",
)


def _assess_ambiguity(text: str) -> tuple[bool, list[str]]:
    low = text.lower()
    reasons = [f"contains_vague_term:{m}" for m in _AMBIGUITY_MARKERS if re.search(rf"\b{re.escape(m.rstrip('.'))}", low)]
    if not text.strip() and not reasons:
        reasons.append("empty_description")
    return bool(reasons), reasons


def extract_from_markdown(
    *,
    relative_path: str,
    text: str,
    frontmatter: dict[str, Any],
    source_category: str,
) -> tuple[list[ExtractedKnowledge], list[ExtractedRelation]]:
    items: list[ExtractedKnowledge] = []
    relations: list[ExtractedRelation] = []

    project_name = str(frontmatter.get("project", "")).strip()
    module_name = str(frontmatter.get("module", "")).strip()
    title = str(frontmatter.get("title", "")).strip()
    supersedes = str(frontmatter.get("supersedes", "")).strip()
    conflicts_with = str(frontmatter.get("conflicts_with", "")).strip()
    deprecated_by = str(frontmatter.get("deprecated_by", "")).strip()

    # Extract embedded UNIGOV_INVARIANT blocks deterministically
    inv_block_re = re.compile(
        r"<!--\s*UNIGOV_INVARIANT_START\s*-->(.*?)<!--\s*UNIGOV_INVARIANT_END\s*-->",
        re.DOTALL,
    )
    for m_inv in inv_block_re.finditer(text):
        line_start = text[: m_inv.start()].count("\n") + 1
        line_end = text[: m_inv.end()].count("\n") + 1
        raw_json = m_inv.group(1).strip()
        try:
            payload = json.loads(raw_json)
            inv_list = payload if isinstance(payload, list) else [payload]
            for inv in inv_list:
                if not isinstance(inv, dict):
                    continue
                inv_id = str(inv.get("invariant_id") or inv.get("title") or f"INV-{line_start}").strip()
                inv_title = str(inv.get("title") or inv_id).strip()
                items.append(
                    ExtractedKnowledge(
                        entity_type="Constraint",
                        canonical_name=inv_id[:120],
                        description=inv_title[:400],
                        source_section="Invariants",
                        extraction_method="unigov_invariant_block",
                        metadata={
                            "relative_path": relative_path,
                            "line_start": line_start,
                            "line_end": line_end,
                            "certainty": "EXPLICIT",
                            "invariant": inv,
                        },
                    )
                )
        except json.JSONDecodeError as exc:
            logger.debug("Skipping non-JSON structured block during knowledge extraction: %s", exc)

    # Track current heading
    current_section = "Document"
    doc_summary_lines: list[str] = []
    lines = text.splitlines()

    prefix_re = re.compile(
        r"^(?:[-*]\s+|\d+\.\s+)?(Module|Component|Feature|Requirement|ArchitectureDecision|ADR|Constraint|Dependency|Interface|Workflow|Milestone|Task|Risk|Test|Deprecation|Rejection)\s*:\s*(.+)$",
        re.IGNORECASE,
    )
    numbered_req_re = re.compile(r"^(?:REQ-\d+|(\d+)\.)\s+(.+)$")
    rel_dep_re = re.compile(r"depends\s+on\s+([A-Za-z0-9_.-]+)", re.IGNORECASE)

    table_headers: list[str] | None = None
    in_table = False

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            table_headers = None
            in_table = False
            continue
        if stripped.startswith("#"):
            table_headers = None
            in_table = False
            heading = stripped.lstrip("#").strip()
            if not title and stripped.startswith("# "):
                title = heading
            current_section = heading
            continue

        # Markdown table row extraction
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells if c):
                in_table = True
                continue
            if not in_table and table_headers is None:
                table_headers = cells
                continue
            if table_headers and len(cells) >= 2 and cells[0]:
                cname = cells[0].strip("`*")
                desc = " | ".join(cells[1:]).strip()
                is_amb, amb_reasons = _assess_ambiguity(desc)
                items.append(
                    ExtractedKnowledge(
                        entity_type=_section_to_entity_type(current_section),
                        canonical_name=cname[:120],
                        description=desc[:400],
                        source_section=current_section,
                        extraction_method="markdown_table_row",
                        confidence=0.5 if is_amb else 1.0,
                        metadata={
                            "relative_path": relative_path,
                            "line_start": idx,
                            "line_end": idx,
                            "table_headers": table_headers,
                            "certainty": "UNRESOLVED" if is_amb else "EXPLICIT",
                            "ambiguous": is_amb,
                            "ambiguity_reasons": amb_reasons,
                        },
                    )
                )
            continue
        table_headers = None
        in_table = False

        m_pref = prefix_re.match(stripped)
        if m_pref:
            raw_etype = m_pref.group(1)
            etype = "ArchitectureDecision" if raw_etype.upper() == "ADR" else raw_etype
            rest = m_pref.group(2).strip()
            if " — " in rest:
                cname, desc = rest.split(" — ", 1)
            elif " - " in rest:
                cname, desc = rest.split(" - ", 1)
            elif ": " in rest:
                cname, desc = rest.split(": ", 1)
            else:
                cname, desc = rest, rest
            cname = cname.strip().strip("`*")
            is_amb, amb_reasons = _assess_ambiguity(desc)
            items.append(
                ExtractedKnowledge(
                    entity_type=etype,
                    canonical_name=cname[:120],
                    description=desc.strip()[:400],
                    source_section=current_section,
                    extraction_method="markdown_typed_directive",
                    confidence=0.5 if is_amb else 1.0,
                    supersedes=supersedes,
                    conflicts_with=conflicts_with,
                    deprecated_by=deprecated_by,
                    metadata={
                        "relative_path": relative_path,
                        "line_start": idx,
                        "line_end": idx,
                        "certainty": "UNRESOLVED" if is_amb else "EXPLICIT",
                        "ambiguous": is_amb,
                        "ambiguity_reasons": amb_reasons,
                    },
                )
            )
            if module_name and etype in ("Feature", "Component"):
                pred = "FEATURE_BELONGS_TO_MODULE" if etype == "Feature" else "MODULE_CONTAINS_COMPONENT"
                if pred == "MODULE_CONTAINS_COMPONENT":
                    relations.append(ExtractedRelation(module_name, pred, cname))
                else:
                    relations.append(ExtractedRelation(cname, pred, module_name))
            m_dep = rel_dep_re.search(desc)
            if m_dep:
                relations.append(ExtractedRelation(cname, "COMPONENT_DEPENDS_ON_COMPONENT", m_dep.group(1)))
            continue

        m_num = numbered_req_re.match(stripped)
        if m_num and ("requirement" in current_section.lower() or stripped.upper().startswith("REQ-")):
            req_body = m_num.group(2).strip()
            req_id = ""
            m_req_id = re.match(r"^(REQ-\d+)\s*:\s*(.+)$", req_body, re.IGNORECASE)
            if m_req_id:
                req_id = m_req_id.group(1).upper()
                req_body = m_req_id.group(2).strip()

            if " — " in req_body:
                cname, desc = req_body.split(" — ", 1)
            elif " - " in req_body:
                cname, desc = req_body.split(" - ", 1)
            elif ": " in req_body:
                cname, desc = req_body.split(": ", 1)
            else:
                cname, desc = req_body[:80], req_body
            cname = cname.strip().strip("`*")
            is_amb, amb_reasons = _assess_ambiguity(req_body)
            items.append(
                ExtractedKnowledge(
                    entity_type="Requirement",
                    canonical_name=cname[:120],
                    description=desc.strip()[:400],
                    source_section=current_section,
                    extraction_method="markdown_numbered_requirement",
                    confidence=0.5 if is_amb else 1.0,
                    metadata={
                        "relative_path": relative_path,
                        "line_start": idx,
                        "line_end": idx,
                        "requirement_id": req_id,
                        "certainty": "UNRESOLVED" if is_amb else "EXPLICIT",
                        "ambiguous": is_amb,
                        "ambiguity_reasons": amb_reasons,
                    },
                )
            )
            continue

        if stripped.startswith(("- ", "* ")) and current_section != "Document":
            bullet = stripped[2:].strip()
            etype = _section_to_entity_type(current_section)
            if " — " in bullet:
                cname, desc = bullet.split(" — ", 1)
            elif ": " in bullet:
                cname, desc = bullet.split(": ", 1)
            else:
                cname, desc = bullet[:80], bullet
            cname = cname.strip().strip("`*")
            is_amb, amb_reasons = _assess_ambiguity(desc)
            items.append(
                ExtractedKnowledge(
                    entity_type=etype,
                    canonical_name=cname[:120],
                    description=desc.strip()[:400],
                    source_section=current_section,
                    extraction_method="markdown_section_bullet",
                    confidence=0.5 if is_amb else 1.0,
                    metadata={
                        "relative_path": relative_path,
                        "line_start": idx,
                        "line_end": idx,
                        "certainty": "UNRESOLVED" if is_amb else "EXPLICIT",
                        "ambiguous": is_amb,
                        "ambiguity_reasons": amb_reasons,
                    },
                )
            )
            m_dep = rel_dep_re.search(bullet)
            if m_dep:
                relations.append(ExtractedRelation(module_name or cname, "COMPONENT_DEPENDS_ON_COMPONENT", m_dep.group(1)))
        elif len(doc_summary_lines) < 3 and not stripped.startswith(("```", "|", "---", "<!--")):
            doc_summary_lines.append(stripped)

    # Ensure primary document entity exists
    doc_name = title or relative_path.rsplit("/", 1)[-1]
    doc_etype = "ArchitectureDecision" if source_category == "ADR" else ("Project" if source_category == "PROJECT_VISION" else "Feature")
    if module_name and doc_etype not in ("ArchitectureDecision", "Project"):
        doc_etype = "Module"
        doc_name = module_name

    doc_desc = " ".join(doc_summary_lines)[:400] or f"Ingested from {relative_path}"
    items.insert(
        0,
        ExtractedKnowledge(
            entity_type=doc_etype,
            canonical_name=doc_name[:120],
            description=doc_desc,
            source_section="Header",
            extraction_method="markdown_document",
            supersedes=supersedes,
            conflicts_with=conflicts_with,
            deprecated_by=deprecated_by,
            metadata=dict(frontmatter),
        ),
    )

    # Explicit frontmatter relationships
    deps = frontmatter.get("depends_on", [])
    if isinstance(deps, str):
        deps = [d.strip() for d in deps.split(",") if d.strip()]
    for dep in deps:
        relations.append(ExtractedRelation(doc_name, "COMPONENT_DEPENDS_ON_COMPONENT", dep))

    if project_name and module_name:
        relations.append(ExtractedRelation(project_name, "PROJECT_CONTAINS_MODULE", module_name))
    if supersedes:
        relations.append(ExtractedRelation(doc_name, "DECISION_SUPERSEDES_DECISION", supersedes))
    if conflicts_with:
        relations.append(ExtractedRelation(doc_name, "ITEM_CONFLICTS_WITH", conflicts_with))
    if deprecated_by:
        relations.append(ExtractedRelation(doc_name, "ITEM_DEPRECATED_BY", deprecated_by))

    verifies = frontmatter.get("verifies", "")
    if verifies:
        relations.append(ExtractedRelation(doc_name, "TEST_VERIFIES_REQUIREMENT", str(verifies)))
    implements = frontmatter.get("implements", "")
    if implements:
        relations.append(ExtractedRelation(doc_name, "TASK_IMPLEMENTS_FEATURE", str(implements)))

    return items, relations


def extract_from_json(
    *,
    relative_path: str,
    text: str,
    source_category: str,
) -> tuple[list[ExtractedKnowledge], list[ExtractedRelation]]:
    data = json.loads(text)
    if not isinstance(data, dict):
        return [], []
    cname = str(data.get("target") or data.get("feature") or data.get("module") or relative_path)
    desc = str(data.get("summary") or data.get("description") or json.dumps(data)[:300])
    etype = "VerificationEvidence" if source_category in ("TEST_REPORT", "AUDIT_REPORT") else "ImplementationEvidence"
    items = [
        ExtractedKnowledge(
            entity_type=etype,
            canonical_name=cname[:120],
            description=desc[:400],
            source_section="JSON",
            extraction_method="structured_json",
            metadata=data,
        )
    ]
    rels: list[ExtractedRelation] = []
    if data.get("verifies"):
        rels.append(ExtractedRelation(cname, "REPORTS_VERIFICATION_OF", str(data["verifies"])))
    if data.get("implements"):
        rels.append(ExtractedRelation(cname, "EVIDENCE_SUPPORTS_IMPLEMENTATION", str(data["implements"])))
    return items, rels


def extract_from_source_code(
    *,
    relative_path: str,
    text: str,
) -> tuple[list[ExtractedKnowledge], list[ExtractedRelation]]:
    items: list[ExtractedKnowledge] = []
    rels: list[ExtractedRelation] = []
    if relative_path.endswith(".py"):
        syms = _extract_python_ast_symbols(text) or []
        for sname, stype, lineno, summary in syms:
            if stype == "class":
                items.append(
                    ExtractedKnowledge(
                        entity_type="Component",
                        canonical_name=sname,
                        description=summary or f"Python {stype} in {relative_path}:{lineno}",
                        source_section=f"line:{lineno}",
                        extraction_method="python_ast",
                    )
                )
    else:
        for stype, pat in SYMBOL_PATTERNS.items():
            if stype in ("class", "entity"):
                for m in pat.finditer(text):
                    sname = m.group(1)
                    items.append(
                        ExtractedKnowledge(
                            entity_type="Component",
                            canonical_name=sname,
                            description=f"{stype} in {relative_path}",
                            source_section="regex_symbol",
                            extraction_method="regex_symbol",
                            confidence=0.85,
                        )
                    )
    return items, rels
