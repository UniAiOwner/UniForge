"""Tests for UniMemory ObjectGraph (.og) parser, validator, compiler, and exporter."""

from __future__ import annotations

from pathlib import Path

import pytest

from unimemory.objectgraph import (
    OGBrokenReferenceError,
    OGCycleError,
    OGDuplicateNodeError,
    OGHashMismatchError,
    assert_valid_og,
    compile_markdown_file,
    compile_markdown_to_og,
    compute_doc_sha256,
    compute_node_sha256,
    detect_broken_references,
    detect_cycles,
    export_og_to_markdown,
    export_og_to_text,
    parse_index_only,
    parse_og,
    parse_og_file,
    should_bypass_og,
    validate_og,
)

SAMPLE_OG = """\
::meta
version: 1.0
doc_id: auth_architecture
title: Authentication Architecture
source_path: docs/auth.md

::schema
node_types: section, procedure
edge_types: depends_on, requires, references
roles: security, architect, dev
strict: true

::traverse
max_depth: 2
max_nodes: 8
follow_relations: depends_on, requires
strategy: bfs

::index
auth_gate | Auth Gate | roles=security,architect | tokens=20/80 | sha256=4203497b7071b821 | summary=Zero-trust auth gate
token_store | Token Store | roles=security | tokens=15/60 | sha256=d3e160aa41ef521b | summary=Encrypted token store

::node[auth_gate]
title: Auth Gate
level: 1
roles: security, architect
->[:role=security,architect] depends_on token_store
->[:role=dev] requires token_store
::dense
Zero-trust auth gate enforcing mTLS and WebAuthn.
::steps
1. Verify client certificate chain.
2. Validate WebAuthn assertion signature.
::code python
```python
def verify_gate(token: str) -> bool:
    return bool(token and len(token) > 16)
```
::warning
- Never bypass mTLS in production.
::assertion
- All requests MUST present a valid signed token.
::full
Zero-trust auth gate enforcing mTLS and WebAuthn.

```python
# ::node[not_a_real_node] inside code block must be preserved!
def verify_gate(token: str) -> bool:
    return bool(token and len(token) > 16)
```

::node[token_store]
title: Token Store
level: 2
roles: security
::dense
Encrypted hardware-backed token store.
::full
Encrypted hardware-backed token store using AES-256-GCM.
"""


def test_parse_all_directives_and_typed_edges() -> None:
    doc = parse_og(SAMPLE_OG)
    assert doc.meta.version == "1.0"
    assert doc.meta.doc_id == "auth_architecture"
    assert doc.meta.title == "Authentication Architecture"
    assert doc.schema_spec.roles == ["security", "architect", "dev"]
    assert doc.schema_spec.strict is True
    assert doc.traverse.max_depth == 2
    assert doc.traverse.max_nodes == 8
    assert doc.traverse.follow_relations == ["depends_on", "requires"]
    assert doc.traverse.strategy == "bfs"

    assert len(doc.index) == 2
    assert doc.index[0].node_id == "auth_gate"
    assert doc.index[0].dense_tokens == 20
    assert doc.index[0].full_tokens == 80

    gate = doc.nodes["auth_gate"]
    assert gate.title == "Auth Gate"
    assert gate.roles == ["security", "architect"]
    assert len(gate.edges) == 2
    assert gate.edges[0].relation == "depends_on"
    assert gate.edges[0].target == "token_store"
    assert gate.edges[0].role_scope == ["security", "architect"]
    assert gate.edges[1].relation == "requires"
    assert gate.edges[1].role_scope == ["dev"]
    assert gate.steps == [
        "Verify client certificate chain.",
        "Validate WebAuthn assertion signature.",
    ]
    assert len(gate.code_blocks) == 1
    assert gate.code_blocks[0].language == "python"
    assert "def verify_gate" in gate.code_blocks[0].content
    assert gate.warnings == ["Never bypass mTLS in production."]
    assert gate.assertions == ["All requests MUST present a valid signed token."]
    # Code block inside ::full containing ::node[...] must NOT split into a fake node
    assert "::node[not_a_real_node]" in gate.full
    assert "not_a_real_node" not in doc.nodes

    res = validate_og(doc)
    assert res.is_valid, res.errors


