"""Graph integrity, cycle detection, reference, and SHA-256 validator for ObjectGraph (.og)."""

from __future__ import annotations

from unimemory.objectgraph.models import (
    OGBrokenReferenceError,
    OGCycleError,
    OGDocument,
    OGDuplicateNodeError,
    OGHashMismatchError,
    OGValidationError,
    ValidationIssue,
    ValidationResult,
    ValidationSeverity,
    compute_doc_sha256,
    compute_node_sha256,
)


def detect_cycles(doc: OGDocument) -> list[list[str]]:
    """Detect all directed cycles across node edges using 3-color DFS."""
    white, gray, black = 0, 1, 2
    color: dict[str, int] = {nid: white for nid in doc.nodes}
    path: list[str] = []
    cycles: list[list[str]] = []
    seen_cycle_keys: set[tuple[str, ...]] = set()

    def _dfs(node_id: str) -> None:
        color[node_id] = gray
        path.append(node_id)
        node = doc.nodes.get(node_id)
        if node is not None:
            for edge in node.edges:
                target = edge.target
                if target not in doc.nodes:
                    continue
                if color[target] == gray:
                    idx = path.index(target)
                    cycle = path[idx:] + [target]
                    key = tuple(cycle)
                    if key not in seen_cycle_keys:
                        seen_cycle_keys.add(key)
                        cycles.append(cycle)
                elif color[target] == white:
                    _dfs(target)
        path.pop()
        color[node_id] = black

    for nid in doc.node_order:
        if color.get(nid, white) == white:
            _dfs(nid)

    return cycles


def detect_broken_references(doc: OGDocument) -> list[tuple[str, str, str]]:
    """Return list of (source_id, relation, missing_target_id) for broken edges and index refs."""
    broken: list[tuple[str, str, str]] = []
    for nid in doc.node_order:
        node = doc.nodes.get(nid)
        if node is None:
            continue
        for edge in node.edges:
            if edge.target not in doc.nodes:
                broken.append((nid, edge.relation, edge.target))
    for entry in doc.index:
        if entry.node_id not in doc.nodes:
            broken.append(("__index__", "index_ref", entry.node_id))
    return broken


def verify_hashes(doc: OGDocument) -> list[str]:
    """Return list of node IDs (and/or '__doc__') whose SHA-256 hash does not match content."""
    mismatches: list[str] = []
    for nid in doc.node_order:
        node = doc.nodes.get(nid)
        if node is None:
            continue
        if node.sha256:
            expected = compute_node_sha256(node)
            if node.sha256 != expected:
                mismatches.append(nid)
    if doc.meta.content_sha256:
        expected_doc = compute_doc_sha256(doc)
        if doc.meta.content_sha256 != expected_doc:
            mismatches.append("__doc__")
    return mismatches


