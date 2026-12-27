"""Core models for the UniMemory Project Digital Twin."""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class EntityType(StrEnum):
    """Canonical entity types tracked in the Project Digital Twin."""

    Project = "Project"
    Repository = "Repository"
    Revision = "Revision"
    Module = "Module"
    Package = "Package"
    File = "File"
    Symbol = "Symbol"
    Interface = "Interface"
    Dependency = "Dependency"
    BuildTarget = "BuildTarget"
    Test = "Test"
    Requirement = "Requirement"
    Decision = "Decision"
    Task = "Task"
    Execution = "Execution"
    Evidence = "Evidence"
    Finding = "Finding"
    Risk = "Risk"
    Skill = "Skill"
    Environment = "Environment"


class RelationType(StrEnum):
    """Canonical directed relation types in the Project Digital Twin."""

    DEPENDS_ON = "DEPENDS_ON"
    IMPLEMENTS = "IMPLEMENTS"
    VERIFIES = "VERIFIES"
    MODIFIES = "MODIFIES"
    SUPPORTS = "SUPPORTS"
    JUSTIFIES = "JUSTIFIES"


class FreshnessState(StrEnum):
    """Verification and reconciliation freshness states.

    ``UNKNOWN`` is never treated as verified.
    """

    CURRENT_RECONCILED = "CURRENT_RECONCILED"
    CURRENT_PARTIAL = "CURRENT_PARTIAL"
    STALE = "STALE"
    INCOMPLETE = "INCOMPLETE"
    UNKNOWN = "UNKNOWN"

    @property
    def is_verified(self) -> bool:
        """Only ``CURRENT_RECONCILED`` is considered verified."""
        return self == FreshnessState.CURRENT_RECONCILED


def is_freshness_verified(state: FreshnessState) -> bool:
    """Return True strictly when *state* is ``CURRENT_RECONCILED`` (never ``UNKNOWN``)."""
    return state == FreshnessState.CURRENT_RECONCILED


class TwinEntity(BaseModel):
    """A single tracked node in the Project Digital Twin."""

    entity_id: str
    entity_type: EntityType
    name: str
    path: Optional[str] = None
    sha256: Optional[str] = None
    size_bytes: Optional[int] = None
    freshness: FreshnessState = FreshnessState.UNKNOWN
    is_derived: bool = False
    derived_from: Optional[str] = None
    deleted: bool = False
    salience: float = 0.0
    in_degree: int = 0
    out_degree: int = 0
    is_hub: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @property
    def is_verified(self) -> bool:
        """Return True only if entity is not deleted and freshness is CURRENT_RECONCILED."""
        return not self.deleted and self.freshness == FreshnessState.CURRENT_RECONCILED


_BASE_RELATION_WEIGHTS: Dict[RelationType, float] = {
    RelationType.IMPLEMENTS: 1.0,
    RelationType.VERIFIES: 0.95,
    RelationType.DEPENDS_ON: 0.85,
    RelationType.MODIFIES: 0.80,
    RelationType.JUSTIFIES: 0.75,
    RelationType.SUPPORTS: 0.40,
}

_FRESHNESS_MULTIPLIERS: Dict[FreshnessState, float] = {
    FreshnessState.CURRENT_RECONCILED: 1.0,
    FreshnessState.CURRENT_PARTIAL: 0.75,
    FreshnessState.STALE: 0.35,
    FreshnessState.INCOMPLETE: 0.25,
    FreshnessState.UNKNOWN: 0.0,
}


def base_relation_weight(relation_type: RelationType) -> float:
    return _BASE_RELATION_WEIGHTS.get(relation_type, 0.40)


def freshness_multiplier(freshness: FreshnessState) -> float:
    return _FRESHNESS_MULTIPLIERS.get(freshness, 0.0)


class TwinRelation(BaseModel):
    """A directed typed edge between two entities in the Project Digital Twin."""

    source_id: str
    target_id: str
    relation_type: RelationType
    freshness: FreshnessState = FreshnessState.UNKNOWN
    weight: float = 1.0
    effective_weight: float = 1.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class OGDerivedCompatibility(BaseModel):
    """Compatibility and freshness status for a derived ``.og`` artifact."""

    og_path: str
    source_path: Optional[str] = None
    expected_source_sha256: Optional[str] = None
    actual_source_sha256: Optional[str] = None
    valid_og: bool = False
    compatible: bool = False
    freshness: FreshnessState = FreshnessState.UNKNOWN
    reason: str = ""