def test_parse_index_only_fast_pass() -> None:
    meta, entries = parse_index_only(SAMPLE_OG)
    assert meta.doc_id == "auth_architecture"
    assert [e.node_id for e in entries] == ["auth_gate", "token_store"]
    assert entries[1].roles == ["security"]


def test_duplicate_node_id_rejection() -> None:
    dup_og = """\
::node[alpha]
title: First
::dense
First node.

::node[alpha]
title: Second
::dense
Duplicate node.
"""
    with pytest.raises(OGDuplicateNodeError):
        parse_og(dup_og, strict=True)

    doc_non_strict = parse_og(dup_og, strict=False)
    res = validate_og(doc_non_strict)
    assert not res.is_valid
    assert "alpha" in res.duplicate_ids
    assert any(err.code == "DUPLICATE_NODE_ID" for err in res.errors)


def test_cycle_detection_and_self_loop() -> None:
    cycle_og = """\
::node[a]
depends_on: b
::dense
Node A

::node[b]
requires: c
::dense
Node B

::node[c]
-> depends_on a
::dense
Node C

::node[self_loop]
-> requires self_loop
::dense
Self loop
"""
    doc = parse_og(cycle_og)
    cycles = detect_cycles(doc)
    assert len(cycles) >= 2
    assert any(c[0] == "a" and c[-1] == "a" for c in cycles)
    assert any(c == ["self_loop", "self_loop"] for c in cycles)

    with pytest.raises(OGCycleError):
        assert_valid_og(doc)


def test_broken_reference_detection() -> None:
    broken_og = """\
::index
ghost_node | Ghost | roles=all | tokens=1/2 | sha256=0000 | summary=Missing

::node[a]
->[:role=dev] depends_on missing_target
::dense
Node A
"""
    doc = parse_og(broken_og)
    broken = detect_broken_references(doc)
    assert ("a", "depends_on", "missing_target") in broken
    assert ("__index__", "index_ref", "ghost_node") in broken

    with pytest.raises(OGBrokenReferenceError):
        assert_valid_og(doc)


def test_sha256_integrity_and_tamper_detection() -> None:
    doc = compile_markdown_to_og("# Security\n\nAll keys are rotated.\n")
    og_text = export_og_to_text(doc)
    parsed = parse_og(og_text, verify_hashes=True)
    assert validate_og(parsed).is_valid

    # Tamper with node content without updating sha256
    tampered_text = og_text.replace("All keys are rotated.", "All keys are disabled.")
    with pytest.raises(OGHashMismatchError):
        parse_og(tampered_text, verify_hashes=True)

    tampered_doc = parse_og(tampered_text, verify_hashes=False)
    res = validate_og(tampered_doc, verify_hashes_flag=True)
    assert not res.is_valid
    assert "security" in res.hash_mismatches


def test_unicode_and_code_block_preservation_roundtrip() -> None:
    md = """\
# Sovereign Unicode & Code 🚀

Intro with Unicode:   • 日本語テスト • ∑(x_i) ≥ 0.

> [!WARNING] Keep UTF-8 intact across compilation.

Assertion: Output MUST preserve fenced code blocks verbatim.

1. Parse Markdown headings outside fences.
2. Preserve internal `# comment` and `::node[fake]` inside fences.

```python
# Heading-like comment inside fence should NOT split node
def greet():
    print("::node[fake] — αβγ 🚀")
```

## Sub Section

Depends on: Sovereign Unicode & Code 🚀

Sub-section body with `inline ::code`.
"""
    doc = compile_markdown_to_og(md, source_path="unicode_test.md")
    assert len(doc.node_order) == 2
    root_node = doc.nodes[doc.node_order[0]]
    assert " " in root_node.full
    assert "日本語テスト" in root_node.full
    assert "🚀" in root_node.full
    assert "::node[fake]" in root_node.full
    assert len(root_node.code_blocks) == 1
    assert 'print("::node[fake] — αβγ 🚀")' in root_node.code_blocks[0].content
    assert root_node.warnings == ["Keep UTF-8 intact across compilation."]
    assert root_node.assertions == ["Output MUST preserve fenced code blocks verbatim."]
    assert len(root_node.steps) == 2

    # Round-trip .og text -> parse -> validate -> Markdown
    og_text = export_og_to_text(doc)
    reparsed = parse_og(og_text, verify_hashes=True)
    assert validate_og(reparsed).is_valid
    assert reparsed.nodes[root_node.node_id].sha256 == compute_node_sha256(root_node)

    exported_md = export_og_to_markdown(reparsed)
    assert " " in exported_md
    assert 'print("::node[fake] — αβγ 🚀")' in exported_md
    assert "# Heading-like comment inside fence should NOT split node" in exported_md


