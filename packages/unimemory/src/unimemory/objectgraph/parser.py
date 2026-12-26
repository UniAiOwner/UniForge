"""Fence-aware parser for ObjectGraph (.og) documents."""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

from unimemory.objectgraph.models import (
    EdgeRelation,
    OGCodeBlock,
    OGDocument,
    OGDuplicateNodeError,
    OGEdge,
    OGHashMismatchError,
    OGIndexEntry,
    OGMeta,
    OGNode,
    OGParseError,
    OGSchema,
    OGTraversePolicy,
    compute_node_sha256,
)

_NODE_HEADER_RE = re.compile(r"^::node\[([A-Za-z0-9_.\-/:]+)\](?:\s+(.*))?$")
_CODE_HEADER_RE = re.compile(r"^::code(?:\[([^\]]+)\]|(?:\s+([A-Za-z0-9_.\-+]+)))?\s*$")
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_ARROW_EDGE_RE = re.compile(
    r"^->(?:\[(?P<opts>[^\]]+)\])?\s+(?:(?P<rel>[A-Za-z_][A-Za-z0-9_]*)\s+)?(?P<target>[A-Za-z0-9_.\-/:]+)\s*$"
)
_KV_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_.\-]*)\s*:\s*(.*)$")
_STEP_PREFIX_RE = re.compile(r"^(?:\d+[.)]|[-*+])\s+(.*)$")

