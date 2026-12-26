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
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @property
    def is_verified(self) -> bool:
        """Return True only if entity is not deleted and freshness is CURRENT_RECONCILED."""
        return not self.deleted and self.freshness == FreshnessState.CURRENT_RECONCILED


class TwinRelation(BaseModel):
    """A directed typed edge between two entities in the Project Digital Twin."""

    source_id: str
    target_id: str
    relation_type: RelationType
    freshness: FreshnessState = FreshnessState.UNKNOWN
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
        """Compute a deterministic SHA-256 digest of the twin's structural state."""
        payload = {
            "project_id": self.project_id,
            "freshness": self.freshness.value,
            "file_hashes": dict(sorted(self.file_hashes.items())),
            "deleted_files": sorted(self.deleted_files),
            "entities": {
                eid: {
                    "entity_type": self.entities[eid].entity_type.value,
                    "sha256": self.entities[eid].sha256,
                    "freshness": self.entities[eid].freshness.value,
                    "deleted": self.entities[eid].deleted,
                    "is_derived": self.entities[eid].is_derived,
                }
                for eid in sorted(self.entities)
            },
            "relations": sorted(
                (r.source_id, r.target_id, r.relation_type.value, r.freshness.value)
                for r in self.relations
            ),
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
