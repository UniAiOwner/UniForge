"""Direct unit tests for unimemory.objectgraph.models, validator, and exporter."""

from __future__ import annotations

import pytest

from unimemory.objectgraph.exporter import export_og_to_markdown, export_og_to_text
from unimemory.objectgraph.models import (
    EdgeRelation,
    OGBrokenReferenceError,
    OGCodeBlock,
    OGCycleError,
    OGDocument,
    OGDuplicateNodeError,
    OGEdge,
    OGHashMismatchError,
    OGIndexEntry,
    OGMeta,
    OGNode,
    OGSchema,
    OGTraversePolicy,
    ValidationSeverity,
    compute_doc_sha256,
    compute_node_sha256,
    compute_sha256,
    estimate_tokens,
)
from unimemory.objectgraph.parser import parse_og
from unimemory.objectgraph.validator import (
    assert_valid_og,
    detect_broken_references,
    detect_cycles,
    validate_og,
    verify_hashes,
)


def _build_node(
    node_id: str,
    *,
    title: str = "",
    level: int = 1,
    roles: list[str] | None = None,
    dense: str = "Dense summary.",
    full: str = "Full body.",
    edges: list[OGEdge] | None = None,
    with_hash: bool = True,
) -> OGNode:
    node = OGNode(
        node_id=node_id,
        title=title or node_id,
        level=level,
        roles=roles or [],
        dense=dense,
        full=full,
        edges=edges or [],
    )
    if with_hash:
        node.sha256 = compute_node_sha256(node)
    return node


def test_models_hashing_and_token_estimation() -> None:
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("abcde") == 2

    digest = compute_sha256("hello")
    assert len(digest) == 64
    assert digest == compute_sha256("hello")

    n1 = _build_node("n1", roles=["arch"], edges=[OGEdge(source="n1", target="n2", relation=EdgeRelation.DEPENDS_ON.value)])
    n2 = _build_node("n2")
    doc = OGDocument(
        meta=OGMeta(doc_id="d1", title="Doc 1", source_path="doc.md", source_sha256="abc"),
        schema_spec=OGSchema(roles=["arch"]),
        traverse=OGTraversePolicy(max_depth=3, max_nodes=10),
        nodes={"n1": n1, "n2": n2},
        node_order=["n1", "n2"],
    )
    doc.meta.content_sha256 = compute_doc_sha256(doc)
    assert len(doc.meta.content_sha256) == 64
    assert compute_doc_sha256(doc) == doc.meta.content_sha256


def test_validator_detects_cycles_broken_refs_hashes_and_duplicates() -> None:
    # Cycle: a -> b -> a
    na = _build_node("a", edges=[OGEdge(source="a", target="b", relation="depends_on")])
    nb = _build_node("b", edges=[OGEdge(source="b", target="a", relation="requires")])
    cycle_doc = OGDocument(nodes={"a": na, "b": nb}, node_order=["a", "b"])
    cycles = detect_cycles(cycle_doc)
    assert len(cycles) == 1
    assert cycles[0] == ["a", "b", "a"]
    with pytest.raises(OGCycleError):
        assert_valid_og(cycle_doc)

    # Broken reference in edge and ::index
    nc = _build_node("c", edges=[OGEdge(source="c", target="missing", relation="references")])
    broken_doc = OGDocument(
        nodes={"c": nc},
        node_order=["c"],
        index=[OGIndexEntry(node_id="ghost_idx")],
    )
    broken = detect_broken_references(broken_doc)
    assert ("c", "references", "missing") in broken
    assert ("__index__", "index_ref", "ghost_idx") in broken
    with pytest.raises(OGBrokenReferenceError):
        assert_valid_og(broken_doc)

    # Hash mismatch on node and document
    nd = _build_node("d", with_hash=False)
    nd.sha256 = "0" * 64
    hash_doc = OGDocument(
        meta=OGMeta(doc_id="h", content_sha256="f" * 64),
        nodes={"d": nd},
        node_order=["d"],
    )
    mismatches = verify_hashes(hash_doc)
    assert "d" in mismatches
    assert "__doc__" in mismatches
    with pytest.raises(OGHashMismatchError):
        assert_valid_og(hash_doc)

    # Duplicate IDs
    dup_doc = OGDocument(nodes={"x": _build_node("x")}, node_order=["x"], duplicate_ids=["x"])
    with pytest.raises(OGDuplicateNodeError):
        assert_valid_og(dup_doc)


def test_validator_index_cross_checks_and_empty_warning() -> None:
    n1 = _build_node("n1", roles=["security"], dense="", full="")
    idx = OGIndexEntry(node_id="n1", roles=["wrong_role"], sha256="deadbeef")
    doc = OGDocument(
        nodes={"n1": n1},
        node_order=["n1"],
        index=[idx],
    )
    res = validate_og(doc)
    assert res.is_valid is False
    codes = {e.code for e in res.errors}
    assert "INDEX_ROLE_MISMATCH" in codes
    assert "INDEX_HASH_MISMATCH" in codes
    assert any(w.code == "EMPTY_NODE_CONTENT" and w.severity == ValidationSeverity.WARNING for w in res.warnings)


def test_exporter_text_roundtrip_and_markdown_export() -> None:
    n1 = OGNode(
        node_id="intro",
        title="Introduction",
        level=1,
        roles=["dev"],
        dense="Short intro.",
        steps=["Read spec", "Run tests"],
        code_blocks=[OGCodeBlock(language="python", content="x = 1")],
        warnings=["Be careful"],
        assertions=["x == 1"],
        edges=[OGEdge(source="intro", target="details", relation="references", role_scope=["dev"])],
    )
    n1.sha256 = compute_node_sha256(n1)
    n2 = _build_node("details", title="Details", level=2, dense="Detail dense.", full="Detail full body.")
    doc = OGDocument(
        meta=OGMeta(
            doc_id="sample",
            title="Sample",
            source_path="sample.md",
            source_sha256="a" * 64,
            extra={"frontmatter_raw": "title: Sample", "multiline": "line1\nline2"},
        ),
        schema_spec=OGSchema(roles=["dev"], strict=False, extra={"custom": "val"}),
        nodes={"intro": n1, "details": n2},
        node_order=["intro", "details"],
    )
    doc.meta.content_sha256 = compute_doc_sha256(doc)

    og_text = export_og_to_text(doc, include_hashes=True)
    assert "::meta" in og_text
    assert "::node[intro]" in og_text
    assert "->[:role=dev] references details" in og_text

    reparsed = parse_og(og_text)
    val = validate_og(reparsed)
    assert val.is_valid is True, val.errors

    md_out = export_og_to_markdown(doc, include_frontmatter=True)
    assert "---\ntitle: Sample\n---" in md_out
    assert "# Introduction" in md_out
    assert "1. Read spec" in md_out
    assert "```python\nx = 1\n```" in md_out
    assert "> [!WARNING] Be careful" in md_out
    assert "Assertion: x == 1" in md_out
    assert "## Details" in md_out
    assert "Detail full body." in md_out
