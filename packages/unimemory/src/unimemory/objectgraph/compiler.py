"""Non-destructive Markdown -> ObjectGraph (.og) compiler."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from unimemory.objectgraph.models import (
    EdgeRelation,
    OGCodeBlock,
    OGDocument,
    OGEdge,
    OGIndexEntry,
    OGMeta,
    OGNode,
    OGSchema,
    OGTraversePolicy,
    compute_doc_sha256,
    compute_node_sha256,
    compute_sha256,
    estimate_tokens,
)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_ROLE_COMMENT_RE = re.compile(r"<!--\s*roles?\s*:\s*([^>]+?)\s*-->", re.IGNORECASE)
_ROLE_BRACKET_RE = re.compile(r"\[role\s*:\s*([^\]]+)\]", re.IGNORECASE)
_DEP_LINE_RE = re.compile(r"^(?:depends[_\s]on|requires)\s*:\s*(.+)$", re.IGNORECASE)
_ANCHOR_LINK_RE = re.compile(r"\[[^\]]+\]\(#([A-Za-z0-9_\-]+)\)")
_STEP_LINE_RE = re.compile(r"^\s*\d+[.)]\s+(.+)$")
_WARNING_LINE_RE = re.compile(r"^\s*(?:>\s*\[!(?:WARNING|CAUTION)\]\s*|warning\s*:\s*)(.*)$", re.IGNORECASE)
_ASSERTION_LINE_RE = re.compile(
    r"^\s*(?:assertion|invariant)\s*:\s*(.+)$", re.IGNORECASE
)


def _slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    slug = re.sub(r"[^a-zA-Z0-9\s_-]+", "", normalized).strip().lower()
    slug = re.sub(r"[\s_]+", "_", slug).strip("_")
    return slug or "section"


def should_bypass_og(
    node_count: int,
    total_tokens: int,
    min_tokens: int = 250,
    min_sections: int = 2,
) -> bool:
    """Return True when a document is small enough that .og 3-pass framing adds overhead."""
    return node_count < min_sections or total_tokens < min_tokens


def _extract_yaml_frontmatter(markdown_text: str) -> tuple[str, str]:
    """Extract leading YAML frontmatter before any heading/body, returning (raw_yaml, body)."""
    lines = markdown_text.splitlines(keepends=True)
    if not lines:
        return "", markdown_text
    first = lines[0].lstrip("\ufeff").strip()
    if first != "---":
        return "", markdown_text
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            raw_yaml = "".join(lines[1:idx]).strip("\r\n")
            body = "".join(lines[idx + 1 :])
            return raw_yaml, body
    return "", markdown_text


@dataclass
class _RawSection:
    title: str
    level: int
    lines: list[str] = field(default_factory=list)


def _split_markdown_sections(markdown_text: str, fallback_title: str) -> list[_RawSection]:
    sections: list[_RawSection] = []
    current: _RawSection | None = None
    fence_char: str | None = None
    fence_len = 0

    for line in markdown_text.splitlines():
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence_char is None:
                fence_char, fence_len = marker[0], len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and not fence_match.group(2).strip():
                fence_char, fence_len = None, 0
            if current is None:
                current = _RawSection(title=fallback_title, level=1)
            current.lines.append(line)
            continue

        if fence_char is not None:
            if current is None:
                current = _RawSection(title=fallback_title, level=1)
            current.lines.append(line)
            continue

        heading_match = _HEADING_RE.match(line)
        if heading_match:
            if current is not None:
                sections.append(current)
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            current = _RawSection(title=title, level=level)
            continue

        if current is None:
            if not line.strip():
                continue
            current = _RawSection(title=fallback_title, level=1)
        current.lines.append(line)

    if current is not None:
        sections.append(current)

    if not sections:
        sections.append(_RawSection(title=fallback_title, level=1, lines=markdown_text.splitlines()))

    return sections


def _build_dense_summary(title: str, full_text: str, code_blocks: list[OGCodeBlock]) -> str:
    """Create a compact, high-signal ::dense summary without modifying meaning."""
    summary_lines: list[str] = []
    if title:
        summary_lines.append(title)

    fence_char: str | None = None
    fence_len = 0
    prose_collected = 0
    for raw in full_text.splitlines():
        fm = _FENCE_RE.match(raw)
        if fm:
            marker = fm.group(1)
            if fence_char is None:
                fence_char, fence_len = marker[0], len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and not fm.group(2).strip():
                fence_char, fence_len = None, 0
            continue
        if fence_char is not None:
            continue
        s = raw.strip()
        if not s:
            continue
        summary_lines.append(s)
        prose_collected += len(s)
        if len(summary_lines) >= 4 or prose_collected >= 220:
            break

    if code_blocks:
        langs = [cb.language or "code" for cb in code_blocks]
        summary_lines.append(f"[code: {', '.join(langs)}]")

    return "\n".join(summary_lines).strip()


def _extract_node_artifacts(
    lines: list[str],
) -> tuple[list[OGCodeBlock], list[str], list[str], list[str], list[str], list[tuple[str, str]]]:
    """Extract code blocks, steps, warnings, assertions, roles, and explicit deps."""
    code_blocks: list[OGCodeBlock] = []
    steps: list[str] = []
    warnings: list[str] = []
    assertions: list[str] = []
    roles: list[str] = []
    raw_deps: list[tuple[str, str]] = []

    fence_char: str | None = None
    fence_len = 0
    code_lang = ""
    code_buf: list[str] = []

    for line in lines:
        fm = _FENCE_RE.match(line)
        if fm:
            marker = fm.group(1)
            if fence_char is None:
                fence_char, fence_len = marker[0], len(marker)
                code_lang = fm.group(2).strip()
                code_buf = []
                continue
            elif marker[0] == fence_char and len(marker) >= fence_len and not fm.group(2).strip():
                code_blocks.append(OGCodeBlock(language=code_lang, content="\n".join(code_buf)))
                fence_char, fence_len = None, 0
                code_lang = ""
                code_buf = []
                continue

        if fence_char is not None:
            code_buf.append(line)
            continue

        for m in _ROLE_COMMENT_RE.finditer(line):
            roles.extend([r.strip() for r in m.group(1).split(",") if r.strip()])
        for m in _ROLE_BRACKET_RE.finditer(line):
            roles.extend([r.strip() for r in m.group(1).split(",") if r.strip()])

        step_m = _STEP_LINE_RE.match(line)
        if step_m:
            steps.append(step_m.group(1).strip())

        warn_m = _WARNING_LINE_RE.match(line)
        if warn_m and warn_m.group(1).strip():
            warnings.append(warn_m.group(1).strip())

        assert_m = _ASSERTION_LINE_RE.match(line)
        if assert_m:
            assertions.append(assert_m.group(1).strip())

        dep_m = _DEP_LINE_RE.match(line.strip())
        if dep_m:
            rel = (
                EdgeRelation.REQUIRES.value
                if line.strip().lower().startswith("requires")
                else EdgeRelation.DEPENDS_ON.value
            )
            for target in [t.strip() for t in dep_m.group(1).split(",") if t.strip()]:
                raw_deps.append((rel, target))

        for anchor_m in _ANCHOR_LINK_RE.finditer(line):
            raw_deps.append((EdgeRelation.REFERENCES.value, anchor_m.group(1)))

    # Deduplicate roles preserving order
    unique_roles = list(dict.fromkeys(roles))
    return code_blocks, steps, warnings, assertions, unique_roles, raw_deps


def compile_markdown_to_og(
    markdown_text: str,
    *,
    source_path: str | None = None,
    doc_id: str | None = None,
    title: str | None = None,
    default_roles: list[str] | None = None,
) -> OGDocument:
    """Compile Markdown text into an OGDocument without mutating any source files."""
    frontmatter_raw, body_markdown = _extract_yaml_frontmatter(markdown_text)
    fallback_title = title or (Path(source_path).stem if source_path else "Document")
    sections = _split_markdown_sections(body_markdown, fallback_title=fallback_title)

    doc_title = title or (sections[0].title if sections else fallback_title)
    resolved_doc_id = doc_id or _slugify(doc_title)

    # First pass: assign unique node IDs
    used_ids: dict[str, int] = {}
    node_ids: list[str] = []
    slug_to_node_id: dict[str, str] = {}
    for sec in sections:
        base = _slugify(sec.title)
        if base not in used_ids:
            used_ids[base] = 1
            nid = base
        else:
            used_ids[base] += 1
            nid = f"{base}_{used_ids[base]}"
        node_ids.append(nid)
        slug_to_node_id.setdefault(base, nid)
        slug_to_node_id.setdefault(sec.title.strip().lower(), nid)

    node_id_set = set(node_ids)
    all_roles: set[str] = set(default_roles or [])

    doc = OGDocument(
        meta=OGMeta(
            version="1.0",
            doc_id=resolved_doc_id,
            title=doc_title,
            source_path=source_path or "",
            source_sha256=compute_sha256(markdown_text),
            extra={"frontmatter_raw": frontmatter_raw} if frontmatter_raw else {},
        ),
        schema_spec=OGSchema(),
        traverse=OGTraversePolicy(),
    )

    # Second pass: materialize nodes + index
    for nid, sec in zip(node_ids, sections):
        full_lines = list(sec.lines)
        while full_lines and not full_lines[0].strip():
            full_lines.pop(0)
        while full_lines and not full_lines[-1].strip():
            full_lines.pop()
        full_text = "\n".join(full_lines)

        code_blocks, steps, warnings, assertions, extracted_roles, raw_deps = _extract_node_artifacts(
            full_lines
        )
        roles = extracted_roles or list(default_roles or [])
        all_roles.update(roles)

        edges: list[OGEdge] = []
        seen_edges: set[tuple[str, str]] = set()
        for rel, target_raw in raw_deps:
            target_norm = _slugify(target_raw)
            resolved_target = (
                target_raw
                if target_raw in node_id_set
                else slug_to_node_id.get(target_norm) or slug_to_node_id.get(target_raw.lower())
            )
            if resolved_target and resolved_target != nid and (rel, resolved_target) not in seen_edges:
                seen_edges.add((rel, resolved_target))
                edges.append(OGEdge(source=nid, target=resolved_target, relation=rel))

        dense_text = _build_dense_summary(sec.title, full_text, code_blocks)
        node = OGNode(
            node_id=nid,
            title=sec.title,
            level=sec.level,
            roles=roles,
            dense=dense_text,
            full=full_text,
            steps=steps,
            code_blocks=code_blocks,
            warnings=warnings,
            assertions=assertions,
            edges=edges,
        )
        node.sha256 = compute_node_sha256(node)
        doc.nodes[nid] = node
        doc.node_order.append(nid)

        first_line = dense_text.splitlines()[0] if dense_text else sec.title
        doc.index.append(
            OGIndexEntry(
                node_id=nid,
                title=sec.title,
                roles=roles,
                dense_tokens=estimate_tokens(dense_text),
                full_tokens=estimate_tokens(full_text),
                sha256=node.sha256[:16],
                summary=first_line[:120],
            )
        )

    doc.schema_spec.roles = sorted(all_roles)
    doc.meta.content_sha256 = compute_doc_sha256(doc)
    return doc


def compile_markdown_file(
    md_path: str | Path,
    *,
    output_og_path: str | Path | None = None,
    write_file: bool = False,
    default_roles: list[str] | None = None,
) -> tuple[OGDocument, str]:
    """Non-destructively compile a Markdown file into an OGDocument and serialized .og text."""
    from unimemory.objectgraph.exporter import export_og_to_text

    src = Path(md_path)
    markdown_text = src.read_text(encoding="utf-8")
    doc = compile_markdown_to_og(
        markdown_text,
        source_path=str(src),
        doc_id=_slugify(src.stem),
        default_roles=default_roles,
    )
    og_text = export_og_to_text(doc)
    if write_file:
        dest = Path(output_og_path) if output_og_path else src.with_suffix(".og")
        if dest.resolve() == src.resolve():
            raise ValueError("Refusing to overwrite original Markdown source file.")
        dest.write_text(og_text, encoding="utf-8")
    return doc, og_text