def validate_og(
    doc: OGDocument,
    *,
    verify_hashes_flag: bool = True,
    check_cycles: bool = True,
    check_references: bool = True,
) -> ValidationResult:
    """Validate an OGDocument for duplicates, cycles, broken refs, and hash integrity."""
    result = ValidationResult()

    if doc.duplicate_ids:
        result.duplicate_ids = list(doc.duplicate_ids)
        for dup in doc.duplicate_ids:
            result.errors.append(
                ValidationIssue(
                    code="DUPLICATE_NODE_ID",
                    severity=ValidationSeverity.ERROR,
                    message=f"Duplicate node ID '{dup}' detected.",
                    node_id=dup,
                )
            )

    if check_references:
        broken = detect_broken_references(doc)
        result.broken_references = broken
        for src, rel, target in broken:
            result.errors.append(
                ValidationIssue(
                    code="BROKEN_REFERENCE",
                    severity=ValidationSeverity.ERROR,
                    message=f"Broken {rel} reference from '{src}' to missing node '{target}'.",
                    node_id=src if src != "__index__" else None,
                    details={"source": src, "relation": rel, "target": target},
                )
            )

    if check_cycles:
        cycles = detect_cycles(doc)
        result.cycles = cycles
        for cycle in cycles:
            result.errors.append(
                ValidationIssue(
                    code="CYCLE_DETECTED",
                    severity=ValidationSeverity.ERROR,
                    message=f"Dependency cycle detected: {' -> '.join(cycle)}",
                    node_id=cycle[0],
                    details={"cycle": cycle},
                )
            )

    if verify_hashes_flag:
        mismatches = verify_hashes(doc)
        result.hash_mismatches = mismatches
        for target in mismatches:
            result.errors.append(
                ValidationIssue(
                    code="HASH_MISMATCH",
                    severity=ValidationSeverity.ERROR,
                    message=f"SHA-256 integrity mismatch for '{target}'.",
                    node_id=None if target == "__doc__" else target,
                )
            )

    # Cross-check ::index entries against materialized ::node blocks (OG-202)
    for entry in doc.index:
        node = doc.nodes.get(entry.node_id)
        if node is None:
            continue
        effective_entry_roles = [] if (entry.roles == ["all"] and not node.roles) else entry.roles
        if effective_entry_roles and effective_entry_roles != node.roles:
            result.errors.append(
                ValidationIssue(
                    code="INDEX_ROLE_MISMATCH",
                    severity=ValidationSeverity.ERROR,
                    message=(
                        f"Index role mismatch for '{entry.node_id}': "
                        f"index={entry.roles}, node={node.roles}."
                    ),
                    node_id=entry.node_id,
                    details={"index_roles": entry.roles, "node_roles": node.roles},
                )
            )
        if verify_hashes_flag and entry.sha256 and node.sha256:
            if not node.sha256.startswith(entry.sha256):
                if entry.node_id not in result.hash_mismatches:
                    result.hash_mismatches.append(entry.node_id)
                result.errors.append(
                    ValidationIssue(
                        code="INDEX_HASH_MISMATCH",
                        severity=ValidationSeverity.ERROR,
                        message=(
                            f"Index SHA-256 prefix mismatch for '{entry.node_id}': "
                            f"index={entry.sha256}, node={node.sha256[:len(entry.sha256)]}."
                        ),
                        node_id=entry.node_id,
                        details={
                            "index_sha256": entry.sha256,
                            "node_sha256_prefix": node.sha256[: len(entry.sha256)],
                        },
                    )
                )

    # Non-fatal advisory warnings
    for nid in doc.node_order:
        node = doc.nodes.get(nid)
        if node and not node.dense and not node.full:
            result.warnings.append(
                ValidationIssue(
                    code="EMPTY_NODE_CONTENT",
                    severity=ValidationSeverity.WARNING,
                    message=f"Node '{nid}' has neither ::dense nor ::full content.",
                    node_id=nid,
                )
            )

    result.is_valid = len(result.errors) == 0
    return result


def assert_valid_og(
    doc: OGDocument,
    *,
    verify_hashes_flag: bool = True,
    check_cycles: bool = True,
    check_references: bool = True,
) -> ValidationResult:
    """Validate an OGDocument and raise a specific OGValidationError subclass on failure."""
    res = validate_og(
        doc,
        verify_hashes_flag=verify_hashes_flag,
        check_cycles=check_cycles,
        check_references=check_references,
    )
    if res.is_valid:
        return res
    if res.duplicate_ids:
        raise OGDuplicateNodeError(f"Duplicate node IDs: {res.duplicate_ids}")
    if res.hash_mismatches:
        raise OGHashMismatchError(f"SHA-256 hash mismatch on: {res.hash_mismatches}")
    if res.broken_references:
        src, rel, tgt = res.broken_references[0]
        raise OGBrokenReferenceError(f"Broken {rel} reference: '{src}' -> '{tgt}'")
    if res.cycles:
        raise OGCycleError(f"Cycle detected: {' -> '.join(res.cycles[0])}")
    raise OGValidationError("; ".join(err.message for err in res.errors))
