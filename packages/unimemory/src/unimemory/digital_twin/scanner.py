"""Deterministic Project Digital Twin scanner with incremental reconciliation and .og support."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, List, Optional, Set, Tuple

from unimemory.digital_twin.extractors import (
    RuntimeStateProvider,
    apply_weights_and_hub_pruning,
    extract_file_structure,
)
from unimemory.digital_twin.models import (
    EntityType,
    FreshnessState,
    OGDerivedCompatibility,
    ProjectDigitalTwin,
    ReconciliationDelta,
    RelationType,
    TwinEntity,
    TwinRelation,
)
from unimemory.objectgraph.models import OGParseError
from unimemory.objectgraph.parser import parse_og_file
from unimemory.objectgraph.validator import validate_og

DEFAULT_IGNORE_DIRS: FrozenSet[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".unigov",
        ".gradle",
        ".kotlin",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "node_modules",
        ".venv",
        "venv",
        "dist",
        "build",
    }
)


def compute_file_sha256(path: Path) -> str:
    """Compute lowercase hex SHA-256 of a file using fixed-size chunked reads."""
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _is_test_file(rel_posix: str) -> bool:
    name = Path(rel_posix).name
    parts = Path(rel_posix).parts
    return (
        name.startswith("test_")
        or name.endswith("_test.py")
        or "tests" in parts
        or "test" in parts
    )


class DigitalTwinScanner:
    """Deterministic filesystem scanner and incremental reconciler for ProjectDigitalTwin."""

    def __init__(
        self,
        root_path: Path | str,
        *,
        project_id: Optional[str] = None,
        ignore_dirs: Optional[Iterable[str]] = None,
        include_runtime_state: bool = False,
        runtime_state_provider: Optional[RuntimeStateProvider] = None,
    ) -> None:
        self.root_path = Path(root_path).resolve()
        self.project_id = project_id or self.root_path.name or "project"
        self.ignore_dirs: FrozenSet[str] = (
            frozenset(ignore_dirs) if ignore_dirs is not None else DEFAULT_IGNORE_DIRS
        )
        self.include_runtime_state = include_runtime_state
        self.runtime_state_provider = runtime_state_provider
        self._derived_cache: Dict[Tuple[str, str], Tuple[List[TwinEntity], List[TwinRelation]]] = {}

    def _iter_files(self) -> List[Tuple[str, Path]]:
        if not self.root_path.exists() or not self.root_path.is_dir():
            return []
        collected: List[Tuple[str, Path]] = []
        for dirpath, dirnames, filenames in os.walk(
            self.root_path, topdown=True, followlinks=False
        ):
            dirnames[:] = sorted(
                d
                for d in dirnames
                if d not in self.ignore_dirs and not d.endswith(".egg-info")
            )
            base = Path(dirpath)
            for fname in sorted(filenames):
                fpath = base / fname
                if fpath.is_symlink() or not fpath.is_file():
                    continue
                rel = fpath.relative_to(self.root_path).as_posix()
                collected.append((rel, fpath))
        collected.sort(key=lambda item: item[0])
        return collected

    def _check_og_compatibility(
        self,
        og_rel: str,
        og_path: Path,
        current_hashes: Dict[str, str],
    ) -> Tuple[OGDerivedCompatibility, Optional[str]]:
        """Validate a derived ``.og`` file against its canonical source."""
        try:
            doc = parse_og_file(og_path)
        except (OSError, OGParseError, ValueError) as exc:
            return (
                OGDerivedCompatibility(
                    og_path=og_rel,
                    valid_og=False,
                    compatible=False,
                    freshness=FreshnessState.INCOMPLETE,
                    reason=f"Failed to parse .og file: {exc}",
                ),
                None,
            )

        validation = validate_og(doc)
        expected_sha = doc.meta.source_sha256.strip()
        source_rel = self._resolve_og_source_rel(og_rel, doc.meta.source_path)

        if not validation.is_valid:
            return (
                OGDerivedCompatibility(
                    og_path=og_rel,
                    source_path=source_rel,
                    expected_source_sha256=expected_sha or None,
                    actual_source_sha256=current_hashes.get(source_rel) if source_rel else None,
                    valid_og=False,
                    compatible=False,
                    freshness=FreshnessState.INCOMPLETE,
                    reason="ObjectGraph validation failed.",
                ),
                source_rel,
            )

        if not expected_sha:
            return (
                OGDerivedCompatibility(
                    og_path=og_rel,
                    source_path=source_rel,
                    expected_source_sha256=None,
                    actual_source_sha256=current_hashes.get(source_rel) if source_rel else None,
                    valid_og=True,
                    compatible=False,
                    freshness=FreshnessState.UNKNOWN,
                    reason="Missing source_sha256 in .og metadata; cannot verify freshness.",
                ),
                source_rel,
            )

        if source_rel is None or source_rel not in current_hashes:
            return (
                OGDerivedCompatibility(
                    og_path=og_rel,
                    source_path=source_rel,
                    expected_source_sha256=expected_sha,
                    actual_source_sha256=None,
                    valid_og=True,
                    compatible=False,
                    freshness=FreshnessState.STALE,
                    reason="Canonical source file for .og artifact is missing.",
                ),
                source_rel,
            )

        actual_sha = current_hashes[source_rel]
        if actual_sha != expected_sha:
            return (
                OGDerivedCompatibility(
                    og_path=og_rel,
                    source_path=source_rel,
                    expected_source_sha256=expected_sha,
                    actual_source_sha256=actual_sha,
                    valid_og=True,
                    compatible=False,
                    freshness=FreshnessState.STALE,
                    reason="Canonical source SHA-256 changed since .og compilation.",
                ),
                source_rel,
            )

        return (
            OGDerivedCompatibility(
                og_path=og_rel,
                source_path=source_rel,
                expected_source_sha256=expected_sha,
                actual_source_sha256=actual_sha,
                valid_og=True,
                compatible=True,
                freshness=FreshnessState.CURRENT_RECONCILED,
                reason="Derived .og artifact matches canonical source SHA-256.",
            ),
            source_rel,
        )

    def _resolve_og_source_rel(self, og_rel: str, meta_source_path: str) -> Optional[str]:
        if meta_source_path:
            candidate = Path(meta_source_path)
            if candidate.is_absolute():
                try:
                    return candidate.resolve().relative_to(self.root_path).as_posix()
                except ValueError:
                    pass
            else:
                return Path(meta_source_path).as_posix()
        sibling_md = Path(og_rel).with_suffix(".md").as_posix()
        return sibling_md

    def scan(
        self,
        previous_twin: Optional[ProjectDigitalTwin] = None,
    ) -> ProjectDigitalTwin:
        """Perform a deterministic scan and incremental reconciliation."""
        if not self.root_path.exists() or not self.root_path.is_dir():
            return ProjectDigitalTwin(
                project_id=self.project_id,
                root_path=str(self.root_path),
                freshness=FreshnessState.UNKNOWN,
                scan_count=(previous_twin.scan_count + 1) if previous_twin else 1,
                last_delta=ReconciliationDelta(),
            )

        prev_hashes: Dict[str, str] = dict(previous_twin.file_hashes) if previous_twin else {}
        prev_entities: Dict[str, TwinEntity] = dict(previous_twin.entities) if previous_twin else {}

        discovered = self._iter_files()
        current_hashes: Dict[str, str] = {}
        file_sizes: Dict[str, int] = {}
        read_errors: Set[str] = set()

        for rel_posix, abs_path in discovered:
            try:
                current_hashes[rel_posix] = compute_file_sha256(abs_path)
                file_sizes[rel_posix] = abs_path.stat().st_size
            except OSError:
                read_errors.add(rel_posix)

        prev_keys = set(prev_hashes.keys())
        curr_keys = set(current_hashes.keys()) | read_errors

        added_files = sorted(curr_keys - prev_keys)
        deleted_files = sorted(prev_keys - curr_keys)
        common_files = sorted(curr_keys & prev_keys)

        modified_files: List[str] = []
        unchanged_files: List[str] = []
        for rel_posix in common_files:
            if rel_posix in read_errors or current_hashes.get(rel_posix) != prev_hashes.get(rel_posix):
                modified_files.append(rel_posix)
            else:
                unchanged_files.append(rel_posix)

        entities: Dict[str, TwinEntity] = {}
        relations: List[TwinRelation] = []
        og_compat_list: List[OGDerivedCompatibility] = []

        project_entity_id = f"project:{self.project_id}"
        entities[project_entity_id] = TwinEntity(
            entity_id=project_entity_id,
            entity_type=EntityType.Project,
            name=self.project_id,
            path=".",
            freshness=FreshnessState.CURRENT_RECONCILED,
        )

        # Evaluate .og derived compatibility first so we can annotate .og entities accurately.
        og_results: Dict[str, Tuple[OGDerivedCompatibility, Optional[str]]] = {}
        for rel_posix, abs_path in discovered:
            if rel_posix.endswith(".og") and rel_posix not in read_errors:
                compat, src_rel = self._check_og_compatibility(rel_posix, abs_path, current_hashes)
                og_results[rel_posix] = (compat, src_rel)
                og_compat_list.append(compat)

        for rel_posix, _abs_path in discovered:
            eid = f"file:{rel_posix}"
            if rel_posix in read_errors:
                entities[eid] = TwinEntity(
                    entity_id=eid,
                    entity_type=EntityType.File,
                    name=Path(rel_posix).name,
                    path=rel_posix,
                    sha256=None,
                    freshness=FreshnessState.UNKNOWN,
                )
                continue

            sha = current_hashes[rel_posix]
            size = file_sizes[rel_posix]

            if rel_posix in og_results:
                compat, src_rel = og_results[rel_posix]
                entities[eid] = TwinEntity(
                    entity_id=eid,
                    entity_type=EntityType.File,
                    name=Path(rel_posix).name,
                    path=rel_posix,
                    sha256=sha,
                    size_bytes=size,
                    freshness=compat.freshness,
                    is_derived=True,
                    derived_from=src_rel,
                    metadata={"og_compatible": compat.compatible, "og_reason": compat.reason},
                )
                if src_rel and src_rel in current_hashes:
                    relations.append(
                        TwinRelation(
                            source_id=eid,
                            target_id=f"file:{src_rel}",
                            relation_type=RelationType.SUPPORTS,
                            freshness=compat.freshness,
                        )
                    )
            elif (
                previous_twin is not None
                and rel_posix in unchanged_files
                and eid in prev_entities
                and not prev_entities[eid].deleted
                and prev_entities[eid].freshness == FreshnessState.CURRENT_RECONCILED
            ):
                # Reuse reconciled entity deterministically on incremental unchanged pass.
                entities[eid] = prev_entities[eid].model_copy(deep=True)
            else:
                entities[eid] = TwinEntity(
                    entity_id=eid,
                    entity_type=EntityType.File,
                    name=Path(rel_posix).name,
                    path=rel_posix,
                    sha256=sha,
                    size_bytes=size,
                    freshness=FreshnessState.CURRENT_RECONCILED,
                )

            relations.append(
                TwinRelation(
                    source_id=eid,
                    target_id=project_entity_id,
                    relation_type=RelationType.SUPPORTS,
                    freshness=entities[eid].freshness,
                )
            )

            if _is_test_file(rel_posix) and not rel_posix.endswith(".og"):
                test_eid = f"test:{rel_posix}"
                entities[test_eid] = TwinEntity(
                    entity_id=test_eid,
                    entity_type=EntityType.Test,
                    name=Path(rel_posix).name,
                    path=rel_posix,
                    sha256=sha,
                    size_bytes=size,
                    freshness=entities[eid].freshness,
                )
                relations.append(
                    TwinRelation(
                        source_id=test_eid,
                        target_id=eid,
                        relation_type=RelationType.VERIFIES,
                        freshness=entities[eid].freshness,
                    )
                )

            if sha and not rel_posix.endswith(".og"):
                cache_key = (rel_posix, sha)
                if cache_key not in self._derived_cache:
                    fpath = self.root_path / rel_posix
                    self._derived_cache[cache_key] = extract_file_structure(
                        rel_posix,
                        fpath,
                        entities[eid].freshness,
                        project_entity_id,
                    )
                d_ents, d_rels = self._derived_cache[cache_key]
                for dent in d_ents:
                    if dent.entity_id not in entities:
                        entities[dent.entity_id] = dent
                relations.extend(d_rels)

        if self.include_runtime_state and self.runtime_state_provider is not None:
            rt_ents, rt_rels = self.runtime_state_provider.collect(self.root_path)
            for rent in rt_ents:
                entities[rent.entity_id] = rent
            relations.extend(rt_rels)

        # Record deleted files explicitly so downstream consumers can observe removals.
        for del_rel in deleted_files:
            del_eid = f"file:{del_rel}"
            prev_ent = prev_entities.get(del_eid)
            entities[del_eid] = TwinEntity(
                entity_id=del_eid,
                entity_type=prev_ent.entity_type if prev_ent else EntityType.File,
                name=Path(del_rel).name,
                path=del_rel,
                sha256=prev_hashes.get(del_rel),
                freshness=FreshnessState.STALE,
                deleted=True,
                is_derived=prev_ent.is_derived if prev_ent else del_rel.endswith(".og"),
                derived_from=prev_ent.derived_from if prev_ent else None,
            )

        project_freshness = self._compute_project_freshness(
            read_errors=read_errors,
            og_compat_list=og_compat_list,
        )
        entities[project_entity_id].freshness = project_freshness
        entities, relations = apply_weights_and_hub_pruning(entities, relations)

        delta = ReconciliationDelta(
            added_files=added_files,
            modified_files=modified_files,
            unchanged_files=unchanged_files,
            deleted_files=deleted_files,
            og_checked=og_compat_list,
        )

        return ProjectDigitalTwin(
            project_id=self.project_id,
            root_path=str(self.root_path),
            freshness=project_freshness,
            entities=entities,
            relations=relations,
            file_hashes=current_hashes,
            deleted_files=deleted_files,
            og_compatibility=og_compat_list,
            scan_count=(previous_twin.scan_count + 1) if previous_twin else 1,
            last_delta=delta,
        )

    @staticmethod
    def _compute_project_freshness(
        *,
        read_errors: Set[str],
        og_compat_list: List[OGDerivedCompatibility],
    ) -> FreshnessState:
        if read_errors:
            return FreshnessState.INCOMPLETE
        if any(c.freshness == FreshnessState.INCOMPLETE for c in og_compat_list):
            return FreshnessState.INCOMPLETE
        if any(c.freshness == FreshnessState.UNKNOWN for c in og_compat_list):
            return FreshnessState.CURRENT_PARTIAL
        if any(c.freshness == FreshnessState.STALE for c in og_compat_list):
            return FreshnessState.STALE
        return FreshnessState.CURRENT_RECONCILED


def mark_files_stale(
    twin: ProjectDigitalTwin,
    rel_paths: Iterable[str],
) -> ProjectDigitalTwin:
    """Return an updated twin with the specified relative file paths marked ``STALE``."""
    updated = twin.model_copy(deep=True)
    target_set = {Path(p).as_posix() for p in rel_paths}
    changed = False
    for rel in target_set:
        eid = f"file:{rel}"
        if eid in updated.entities:
            updated.entities[eid].freshness = FreshnessState.STALE
            changed = True
    if changed:
        updated.freshness = FreshnessState.STALE
    return updated