def test_compile_markdown_file_is_non_destructive(tmp_path: Path) -> None:
    md_file = tmp_path / "sample.md"
    original_content = "# Title\n\nOriginal immutable content.\n"
    md_file.write_text(original_content, encoding="utf-8")

    og_file = tmp_path / "sample.og"
    doc, og_text = compile_markdown_file(md_file, output_og_path=og_file, write_file=True)

    # Original .md file must remain 100% untouched
    assert md_file.read_text(encoding="utf-8") == original_content
    assert og_file.exists()
    assert og_file.read_text(encoding="utf-8") == og_text

    parsed = parse_og_file(og_file, verify_hashes=True)
    assert parsed.meta.source_sha256 == doc.meta.source_sha256
    assert validate_og(parsed).is_valid

    # Refusing to overwrite original .md file
    with pytest.raises(ValueError, match="Refusing to overwrite"):
        compile_markdown_file(md_file, output_og_path=md_file, write_file=True)


def test_cli_unimemory_og_compile_and_validate(tmp_path: Path) -> None:
    from typer.testing import CliRunner
    from unimemory.cli import app as unimemory_app

    runner = CliRunner()
    md_file = tmp_path / "guide.md"
    original = "# Guide\n\n1. Step one.\n\n> [!WARNING] Stay safe.\n"
    md_file.write_text(original, encoding="utf-8")
    og_file = tmp_path / "guide_out.og"

    compile_res = runner.invoke(unimemory_app, ["og", "compile", str(md_file), "--out", str(og_file)])
    assert compile_res.exit_code == 0, compile_res.output
    assert og_file.exists()
    assert md_file.read_text(encoding="utf-8") == original

    validate_res = runner.invoke(unimemory_app, ["og", "validate", str(og_file)])
    assert validate_res.exit_code == 0, validate_res.output
    assert "Valid ObjectGraph" in validate_res.output

    # Tamper with compiled .og file and confirm validate fails cleanly
    og_file.write_text(og_file.read_text(encoding="utf-8").replace("Step one.", "Tampered."), encoding="utf-8")
    bad_res = runner.invoke(unimemory_app, ["og", "validate", str(og_file)])
    assert bad_res.exit_code == 1
    assert "HASH_MISMATCH" in bad_res.output


def test_cli_uniskill_og_inspect(tmp_path: Path) -> None:
    from typer.testing import CliRunner
    from uniskill.cli import app as uniskill_app

    runner = CliRunner()
    md_file = tmp_path / "skill.md"
    md_file.write_text(
        "# Skill Procedure\n\n1. Check inputs.\n\n> [!WARNING] Advisory only.\n\nAssertion: Never auto-grant.\n",
        encoding="utf-8",
    )
    og_file = tmp_path / "skill.og"
    compile_markdown_file(md_file, output_og_path=og_file, write_file=True)

    res = runner.invoke(
        uniskill_app,
        ["og", "inspect", str(og_file), "--workspace-root", str(tmp_path)],
    )
    assert res.exit_code == 0, res.output
    assert "advisory_only=True" in res.output
    assert "governance_authority_granted=False" in res.output

    # Path outside workspace_root must be rejected
    outside = tmp_path / "sub" / ".." / ".." / "outside.og"
    bad_res = runner.invoke(
        uniskill_app,
        ["og", "inspect", str(outside), "--workspace-root", str(tmp_path)],
    )
    assert bad_res.exit_code == 1


