"""Core data models, exceptions, and deterministic hashing for UniMemory ObjectGraph (.og)."""

from __future__ import annotations

import hashlib
import json
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ObjectGraphError(ValueError):
    """Base exception for all ObjectGraph errors."""


class OGParseError(ObjectGraphError):
    """Raised when an .og document cannot be parsed."""


class OGDuplicateNodeError(OGParseError):
    """Raised when a duplicate ::node[id] is encountered."""


class OGValidationError(ObjectGraphError):
    """Raised when .og graph validation fails."""


class OGCycleError(OGValidationError):
    """Raised when a directed dependency cycle is detected."""


class OGBrokenReferenceError(OGValidationError):
    """Raised when an edge or index entry references a missing node ID."""


class OGHashMismatchError(OGValidationError):
    """Raised when a node or document SHA-256 hash fails verification."""


class EdgeRelation(str, Enum):
    DEPENDS_ON = "depends_on"
    REQUIRES = "requires"
    REFERENCES = "references"
    RELATED_TO = "related_to"


class ValidationSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


def estimate_tokens(text: str) -> int:
    """Deterministic approximate token estimator (~4 chars/token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def compute_sha256(text: str) -> str:
    """Compute lowercase hex SHA-256 digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class OGEdge(BaseModel):
    """Typed directional edge between two ObjectGraph nodes."""

    source: str
    target: str
    relation: str = EdgeRelation.REFERENCES.value
    role_scope: list[str] = Field(default_factory=list)


class OGCodeBlock(BaseModel):
    """Preserved code block inside an ObjectGraph node."""

    language: str = ""
    content: str = ""


class OGMeta(BaseModel):
    """Document-level ::meta metadata."""

    version: str = "1.0"
    doc_id: str = ""
    title: str = ""
    source_path: str = ""
    source_sha256: str = ""
    content_sha256: str = ""
    created_at: str = ""
    extra: dict[str, str] = Field(default_factory=dict)


class OGSchema(BaseModel):
    """Document-level ::schema specification."""

    node_types: list[str] = Field(default_factory=lambda: ["section", "procedure", "reference"])
    edge_types: list[str] = Field(
        default_factory=lambda: ["depends_on", "requires", "references", "related_to"]
    )
    roles: list[str] = Field(default_factory=list)
    strict: bool = True
    extra: dict[str, str] = Field(default_factory=dict)


class OGTraversePolicy(BaseModel):
    """Document-level ::traverse policy hints (advisory only)."""

    max_depth: int = 2
    max_nodes: int = 12
    follow_relations: list[str] = Field(default_factory=lambda: ["depends_on", "requires"])
    strategy: str = "bfs"


class OGIndexEntry(BaseModel):
    """Pass-1 ::index entry for progressive loading."""

    node_id: str
    title: str = ""
    roles: list[str] = Field(default_factory=list)
    dense_tokens: int = 0
    full_tokens: int = 0
    sha256: str = ""
    summary: str = ""


class OGNode(BaseModel):
    """A single ::node[id] in an ObjectGraph document."""

    node_id: str
    title: str = ""
    level: int = 1
    roles: list[str] = Field(default_factory=list)
    dense: str = ""
    full: str = ""
    steps: list[str] = Field(default_factory=list)
    code_blocks: list[OGCodeBlock] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    assertions: list[str] = Field(default_factory=list)
    edges: list[OGEdge] = Field(default_factory=list)
    sha256: str = ""
    line_number: int = 0
    metadata: dict[str, str] = Field(default_factory=dict)


def compute_node_sha256(node: OGNode) -> str:
    """Compute canonical SHA-256 hash over a node's immutable content and edges."""
    payload = {
        "node_id": node.node_id,
        "title": node.title,
        "level": node.level,
        "roles": node.roles,
        "dense": node.dense,
        "full": node.full,
        "steps": node.steps,
        "code_blocks": [{"language": cb.language, "content": cb.content} for cb in node.code_blocks],
        "warnings": node.warnings,
        "assertions": node.assertions,
        "metadata": dict(sorted(node.metadata.items())),
        "edges": [
            {
                "source": e.source,
                "target": e.target,
                "relation": e.relation,
                "role_scope": e.role_scope,
            }
            for e in node.edges
        ],
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return compute_sha256(canonical)


class OGDocument(BaseModel):
    """Parsed ObjectGraph (.og) document."""

    meta: OGMeta = Field(default_factory=OGMeta)
    schema_spec: OGSchema = Field(default_factory=OGSchema)
    traverse: OGTraversePolicy = Field(default_factory=OGTraversePolicy)
    index: list[OGIndexEntry] = Field(default_factory=list)
    nodes: dict[str, OGNode] = Field(default_factory=dict)
    node_order: list[str] = Field(default_factory=list)
    duplicate_ids: list[str] = Field(default_factory=list)


def compute_doc_sha256(doc: OGDocument) -> str:
    """Compute canonical SHA-256 hash over document metadata, schema, traverse, and nodes."""
    node_hashes = [
        {
            "node_id": nid,
            "sha256": doc.nodes[nid].sha256 or compute_node_sha256(doc.nodes[nid]),
        }
        for nid in doc.node_order
        if nid in doc.nodes
    ]
    payload: dict[str, Any] = {
        "version": doc.meta.version,
        "doc_id": doc.meta.doc_id,
        "title": doc.meta.title,
        "source_path": doc.meta.source_path,
        "source_sha256": doc.meta.source_sha256,
        "extra": dict(sorted(doc.meta.extra.items())),
        "schema": doc.schema_spec.model_dump(),
        "traverse": doc.traverse.model_dump(),
        "nodes": node_hashes,
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return compute_sha256(canonical)


class ValidationIssue(BaseModel):
    """Single validation finding (error or warning)."""

    code: str
    severity: ValidationSeverity = ValidationSeverity.ERROR
    message: str
    node_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class ValidationResult(BaseModel):
    """Complete validation report for an OGDocument."""

    is_valid: bool = True
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)
    cycles: list[list[str]] = Field(default_factory=list)
    broken_references: list[tuple[str, str, str]] = Field(default_factory=list)
    hash_mismatches: list[str] = Field(default_factory=list)
    duplicate_ids: list[str] = Field(default_factory=list)
