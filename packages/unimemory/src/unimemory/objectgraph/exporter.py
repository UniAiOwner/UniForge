"""Exporters for ObjectGraph (.og) -> canonical .og text and .og -> Markdown."""

from __future__ import annotations

import json

from unimemory.objectgraph.models import OGDocument, compute_doc_sha256, compute_node_sha256, estimate_tokens


def export_og_to_text(doc: OGDocument, *, include_hashes: bool = True) -> str:
    """Serialize an OGDocument into canonical, round-trip parseable .og text."""
    lines: list[str] = []

    # ::meta
    lines.append("::meta")
    lines.append(f"version: {doc.meta.version}")
    if doc.meta.doc_id:
        lines.append(f"doc_id: {doc.meta.doc_id}")
    if doc.meta.title:
        lines.append(f"title: {doc.meta.title}")
    if doc.meta.source_path:
        lines.append(f"source_path: {doc.meta.source_path}")
    if doc.meta.source_sha256:
        lines.append(f"source_sha256: {doc.meta.source_sha256}")
    if include_hashes:
        doc_hash = doc.meta.content_sha256 or compute_doc_sha256(doc)
        lines.append(f"content_sha256: {doc_hash}")
    if doc.meta.created_at:
        lines.append(f"created_at: {doc.meta.created_at}")
    for k, v in sorted(doc.meta.extra.items()):
        serialized = json.dumps(v, ensure_ascii=False) if ("\n" in v or "\r" in v) else v
        lines.append(f"{k}: {serialized}")
    lines.append("")

    # ::schema
    lines.append("::schema")
    lines.append(f"node_types: {', '.join(doc.schema_spec.node_types)}")
    lines.append(f"edge_types: {', '.join(doc.schema_spec.edge_types)}")
    if doc.schema_spec.roles:
        lines.append(f"roles: {', '.join(doc.schema_spec.roles)}")
    lines.append(f"strict: {'true' if doc.schema_spec.strict else 'false'}")
    for k, v in sorted(doc.schema_spec.extra.items()):
        lines.append(f"{k}: {v}")
    lines.append("")

    # ::traverse
    lines.append("::traverse")
    lines.append(f"max_depth: {doc.traverse.max_depth}")
    lines.append(f"max_nodes: {doc.traverse.max_nodes}")
    lines.append(f"follow_relations: {', '.join(doc.traverse.follow_relations)}")
    lines.append(f"strategy: {doc.traverse.strategy}")
    lines.append("")

    # ::index
    lines.append("::index")
    if doc.index:
        for entry in doc.index:
            roles_str = ",".join(entry.roles) if entry.roles else "all"
            lines.append(
                f"{entry.node_id} | {entry.title or entry.node_id} | "
                f"roles={roles_str} | tokens={entry.dense_tokens}/{entry.full_tokens} | "
                f"sha256={entry.sha256} | summary={entry.summary}"
            )
    else:
        for nid in doc.node_order:
            node = doc.nodes[nid]
            roles_str = ",".join(node.roles) if node.roles else "all"
            d_tok = estimate_tokens(node.dense)
            f_tok = estimate_tokens(node.full)
            n_hash = (node.sha256 or compute_node_sha256(node))[:16]
            summary = (node.dense.splitlines()[0] if node.dense else node.title or nid)[:120]
            lines.append(
                f"{nid} | {node.title or nid} | roles={roles_str} | "
                f"tokens={d_tok}/{f_tok} | sha256={n_hash} | summary={summary}"
            )
    lines.append("")

    # ::node[id] blocks
    for nid in doc.node_order:
        node = doc.nodes[nid]
        lines.append(f"::node[{node.node_id}]")
        if node.title:
            lines.append(f"title: {node.title}")
        lines.append(f"level: {node.level}")
        if node.roles:
            lines.append(f"roles: {', '.join(node.roles)}")
        if include_hashes:
            lines.append(f"sha256: {node.sha256 or compute_node_sha256(node)}")
        for k, v in sorted(node.metadata.items()):
            lines.append(f"{k}: {v}")
        for edge in node.edges:
            if edge.role_scope:
                lines.append(
                    f"->[:role={','.join(edge.role_scope)}] {edge.relation} {edge.target}"
                )
            else:
                lines.append(f"-> {edge.relation} {edge.target}")

        if node.dense:
            lines.append("::dense")
            lines.append(node.dense)

        if node.steps:
            lines.append("::steps")
            for idx, step in enumerate(node.steps, start=1):
                lines.append(f"{idx}. {step}")

        for cb in node.code_blocks:
            lines.append(f"::code {cb.language}".rstrip())
            lines.append(f"```{cb.language}")
            if cb.content:
                lines.append(cb.content)
            lines.append("```")

        if node.warnings:
            lines.append("::warning")
            for w in node.warnings:
                lines.append(f"- {w}")

        if node.assertions:
            lines.append("::assertion")
            for a in node.assertions:
                lines.append(f"- {a}")

        if node.full:
            lines.append("::full")
            lines.append(node.full)

        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def export_og_to_markdown(doc: OGDocument, *, include_frontmatter: bool = False) -> str:
    """Export an OGDocument back into clean Markdown, preserving Unicode and code blocks."""
    lines: list[str] = []

    raw_fm = doc.meta.extra.get("frontmatter_raw", "")
    if raw_fm:
        fm_stripped = raw_fm.strip("\r\n")
        if fm_stripped.startswith("---"):
            lines.append(fm_stripped)
        else:
            lines.append("---")
            lines.append(fm_stripped)
            lines.append("---")
        lines.append("")
    elif include_frontmatter and (doc.meta.title or doc.meta.doc_id):
        lines.append("---")
        if doc.meta.doc_id:
            lines.append(f"doc_id: {doc.meta.doc_id}")
        if doc.meta.title:
            lines.append(f"title: {doc.meta.title}")
        if doc.meta.source_sha256:
            lines.append(f"source_sha256: {doc.meta.source_sha256}")
        lines.append("---")
        lines.append("")

    for nid in doc.node_order:
        node = doc.nodes[nid]
        heading_prefix = "#" * max(1, min(6, node.level))
        heading_title = node.title or node.node_id
        lines.append(f"{heading_prefix} {heading_title}")
        lines.append("")

        if node.full:
            lines.append(node.full)
            lines.append("")
        else:
            if node.dense:
                lines.append(node.dense)
                lines.append("")
            if node.steps:
                for idx, step in enumerate(node.steps, start=1):
                    lines.append(f"{idx}. {step}")
                lines.append("")
            for cb in node.code_blocks:
                lines.append(f"```{cb.language}")
                if cb.content:
                    lines.append(cb.content)
                lines.append("```")
                lines.append("")
            for w in node.warnings:
                lines.append(f"> [!WARNING] {w}")
            if node.warnings:
                lines.append("")
            for a in node.assertions:
                lines.append(f"Assertion: {a}")
            if node.assertions:
                lines.append("")

    return "\n".join(lines).rstrip() + "\n"