def test_should_bypass_og_threshold_helper() -> None:
    assert should_bypass_og(1, 50) is True
    assert should_bypass_og(1, 500) is True
    assert should_bypass_og(3, 120) is True
    assert should_bypass_og(2, 250) is False
    assert should_bypass_og(4, 300) is False
    assert should_bypass_og(3, 300, min_tokens=400, min_sections=2) is True
    assert should_bypass_og(3, 300, min_tokens=200, min_sections=4) is True


def test_frontmatter_roundtrip_schema_extra_and_unicode_slugs() -> None:
    md = """\
---
title: Frontmatter Spec
owner: security-team
tags:
  - auth
  - og
---

# Ｆｕｌｌｗｉｄｔｈ ﬁle Heading

Body text under normalized heading.

## Second Section

More details.
"""
    doc = compile_markdown_to_og(md, source_path="spec.md")
    assert "frontmatter_raw" in doc.meta.extra
    assert "owner: security-team" in doc.meta.extra["frontmatter_raw"]
    # Unicode NFKC normalization: full-width 'Ｆｕｌｌｗｉｄｔｈ' -> 'fullwidth', ligature 'ﬁ' -> 'fi'
    assert doc.node_order[0] == "fullwidth_file_heading"

    # Attach schema_spec.extra & node.metadata, verify deterministic hashing + round-trip
    doc.schema_spec.extra["dialect"] = "og-2.0"
    doc.nodes[doc.node_order[0]].metadata["owner"] = "sec"
    doc.nodes[doc.node_order[0]].sha256 = compute_node_sha256(doc.nodes[doc.node_order[0]])
    doc.index[0].sha256 = doc.nodes[doc.node_order[0]].sha256[:16]
    doc.meta.content_sha256 = compute_doc_sha256(doc)

    og_text = export_og_to_text(doc)
    assert "dialect: og-2.0" in og_text

    reparsed = parse_og(og_text, verify_hashes=True)
    assert reparsed.schema_spec.extra["dialect"] == "og-2.0"
    assert reparsed.meta.extra["frontmatter_raw"] == doc.meta.extra["frontmatter_raw"]
    assert reparsed.nodes[doc.node_order[0]].metadata["owner"] == "sec"
    assert validate_og(reparsed).is_valid

    # Hash sensitivity check on metadata & extra
    h_before_node = compute_node_sha256(reparsed.nodes[doc.node_order[0]])
    reparsed.nodes[doc.node_order[0]].metadata["owner"] = "ops"
    assert compute_node_sha256(reparsed.nodes[doc.node_order[0]]) != h_before_node

    h_before_doc = compute_doc_sha256(reparsed)
    reparsed.schema_spec.extra["dialect"] = "og-2.1"
    assert compute_doc_sha256(reparsed) != h_before_doc

    exported_md = export_og_to_markdown(doc)
    assert exported_md.startswith("---\ntitle: Frontmatter Spec\nowner: security-team\n")
    assert exported_md.count("---") == 2
    assert "# Ｆｕｌｌｗｉｄｔｈ ﬁle Heading" in exported_md


def test_validator_index_node_role_and_hash_parity() -> None:
    og_role_mismatch = """\
::index
secret_node | Secret | roles=all | tokens=5/10 | sha256= | summary=Secret

::node[secret_node]
title: Secret
level: 1
roles: admin
::dense
Admin only secret.
"""
    doc = parse_og(og_role_mismatch)
    res = validate_og(doc)
    assert not res.is_valid
    assert any(err.code == "INDEX_ROLE_MISMATCH" for err in res.errors)

    og_hash_mismatch = """\
::index
alpha | Alpha | roles=all | tokens=5/10 | sha256=deadbeef00000000 | summary=Alpha

::node[alpha]
title: Alpha
level: 1
::dense
Alpha body.
"""
    doc_hash = parse_og(og_hash_mismatch)
    res_hash = validate_og(doc_hash, verify_hashes_flag=True)
    assert not res_hash.is_valid
    assert "alpha" in res_hash.hash_mismatches
    assert any(err.code == "INDEX_HASH_MISMATCH" for err in res_hash.errors)
    with pytest.raises(OGHashMismatchError):
        assert_valid_og(doc_hash)