_TOP_DIRECTIVES = {"::meta", "::schema", "::index", "::traverse"}
_NODE_SUB_DIRECTIVES = {"::dense", "::full", "::steps", "::code", "::warning", "::assertion"}


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_inline_attrs(attr_str: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    if not attr_str or not attr_str.strip():
        return attrs
    try:
        tokens = shlex.split(attr_str)
    except ValueError:
        tokens = attr_str.split()
    for token in tokens:
        if "=" in token:
            k, v = token.split("=", 1)
            attrs[k.strip()] = v.strip()
    return attrs


def _parse_edge_line(source_id: str, line: str) -> OGEdge | None:
    stripped = line.strip()
    match = _ARROW_EDGE_RE.match(stripped)
    if match:
        opts = (match.group("opts") or "").strip()
        rel = (match.group("rel") or "").strip()
        target = match.group("target").strip()
        roles: list[str] = []
        if opts:
            for part in opts.split(";"):
                part = part.strip()
                if part.startswith(":role="):
                    roles.extend(_split_csv(part[len(":role=") :]))
                elif part.startswith("role="):
                    roles.extend(_split_csv(part[len("role=") :]))
                elif not rel:
                    rel = part
        if not rel:
            rel = EdgeRelation.REFERENCES.value
        return OGEdge(source=source_id, target=target, relation=rel, role_scope=roles)
    return None


def _parse_index_line(line: str) -> OGIndexEntry | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    parts = [p.strip() for p in stripped.split("|")]
    node_id = parts[0]
    if not node_id:
        return None
    entry = OGIndexEntry(node_id=node_id)
    if len(parts) >= 2 and "=" not in parts[1]:
        entry.title = parts[1]
        rest = parts[2:]
    else:
        rest = parts[1:]

    for part in rest:
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k = k.strip().lower()
        v = v.strip()
        if k == "title":
            entry.title = v
        elif k == "roles":
            entry.roles = _split_csv(v)
        elif k == "tokens":
            if "/" in v:
                d_str, f_str = v.split("/", 1)
                entry.dense_tokens = int(d_str.strip() or 0)
                entry.full_tokens = int(f_str.strip() or 0)
            else:
                entry.dense_tokens = int(v or 0)
        elif k == "sha256":
            entry.sha256 = v
        elif k == "summary":
            entry.summary = v
    return entry


def _extract_code_block(language_hint: str, lines: list[str]) -> OGCodeBlock:
    lang = language_hint.strip()
    cleaned = list(lines)
    while cleaned and not cleaned[0].strip():
        cleaned.pop(0)
    while cleaned and not cleaned[-1].strip():
        cleaned.pop()

    if len(cleaned) >= 2:
        open_match = _FENCE_RE.match(cleaned[0])
        close_match = _FENCE_RE.match(cleaned[-1])
        if open_match and close_match and close_match.group(1)[0] == open_match.group(1)[0]:
            fence_lang = open_match.group(2).strip()
            if not lang and fence_lang:
                lang = fence_lang
            cleaned = cleaned[1:-1]

    return OGCodeBlock(language=lang, content="\n".join(cleaned))


def _finalize_sub_block(
    node: OGNode,
    sub_kind: str | None,
    sub_lang: str,
    buf: list[str],
) -> None:
    if sub_kind is None:
        return
    if sub_kind == "::dense":
        node.dense = "\n".join(buf).strip()
    elif sub_kind == "::full":
        text = "\n".join(buf)
        # Strip only leading/trailing blank lines, preserving internal indentation
        lines = text.splitlines()
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        node.full = "\n".join(lines)
    elif sub_kind == "::steps":
        for raw in buf:
            s = raw.strip()
            if not s:
                continue
            m = _STEP_PREFIX_RE.match(s)
            node.steps.append(m.group(1).strip() if m else s)
    elif sub_kind == "::code":
        node.code_blocks.append(_extract_code_block(sub_lang, buf))
    elif sub_kind == "::warning":
        for raw in buf:
            s = raw.strip()
            if not s:
                continue
            if s.startswith(("- ", "* ")):
                s = s[2:].strip()
            node.warnings.append(s)
    elif sub_kind == "::assertion":
        for raw in buf:
            s = raw.strip()
            if not s:
                continue
            if s.startswith(("- ", "* ")):
                s = s[2:].strip()
            node.assertions.append(s)


def _apply_meta_kv(meta: OGMeta, key: str, value: str) -> None:
    k = key.strip().lower()
    v = value.strip()
    if k == "version":
        meta.version = v
    elif k == "doc_id":
        meta.doc_id = v
    elif k == "title":
        meta.title = v
    elif k == "source_path":
        meta.source_path = v
    elif k == "source_sha256":
        meta.source_sha256 = v
    elif k in {"content_sha256", "sha256"}:
        meta.content_sha256 = v
    elif k == "created_at":
        meta.created_at = v
    else:
        if v.startswith('"') and v.endswith('"'):
            try:
                decoded = json.loads(v)
                if isinstance(decoded, str):
                    v = decoded
            except json.JSONDecodeError:
                pass
        meta.extra[key.strip()] = v


def _apply_schema_kv(schema: OGSchema, key: str, value: str) -> None:
    k = key.strip().lower()
    v = value.strip()
    if k == "node_types":
        schema.node_types = _split_csv(v)
    elif k == "edge_types":
        schema.edge_types = _split_csv(v)
    elif k == "roles":
        schema.roles = _split_csv(v)
    elif k == "strict":
        schema.strict = v.lower() in {"true", "1", "yes"}
    else:
        schema.extra[key.strip()] = v


def _apply_traverse_kv(traverse: OGTraversePolicy, key: str, value: str) -> None:
    k = key.strip().lower()
    v = value.strip()
    if k == "max_depth":
        traverse.max_depth = int(v)
    elif k == "max_nodes":
        traverse.max_nodes = int(v)
    elif k in {"follow", "follow_relations"}:
        traverse.follow_relations = _split_csv(v)
    elif k == "strategy":
        traverse.strategy = v


def parse_index_only(text: str) -> tuple[OGMeta, list[OGIndexEntry]]:
    """Fast Pass-1 parser extracting ::meta and ::index without materializing node bodies."""
    meta = OGMeta()
    index_entries: list[OGIndexEntry] = []
    section: str | None = None
    fence_char: str | None = None
    fence_len = 0

    for line in text.splitlines():
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence_char is None:
                fence_char, fence_len = marker[0], len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and not fence_match.group(2).strip():
                fence_char, fence_len = None, 0
            continue
        if fence_char is not None:
            continue

        stripped = line.strip()
        if stripped in _TOP_DIRECTIVES:
            section = stripped
            continue
        if _NODE_HEADER_RE.match(stripped):
            break

        if section == "::meta":
            kv = _KV_RE.match(stripped)
            if kv:
                _apply_meta_kv(meta, kv.group(1), kv.group(2))
        elif section == "::index":
            entry = _parse_index_line(stripped)
            if entry is not None:
                index_entries.append(entry)

    return meta, index_entries


def parse_og(
    text: str,
    *,
    strict: bool = True,
    verify_hashes: bool = False,
) -> OGDocument:
    """Parse an ObjectGraph (.og) string into an OGDocument.

    Args:
        text: Raw .og text content.
        strict: When True, raises OGDuplicateNodeError on duplicate node IDs and
            OGParseError on malformed directives.
        verify_hashes: When True, raises OGHashMismatchError if any node's
            declared sha256 differs from its computed content hash.
    """
    doc = OGDocument()
    top_section: str | None = None
    current_node: OGNode | None = None
    sub_kind: str | None = None
    sub_lang = ""
    sub_buf: list[str] = []

    fence_char: str | None = None
    fence_len = 0

    def _flush_node() -> None:
        nonlocal current_node, sub_kind, sub_lang, sub_buf
        if current_node is None:
            return
        _finalize_sub_block(current_node, sub_kind, sub_lang, sub_buf)
        sub_kind = None
        sub_lang = ""
        sub_buf = []
        if not current_node.sha256:
            current_node.sha256 = compute_node_sha256(current_node)
        elif verify_hashes:
            actual = compute_node_sha256(current_node)
            if current_node.sha256 != actual:
                raise OGHashMismatchError(
                    f"SHA-256 mismatch for node '{current_node.node_id}': "
                    f"declared={current_node.sha256}, actual={actual}"
                )
        if current_node.node_id in doc.nodes:
            if strict:
                raise OGDuplicateNodeError(f"Duplicate node ID: '{current_node.node_id}'")
            doc.duplicate_ids.append(current_node.node_id)
        else:
            doc.nodes[current_node.node_id] = current_node
            doc.node_order.append(current_node.node_id)
        current_node = None

    for line_no, line in enumerate(text.splitlines(), start=1):
        # Track fenced code blocks so internal '::' lines are preserved verbatim
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence_char is None:
                fence_char, fence_len = marker[0], len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len and not fence_match.group(2).strip():
                fence_char, fence_len = None, 0
            if current_node is not None and sub_kind is not None:
                sub_buf.append(line)
            continue

        if fence_char is not None:
            if current_node is not None and sub_kind is not None:
                sub_buf.append(line)
            continue

        stripped = line.strip()

        # Top-level directives
        if stripped in _TOP_DIRECTIVES:
            _flush_node()
            top_section = stripped
            continue

        # Node header directive
        node_match = _NODE_HEADER_RE.match(stripped)
        if node_match:
            _flush_node()
            top_section = "::node"
            node_id = node_match.group(1)
            if strict and node_id in doc.nodes:
                raise OGDuplicateNodeError(f"Duplicate node ID: '{node_id}' at line {line_no}")
            attrs = _parse_inline_attrs(node_match.group(2) or "")
            current_node = OGNode(
                node_id=node_id,
                title=attrs.get("title", ""),
                level=int(attrs["level"]) if "level" in attrs and attrs["level"].isdigit() else 1,
                roles=_split_csv(attrs["roles"]) if "roles" in attrs else [],
                sha256=attrs.get("sha256", ""),
                line_number=line_no,
            )
            continue

        # Node sub-directives
        if current_node is not None:
            code_match = _CODE_HEADER_RE.match(stripped)
            if code_match:
                _finalize_sub_block(current_node, sub_kind, sub_lang, sub_buf)
                sub_kind = "::code"
                sub_lang = (code_match.group(1) or code_match.group(2) or "").strip()
                sub_buf = []
                continue

            if stripped in _NODE_SUB_DIRECTIVES:
                _finalize_sub_block(current_node, sub_kind, sub_lang, sub_buf)
                sub_kind = stripped
                sub_lang = ""
                sub_buf = []
                continue

            if sub_kind is not None:
                sub_buf.append(line)
                continue

            # Node header lines (before any sub-directive)
            if not stripped or stripped.startswith("#"):
                continue

            edge = _parse_edge_line(current_node.node_id, stripped)
            if edge is not None:
                current_node.edges.append(edge)
                continue

            kv = _KV_RE.match(stripped)
            if kv:
                k, v = kv.group(1).strip().lower(), kv.group(2).strip()
                if k == "title":
                    current_node.title = v
                elif k == "level":
                    if v.isdigit():
                        current_node.level = int(v)
                elif k == "roles":
                    current_node.roles = _split_csv(v)
                elif k == "sha256":
                    current_node.sha256 = v
                elif k in {EdgeRelation.DEPENDS_ON.value, EdgeRelation.REQUIRES.value, EdgeRelation.REFERENCES.value}:
                    for target_id in _split_csv(v):
                        current_node.edges.append(
                            OGEdge(source=current_node.node_id, target=target_id, relation=k)
                        )
                else:
                    current_node.metadata[kv.group(1).strip()] = v
            elif strict and stripped.startswith("::"):
                raise OGParseError(f"Unknown directive '{stripped}' at line {line_no}")
            continue

        # Top-level section bodies
        if not stripped or stripped.startswith("#"):
            continue
        if top_section == "::meta":
            kv = _KV_RE.match(stripped)
            if kv:
                _apply_meta_kv(doc.meta, kv.group(1), kv.group(2))
        elif top_section == "::schema":
            kv = _KV_RE.match(stripped)
            if kv:
                _apply_schema_kv(doc.schema_spec, kv.group(1), kv.group(2))
        elif top_section == "::traverse":
            kv = _KV_RE.match(stripped)
            if kv:
                _apply_traverse_kv(doc.traverse, kv.group(1), kv.group(2))
        elif top_section == "::index":
            entry = _parse_index_line(stripped)
            if entry is not None:
                doc.index.append(entry)
        elif strict and stripped.startswith("::"):
            raise OGParseError(f"Unknown top-level directive '{stripped}' at line {line_no}")

    _flush_node()
    return doc


def parse_og_file(
    path: str | Path,
    *,
    strict: bool = True,
    verify_hashes: bool = False,
) -> OGDocument:
    """Read and parse an .og file from disk (UTF-8)."""
    text = Path(path).read_text(encoding="utf-8")
    return parse_og(text, strict=strict, verify_hashes=verify_hashes)