class ReconciliationDelta(BaseModel):
    """Incremental diff produced by a ``DigitalTwinScanner`` reconciliation pass."""

    added_files: List[str] = Field(default_factory=list)
    modified_files: List[str] = Field(default_factory=list)
    unchanged_files: List[str] = Field(default_factory=list)
    deleted_files: List[str] = Field(default_factory=list)
    og_checked: List[OGDerivedCompatibility] = Field(default_factory=list)


class ProjectDigitalTwin(BaseModel):
    """Deterministic structural and freshness representation of a project."""

    project_id: str
    root_path: str
    freshness: FreshnessState = FreshnessState.UNKNOWN
    entities: Dict[str, TwinEntity] = Field(default_factory=dict)
    relations: List[TwinRelation] = Field(default_factory=list)
    file_hashes: Dict[str, str] = Field(default_factory=dict)
    deleted_files: List[str] = Field(default_factory=list)
    og_compatibility: List[OGDerivedCompatibility] = Field(default_factory=list)
    scan_count: int = 0
    last_delta: Optional[ReconciliationDelta] = None

    def is_verified(self) -> bool:
        """Return True strictly when project freshness is ``CURRENT_RECONCILED``."""
        return self.freshness == FreshnessState.CURRENT_RECONCILED

    def is_entity_verified(self, entity_id: str) -> bool:
        """Return True only if *entity_id* exists, is active, and is ``CURRENT_RECONCILED``."""
        entity = self.entities.get(entity_id)
        if entity is None:
            return False
        return entity.is_verified

    def get_entities_by_type(self, entity_type: EntityType) -> List[TwinEntity]:
        """Return all entities matching *entity_type*, sorted deterministically by ID."""
        return [
            self.entities[eid]
            for eid in sorted(self.entities)
            if self.entities[eid].entity_type == entity_type
        ]

    def get_relations(
        self,
        *,
        source_id: Optional[str] = None,
        target_id: Optional[str] = None,
        relation_type: Optional[RelationType] = None,
    ) -> List[TwinRelation]:
        """Filter relations deterministically."""
        return [
            rel
            for rel in self.relations
            if (source_id is None or rel.source_id == source_id)
            and (target_id is None or rel.target_id == target_id)
            and (relation_type is None or rel.relation_type == relation_type)
        ]

    def snapshot_digest(self) -> str:
        """Compute a deterministic SHA-256 digest of the twin's active structural state."""
        deleted_set = set(self.deleted_files)
        active_entities = {
            eid: ent
            for eid, ent in self.entities.items()
            if not ent.deleted
            and (ent.path is None or ent.path.replace("\\", "/") not in deleted_set)
            and not ent.metadata.get("volatile_runtime_state", False)
        }
        active_ids = set(active_entities.keys())
        seen_rels: set[tuple[str, str, str, str, str]] = set()
        sorted_rels: list[tuple[str, str, str, str, str]] = []
        for r in self.relations:
            if r.source_id not in active_ids or r.target_id not in active_ids:
                continue
            if r.metadata.get("volatile_runtime_state", False):
                continue
            item = (
                r.source_id,
                r.target_id,
                r.relation_type.value,
                r.freshness.value,
                f"{r.weight:.6f}",
            )
            if item not in seen_rels:
                seen_rels.add(item)
                sorted_rels.append(item)
        sorted_rels.sort()

        payload = {
            "project_id": self.project_id,
            "freshness": self.freshness.value,
            "file_hashes": {
                k.replace("\\", "/"): v
                for k, v in sorted(self.file_hashes.items())
                if k not in deleted_set
            },
            "entities": {
                eid: {
                    "entity_type": active_entities[eid].entity_type.value,
                    "sha256": active_entities[eid].sha256,
                    "freshness": active_entities[eid].freshness.value,
                    "is_derived": active_entities[eid].is_derived,
                    "path": active_entities[eid].path.replace("\\", "/")
                    if active_entities[eid].path
                    else None,
                    "derived_from": active_entities[eid].derived_from.replace("\\", "/")
                    if active_entities[eid].derived_from
                    else None,
                }
                for eid in sorted(active_entities)
            },
            "relations": sorted_rels,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
